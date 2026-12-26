"""Linux status, pause and restart commands for this folder's headless animation only."""
import argparse,os,select,signal,subprocess,sys,time
from pathlib import Path
from finish_batch import complete,BASE,frames

def job():
    """Match the scene driver, CLI mode, process owner and cwd. Never touch a GUI."""
    for proc in Path('/proc').glob('[0-9]*'):
        try:
            if proc.stat().st_uid!=os.getuid() or (proc/'comm').read_text().strip()!='blender': continue
            if (proc/'cwd').resolve(strict=True)!=BASE: continue
            args=(proc/'cmdline').read_bytes().decode().rstrip('\0').split('\0')
            if '--background' not in args and '-b' not in args: continue
            if '--python' not in args or '--' not in args: continue
            driver=(BASE/args[args.index('--python')+1]).resolve()
            flags=args[args.index('--')+1:]
            if driver!=BASE/'build_scenes.py' or '--anim' not in flags: continue
            if '--mode' not in flags or flags[flags.index('--mode')+1]!='final': continue
            return int(proc.name)
        except (OSError,ValueError,IndexError):
            continue
    return None

def count():
    return sum(complete(frames/f'F{i:04d}.png') for i in range(1,529))

def pause(pid):
    # Wait for a PNG to close so only the first instant of the next frame can be lost.
    fd=os.pidfd_open(pid)
    try:
        if job()!=pid: return
        poll=select.poll()
        poll.register(fd,select.POLLIN)
        count_before=count()
        print('Waiting for this frame to finish. Leave the laptop awake until paused.',flush=True)
        # A power-limited GPU can need well over two minutes per frame.
        until=time.monotonic()+300
        while count()==count_before and time.monotonic()<until:
            if poll.poll(250): return
        if count()>=528 or job()!=pid: return
        signal.pidfd_send_signal(fd,signal.SIGINT)
        if not poll.poll(8000) and job()==pid:
            signal.pidfd_send_signal(fd,signal.SIGTERM)
        if not poll.poll(12000): raise SystemExit('Blender is still running. Check status before shutting down.')
        print(f'Paused. {count()} complete frames are on disk. Use the resume command when ready.')
    finally:
        os.close(fd)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('command',choices=['status','pause','resume'],default='status',nargs='?')
    args=parser.parse_args()
    pid=job()
    n=count()
    print(f'{n}/528 frames saved. '+(f'Headless film renderer PID {pid}.' if pid else 'No matching render process visible.'),flush=True)
    if args.command=='pause' and pid:
        pause(pid)
    if args.command=='resume':
        if pid: raise SystemExit('Render already in progress.')
        if n<528:
            rc=subprocess.call(['bash','render.sh','animation'],cwd=BASE)
            if count()!=528:
                print(f'Render stopped at {count()}/528. Existing complete frames will be reused.')
                raise SystemExit(rc or 1)
        for command in (['annotate_and_compile.py','--video'],['verify_delivery.py']):
            subprocess.run([sys.executable,'-B',*command],check=True,cwd=BASE)
if __name__=='__main__': main()
