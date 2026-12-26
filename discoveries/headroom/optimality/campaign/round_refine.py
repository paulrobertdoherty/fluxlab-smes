"""Local O1 follow-up, moving the winding and re-estimating local transfer on two grids."""
import argparse
from scipy.optimize import minimize
from round_screen import designs,local,case
from axis_model import magnet
from common import HERE,WORK,Runner,replay,show,save,table,base,loop,read
import math


def optimize():
    inputs=dict(designs())
    records=[]
    best={}
    for key in ['A3_086','A3_012','A4_010','A4_312','A5_228','A5_020']:
        v=inputs[key]
        n=len(v['z'])
        def score(x):
            w,h,gap,grade=x
            c=case(n,w,h,gap,grade=grade,middle=v['drives'][1] if n>=5 else 1.,st=v['st'],
                   r=19.945-math.hypot(w,h)/2)
            d=[local(c,k) for k in [2,4]]
            cost=(max(o['kg'] for o in d) if not d[0]['error'] else
                  3e6+10000*max(o['bearing'] for o in d))
            records.append(dict(key=key,w=w,h=h,gap=gap,grade=grade,issue=d[0]['error'],
                                fill=d[0]['fill'],bearing=d[0]['bearing'],
                                kg2=d[0].get('kg'),kg4=d[1].get('kg')))
            if not d[0]['error'] and (key not in best or best[key][0]>cost):
                best[key]=cost,c,d[0]['fill']
            return cost
        x0=[v['w'],v['h'],v['z'][1]-v['z'][0]-math.hypot(v['w'],v['h']),v['drives'][0]]
        res=minimize(score,x0,method='Nelder-Mead',bounds=[(3.1/n,5.8/n),(.36,1.3),(.012,1.3),(.62,1.16)],
                     options={'maxiter':130,'xatol':1.e-5,'fatol':1.})
        print(key,res.nfev,best[key],flush=True)
    table(HERE/'round_refine.csv',records)
    save(HERE/'round_choices.json',best)


def request(key):
    _,c,fill=read(HERE/'round_choices.json')[key]
    n=len(c['z'])
    amps=magnet(c)[1].reshape(n,4).sum(1)
    cfg=base(family='curve_3d',count=n,curves=[loop(z,c['r']) for z in c['z']],
             build=c['w'],height=c['h'],fill=math.ceil(fill*10000)/10000,
             current=round(amps.max()/1000,5),connection='independent',
             poses=[dict(current=round(1.00004*a/1000,5)) for a in amps])
    return dict(config=cfg,factor={3:5,4:8,5:6}[n],stations=c['st'],segments=c['st']*2,level=10,integrate=True,mode='full')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('jobs',nargs='*',help='A4_010:2,4 etc. No arguments repeats the search')
    args=parser.parse_args()
    if not args.jobs:optimize()
    else:
        with Runner() as run:
            for job in args.jobs:
                k,mults=job.split(':')
                name='round'+k
                q=request(k)
                save(HERE/f'{name}.json',q)
                for mult in map(int,mults.split(',')):
                    q.update(segments=mult*q['stations'])
                    show(name+'-'+str(q['segments']),q,replay(run,name,q,str(q['segments'])))
