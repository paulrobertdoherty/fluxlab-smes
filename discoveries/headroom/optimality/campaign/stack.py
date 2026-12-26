"""More axial sections to reduce discretization drift at fixed hardware.

Normalize the energy across 7 to 10. Estimate one symmetric set of walls
by shell pressure, axial compression and strain, then use the original solver.
"""
from math import pi,tau,hypot,sqrt,floor,ceil
from itertools import product
import argparse
import numpy as np

from common import HERE,WORK,TARGET,LEVELS,Runner,axial,read,save,table,replay,show
from transverse import uniform_field


def shape(n,r,w,h,gap,gain):
    t=np.arange(n)-(n-1)/2
    drives=1+(gain-1)*(t/((n-1)/2))**2
    z=t*(h+gap)
    return dict(r=r+w/2,w=w,h=h,z=z.tolist(),drives=drives.tolist())


def single(c,l):
    n=len(c['z'])
    w,h=c['w'],c['h']
    r=c['r']-w/2
    aspect=sqrt(w/h)
    nr,nz=max(1,floor(l*aspect+.5)),max(1,floor(l/aspect+.5))
    p,j,b,f,_=uniform_field(c,nr,nz)
    F=f.reshape(n,nz,nr,2)
    axial=F[:,:,:,1].sum(2).flatten().cumsum()
    fc=axial.max()
    ft=-axial.min()
    P=1.25*max(ft,fc)/(pi*w*(2*r+w))
    out=np.maximum(F[:,:,:,0],0).sum((1,2))/(tau*(r+w)*h)
    press=-np.minimum(F[:,:,:,0],0).sum((1,2))/(tau*r*h)
    return dict(nr=nr,nz=nz,current=j.sum()/sum(c['drives']),fc=fc,ft=ft,axial_pa=P,
                inward=press,outward=out,peak=b.max(),virial=abs(np.sum(p*f)/(TARGET*3.6e6)-1))


def assess(n,r,w,h,gap,gain,levels=LEVELS,polish=False):
    c=shape(n,r,w,h,gap,gain)
    loads=[single(c,k) for k in levels]
    I=np.array([s['current'] for s in loads])
    amps=sqrt(2/(1/I.max()**2+1/I.min()**2))
    scale=(amps/I)**2
    def largest(k):return np.max([x[k]*factor for x,factor in zip(loads,scale)],axis=0)
    bearing=largest('axial_pa')
    pin=largest('inward')
    pout=largest('outward')
    span=n*h+(n-1)*gap
    ft,fc=largest('ft'),largest('fc')
    # Explicit minimum thickness estimates for the unchanged sleeve load path.
    shear=1.25*max(ft,fc)/(pi*r*h)
    strength=1.5*1.25*(pin*r+fc/(tau*(r-.5)))/828e6/max(.5,1-1.5*shear/478e6)
    wall=r*(1.5*1.25*pin*4*(1-.31**2)/(.25*107e9))**(1/3)
    ax=sqrt(1.5*1.25*fc*sqrt(3*(1-.31**2))/(.25*107e9*tau))
    t=np.maximum(np.maximum(wall,strength),max(.0002,ax))*1.065
    band=np.maximum(.0002,1.02*1.25*pout*(r+w)/1312e6)
    if polish:
        # Coincident shear and axial loading. Monotone in 0<t<=1 for r>10.
        lower=np.maximum(wall,.0002)
        upper=np.full(n,1.1)
        for _ in range(17):
            trial=(lower+upper)/2
            area=pi*trial*(2*r-trial)
            moment=area*(r*r+(r-trial)**2)/4
            normal=1.25*(pin*r/trial+fc/area)
            good=((normal<=.005*107e9) & (1.5*(normal/828e6+shear/478e6)<=1)
                  & (1.5*1.25*ft/area<=828e6)
                  & (1.5*1.25*fc*span**2<=.25*pi*pi*107e9*moment)
                  & (1.5*1.25*fc/area<=.25*107e9*trial/(r*sqrt(3*(1-.31**2)))))
            lower=np.where(good,lower,trial)
            upper=np.where(good,trial,upper)
        t=np.maximum(upper,wall)*1.001
        band=np.maximum(.0002,1.001*1.25*pout*(r+w)/1312e6)
    # Even gauges and rounding upwards, with reflection enforced.
    thickness=np.ceil(1.e4*np.maximum(t,t[::-1]))/1.e4
    band=np.ceil(1.e4*np.maximum(band,band[::-1]))/1.e4
    skin=pi*(r*r-(r-thickness)**2)
    sleeve=4420*((h+gap)*skin.sum()-gap*skin[-1])
    carbon=pi*h*1570*np.sum((r+w+band)**2-(r+w)**2)
    pack=n*pi*w*(2*r+w)*h*1850
    kg=pack+sleeve+carbon
    err=max(abs(scale-1))
    limits=[('band',err>.000198),('bearing',max(bearing,1.25*pin.max(),pout.max())>99.9e6),
        ('shear',1.5*shear>55e6),
        ('strain',bearing+1.25*np.max(pin+pout)>162.e6),
        ('dimension',max(abs(c['z'][0]),0)>20 or max(band.max(),thickness.max())>1
        or r+w+band.max()>20 or hypot(r+w+band.max(),span/2)>34.98),
        ('virial',max(l['virial'] for l in loads)>.12)]
    issue='|'.join(name for name,fail in limits if fail)
    summary=dict(n=n,r=r,w=w,h=h,gap=gap,gain=gain,drive=amps/1000,max_ppm=err*1e6,
                 axial_mpa=bearing*1e-6,shear_mpa=shear*1e-6,pin_mpa=pin.max()*1e-6,pout_mpa=pout.max()*1e-6,
                 kg=kg,estimate_wh_kg=TARGET*1000/kg,issue=issue)
    return summary,c,band,thickness


