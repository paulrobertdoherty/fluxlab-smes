"""Freeze the O2 member schedule before full FluxLab field and strength checks."""
import argparse
import math
import numpy as np
from axis_search import trials
from axis_model import screens, case
from common import HERE, WORK, base, loop, Runner, replay, show, read, save, TARGET


def rounded(arr, scale, gain):
    return (np.ceil(np.asarray(arr)*gain*scale)/scale).tolist()


def make(c, sectors=256, factor=8, area_gain=1.02, beam_gain=1.02, fill=None, amp_gain=1.00004):
    # For each line use exactly one hoop polygon and its actual sector chord.
    assert sectors%c['st']==0
    p=screens(c,sectors//c['st'],True)
    d=p['frame']
    assert np.all(d['D']<0.) and np.all(d['N']<0.) and np.all(d['H'][:,1]==0.)
    hoop=d['H'][:,0]/(2*sectors*math.sin(math.pi/sectors)*1312e6)
    hardware=dict(stations=c['st'],sectors=sectors,
        depth=rounded(p['depth'],1e4,beam_gain),hoop=rounded(hoop,1e6,area_gain),
        radial=rounded(d['Cr'][:,0]/sectors,1e6,area_gain),
        axial=rounded(d['Cz']/sectors,1e6,area_gain))
    assert all(c['h']/2 > math.sqrt(a/math.pi)+math.sqrt(b/math.pi)
               for a,b in zip(hardware['hoop'][::2],hardware['hoop'][1::2]))
    poses=[dict(current=round(amp_gain*float(a)/1000,4)) for a in p['amps']]
    config=base(family='curve_3d',count=len(c['z']),curves=[loop(z,c['r']) for z in c['z']],
        connection='independent',poses=poses,build=c['w'],height=c['h'],
        fill=fill or math.ceil((p['fill']+.0006)*1000)/1000,current=max(x['current'] for x in poses))
    return dict(config=config,ring=hardware,mode='full',level=10,segments=sectors,
                factor=factor,integrate=True,stations=c['st'])


def seed(name):
    return next(c for k,c in trials() if k==name)


def evaluate(run,name,q,meshes):
    for n in meshes:
        v=dict(q,segments=n)
        result=replay(run,name,v,str(n))
        show(name+'-'+str(n),v,result)
        if 'error' not in result:
            print('maxima', *(max(l[k] for l in result['loads']) for k in
                ['utilization','compression_utilization','buckling_utilization','equilibrium_residual']),
                'height',result['height'],flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('name')
    p.add_argument('meshes',nargs='+',type=int)
    p.add_argument('--control',action='store_true')
    p.add_argument('--prepare',action='store_true')
    args=p.parse_args()
    file=HERE/(args.name+'.json')
    if args.prepare:
        q=make(seed(args.name))
        save(file,q)
    q=read(file)
    if args.control:
        q.pop('ring')
        args.name+='O1'
    with Runner() as run:
        evaluate(run,args.name,q,args.meshes)
