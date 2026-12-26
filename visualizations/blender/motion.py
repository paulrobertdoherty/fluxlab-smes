"""Continuous camera and shader cues over 528 frames at 24 fps."""
import math
import numpy as np
import shaders


def complete(path):
    if not path.is_file() or path.stat().st_size<10000: return False
    with path.open("rb") as fp:
        header=fp.read(24)
        fp.seek(-8,2)
        return header[16:24]==bytes.fromhex("0000078000000438") and fp.read(4)==b'IEND'


def ease(t):
    return t*t*(3-2*t)

def animate(s,plate,args):
    from build_scenes import R,render,aim,orbit
    cam=s.camera
    bounds={1:[(1,120),(265,408)],2:[(121,264)],6:[(409,528)]}
    preview=args.mode=='preview'
    output=args.frame_dir or R/('preview' if preview else 'frames')
    output.mkdir(parents=True,exist_ok=True)
    for start,end in bounds[plate]:
        for f in range(start,end+1):
            if args.frames and f not in args.frames: continue
            if preview and not args.frames and f not in (start,(start+end)//2,end): continue
            path=output/f'F{f:04d}.png'
            if not preview and complete(path): continue
            x=(f-start)/(end-start)
            t=ease(x)
            if plate==1:
                stress=f>120
                orbit(cam,(-.31 if not stress else .53)+(.98 if not stress else -.85)*t,
                      .335+.142*t if not stress else .48+.24*t,99-6*t if not stress else 98+10*t,-1.68)
                shaders.mode(ease(min(x*3.2,1)) if stress else 0.)
                group=s.collection.children['02 / Biot–Savart • T']
                group.hide_render=stress
                s.collection.children['03 / Scale figure'].hide_render=stress
                if not stress:
                    value=next(o for o in group.objects if o.type=='MESH' and o.name.startswith('Field')).data.materials[0].node_tree.nodes['Flux_Pulse']
                    value.outputs[0].default_value=1+.24*math.sin(4*math.pi*x)
            elif plate==2:
                p=np.array(cam['focus'])
                d=np.array(cam['eye'])
                distance=7.85-t*2.28
                pos=p+d*distance+np.array([.45*(t-.5),0,.12*(1-t)])
                aim(cam,pos,p,cam['up'])
                cam.data.dof.focus_distance=np.linalg.norm(pos-p)-.27
            else:
                # Reveal the 3-D bars from the baseline. Final heights retain the data scale.
                from geometry import DATA
                for i,row in enumerate(DATA['tables']['timeline']):
                    phase=ease(max(0,min(1,(x-.066*i)/.16)))
                    obj=s.objects['Step '+row['stage']]
                    cap=s.objects['Cap '+row['stage']]
                    obj.scale.z=max(.001,phase)
                    obj.location.z=float(row['wh_kg'])*.25*phase
                    cap.location.z=2*obj.location.z+.025
                cam.data.ortho_scale=39.6-3.6*t
                orbit(cam,0,.255-.067*t,74,5.7)
            render(s,path)
