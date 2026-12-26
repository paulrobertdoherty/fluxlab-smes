"""Read back final media, check every decoded frame for a blank image, sample cuts for review."""
import argparse,hashlib,json,re,subprocess
from pathlib import Path
import cairo
from verify_numbers import verify
from extract_data import BASE,C,load,sha
from annotate_and_compile import CARD_START,CARD_FULL,FILM_FRAMES

R=BASE/'renders'
QA=R/'qa'
QA.mkdir(exist_ok=True)

def stills():
    verify(load(C/'summary_data.json'))
    audit=load(C/'scene_audit.json')
    assert len(audit)==6
    targets={R/'fluxlab_executive_poster.png':[3840,2160]}
    for name,info in audit.items():
        for path in ['annotated','raw']:
            targets[R/path/Path(name).with_suffix('.png')]=info['dimensions']
            if name[:2] in ('01','02'):
                targets[R/'2560'/path/Path(name).with_suffix('.png')]=[2560,1440]
    for file,size in targets.items():
        im=cairo.ImageSurface.create_from_png(str(file))
        assert [im.get_width(),im.get_height()]==size
        pixels=bytes(im.get_data()[::1012])
        assert max(pixels)-min(pixels)>100,file
    print('Decoded',len(targets),'PNGs including downsampled editions')
    return [*targets,*sorted((BASE/'scenes').glob('*.blend')),BASE/'SUMMARY.md']

def film():
    movie=R/'fluxlab_showcase.mp4'
    meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-select_streams','v:0',
            '-show_entries','stream=codec_name,width,height,r_frame_rate,nb_read_frames,duration,pix_fmt',
            '-of','json',movie]))['streams'][0]
    assert (meta['codec_name'],meta['width'],meta['height'],meta['pix_fmt'])==('h264',1920,1080,'yuv420p')
    assert int(meta['nb_read_frames'])==FILM_FRAMES==612 and meta['r_frame_rate']=='24/1' and float(meta['duration'])==25.5
    assert FILM_FRAMES-CARD_START+1==126 and FILM_FRAMES-CARD_FULL+1==105
    cmd=['ffmpeg','-v','error','-xerror','-i',str(movie),'-vf','scale=160:90:flags=area,format=gray','-f','rawvideo','pipe:1']
    decoded=subprocess.check_output(cmd)
    assert len(decoded)==FILM_FRAMES*160*90
    stats=[]
    for i in range(FILM_FRAMES):
        y=decoded[i*14400:(i+1)*14400]
        assert max(y)>110 and sum(y)/len(y)>4,('blank',i+1)
        stats.append(round(sum(y)/len(y),2))
    meta['mean_luma_range']=[min(stats),max(stats)]
    meta['blank_frames']=0
    # Confirm the closing text stays put. Ignore the moving progress line.
    card=decoded[-14400:-14400+160*84]
    for i in range(CARD_FULL-1,FILM_FRAMES):
        frame=decoded[i*14400:i*14400+len(card)]
        assert sum(abs(v-w) for v,w in zip(frame,card))/len(card)<1.,('closing card changed',i+1)
    meta['closing_card_seconds']=(FILM_FRAMES-CARD_START+1)/24
    meta['fully_visible_seconds']=(FILM_FRAMES-CARD_FULL+1)/24
    numbers=[1,60,120,121,192,259,264,265,281,314,336,408,409,449,468,483,CARD_FULL,FILM_FRAMES]
    selection='+'.join(f'eq(n\\,{i-1})' for i in numbers)
    subprocess.run(['ffmpeg','-loglevel','error','-y','-i',str(movie),'-vf',f'select={selection},scale=640:360,tile=3x6:padding=4:color=0x151d28',
                    '-frames:v','1','-update','1',str(QA/'film.png')],check=True)
    (C/'video_audit.json').write_text(json.dumps(meta,indent=2))
    print(meta)
    return movie

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--stills',action='store_true')
    args=ap.parse_args()
    paths=stills()
    if not args.stills:
        paths.append(film())
        for href in re.findall(r'\]\(([^)]+)\)',(BASE/'SUMMARY.md').read_text()):
            if not href.startswith('#'): assert (BASE/href).exists(),href
        (BASE/'SHA256SUMS').write_text(''.join(f'{sha(p)}  {p.relative_to(BASE)}\n' for p in paths))
        print('All summary links resolve. Delivery digests written.')
