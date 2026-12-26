"""Finish a running render as soon as all the frame files are closed."""
import subprocess,sys,time
from pathlib import Path

BASE=Path(__file__).resolve().parent
frames=BASE/'renders/frames'
def complete(p):
    if not p.is_file() or p.stat().st_size<10000: return False
    with p.open('rb') as fp:
        header=fp.read(24)
        fp.seek(-8,2)
        return header[16:24]==bytes.fromhex('0000078000000438') and fp.read(4)==b'IEND'

def main():
    started=time.monotonic()
    expected=[frames/f'F{i:04d}.png' for i in range(1,529)]
    missing=expected
    while missing:
        missing=[f for f in missing if not complete(f)]
        if not missing: break
        if time.monotonic()-started>900 and time.time()-max((f.stat().st_mtime for f in frames.glob('F*.png')),default=0)>900:
            raise SystemExit('No frames received in 15 minutes. Check the Blender render log.')
        time.sleep(10)
    print('All frames received, encoding',flush=True)
    for cmd in (['annotate_and_compile.py','--video'],['verify_delivery.py']):
        subprocess.run([sys.executable,'-B',*cmd],cwd=BASE,check=True)
if __name__=='__main__': main()
