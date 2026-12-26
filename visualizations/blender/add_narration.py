"""Mux the December 19 recording with the revised 612-frame showcase."""
import hashlib
import json
from pathlib import Path
import subprocess

BASE = Path(__file__).resolve().parent
RENDERS = BASE / "renders"
FILM = RENDERS / "fluxlab_showcase.mp4"
VOICE = BASE / "audio/openrouter-audio-output.mp3"

# Original edit and the midpoints of the pauses between paragraphs, in seconds.
# The natural version adds 125 ms of lead-in and a short tail after the last word.
CUTS = (0, 5, 11, 17, 25.5)
NATURAL = (0, 6.375, 12.6875, 19.3125, 28.5)


def video_info(file):
    return json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "packet=pts_time,dts_time,data_hash:stream=time_base,duration",
        "-show_data_hash", "sha256", "-of", "json", file
    ]))


def retime():
    # Preserve H.264 packet data. Apply the same continuous function to the
    # presentation and decode clocks, including negative decode preroll.
    def expr(clock):
        parts = []
        for i in range(4):
            speed = (NATURAL[i+1]-NATURAL[i])/(CUTS[i+1]-CUTS[i])
            parts.append(f"({clock}-{CUTS[i]}/TB)*{speed}+{NATURAL[i]}/TB")
        value = parts[-1]
        for i in (2, 1, 0):
            value = f"if(lt({clock},{CUTS[i+1]}/TB),{parts[i]},{value})"
        return f"round({value})"
    return (f"setts=pts='{expr('PTS')}':dts='{expr('DTS')}':"
            f"duration='{expr('(DTS+DURATION)')}-{expr('DTS')}'")


def original_cut_audio():
    # Each boundary is inside a measured silence. Tempo changes preserve pitch.
    # Give the denser opening a little more room during the first dissolve.
    lines = [(0, 6.15, 0, 1.18), (6.35, 12.50, 5140, 1.061),
             (12.62, 19.13, 11000, 1.09), (19.25, 28.11, 17030, 1.066)]
    filters = ["[1:a]asplit=5[opening][ring][s1][s2][s3]",
               # Shorten the pause after “everything” before the inhale.
               "[opening]atrim=end=2.935,asetpts=PTS-STARTPTS[a]",
               "[ring]atrim=start=3.105:end=6.15,asetpts=PTS-STARTPTS[b]",
               "[a][b]acrossfade=d=0.006[s0]"]
    for i, (start, stop, delay, tempo) in enumerate(lines):
        filters.append(f"[s{i}]atrim=start={start}:end={stop},asetpts=PTS-STARTPTS,"
                       f"atempo={tempo},adelay={delay}[l{i}]")
    filters.append("[l0][l1][l2][l3]amix=inputs=4:normalize=0")
    return ";".join(filters)


def mux(original, natural):
    cues = NATURAL if natural else CUTS
    suffix = "narrated" if natural else "narrated_24fps"
    target = RENDERS / f"fluxlab_showcase_{suffix}.mp4"
    tmp = target.with_suffix(".partial.mp4")
    mix = "[1:a]adelay=125" if natural else original_cut_audio()
    # Modest gain for single-channel dialogue, with an oversampled peak limiter.
    mix += (",aresample=192000,volume=3.3dB,"
            "alimiter=limit=0.80:attack=5:release=80:level=0:latency=1,"
            f"aresample=48000,apad,atrim=duration={cues[-1]}[voice]")
    args = ["ffmpeg", "-nostdin", "-y", "-v", "error", "-xerror",
            "-i", FILM, "-i", VOICE, "-filter_complex", mix,
            "-map", "0:v:0", "-map", "[voice]", "-c:v", "copy"]
    if natural:
        args += ["-bsf:v", retime()]
    args += ["-c:a", "aac", "-b:a", "160k", "-metadata:s:a:0", "language=eng",
             "-metadata:s:a:0", "title=English narration", "-movflags", "+faststart", tmp]
    subprocess.run(args, check=True)
    result = video_info(tmp)
    assert [p["data_hash"] for p in result["packets"]] == [p["data_hash"] for p in original["packets"]]
    pts = sorted(float(p["pts_time"]) for p in result["packets"])
    dts = [float(p["dts_time"]) for p in result["packets"]]
    assert all(a < b for a,b in zip(dts,dts[1:]))
    assert len(pts) == 612 and all(a < b for a,b in zip(pts,pts[1:]))
    actual = [pts[round(c*24)] for c in CUTS[:-1]] + [float(result["streams"][0]["duration"])]
    print(target.name, actual, flush=True)
    assert all(abs(a-b)<0.001 for a,b in zip(actual,cues))
    subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", tmp,
                    "-map", "0:v:0", "-map", "0:a:0", "-fps_mode", "passthrough",
                    "-enc_time_base:v", "demux", "-f", "null", "-"], check=True)
    tmp.replace(target)
    return target


if __name__ == "__main__":
    if hashlib.sha256(VOICE.read_bytes()).hexdigest() != "d1a2e56249d55be271ab00f05862c100dd269078b4b6dc964b608fe9a7e06a07":
        raise SystemExit("The recording changed. Check paragraph timings before remuxing.")
    original = video_info(FILM)
    files = [VOICE, FILM, mux(original, True), mux(original, False)]
    (BASE/"SHA256SUMS.narration").write_text("".join(
        f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(BASE)}\n" for p in files))