def request(params,levels=LEVELS,polish=False):
    line,c,band,t=assess(*params,levels=levels,polish=polish)
    n,r,w,h,gap,gain=params
    cfg=axial(r,[(w,h,1.)]*n,gap)
    cfg.update(fill=.05,current=round(line['drive'],4))
    for i,p in enumerate(cfg['poses']):
        p.update(band=band[i],former=t[i],z=round(c['z'][i],6),
                 current=round(c['drives'][i]*line['drive'],4))
    return dict(config=cfg,mode='full',integrate=True,level=10)


def proposals():
    for n,r,w,total,gap,g in product((10,12,14,16),(14.5,16.,17.,18.,19.),
                                     (.32,.35,.37,.4,.44,.48,.53),(34.,38.,40.),(.02,.16),(.9,1.,1.1)):
        yield n,r,w,round(total/n,4),gap,g


def search():
    rows=[]
    for i,params in enumerate(proposals()):
        line,*_=assess(*params)
        rows.append(dict(name=f'stack{i:04}',**line))
    table(HERE/'stack_screen.csv',rows)
    seen=set()
    selected={}
    for row in sorted(rows,key=lambda r:r['kg']):
        key=(row['n'],row['gain']==1)
        if not row['issue'] and key not in seen:
            print(row,flush=True)
            selected[row['name']]=request([row[k] for k in ('n','r','w','h','gap','gain')])
            seen.add(key)
    save(HERE/'stack_cases.json',selected)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('jobs',nargs='*')
    opts=ap.parse_args()
    if not opts.jobs:search()
    else:
        with Runner() as run:
            candidates=read(HERE/'stack_cases.json')
            for spec in opts.jobs:
                if spec=='all':
                    subset=candidates.keys()
                    levels=[10]
                else:
                    job,ls=spec.split(':')
                    subset=[job]
                    levels=list(map(int,ls.split(',')))
                for name in subset:
                    for level in levels:
                        q=dict(candidates[name],level=level)
                        show(name,q,replay(run,name,q))
