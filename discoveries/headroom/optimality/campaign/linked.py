"""Explicit changes of link type, including deliberately ambiguous hybrids."""
from math import pi,tau,cos,sin,sqrt,hypot,ceil
from itertools import product
import argparse
from common import HERE,WORK,Runner,TARGET,LEVELS,base,loop,read,save,table,show,replay
from pilot import tune_current
from topology import crossings


def braid(r,x,z,k,phi,dz=0.):
    """Cartesian realization of an elliptic section with 1 to 3 wraps."""
    q=loop(dz,r)
    for frequency,phase in [(1+k,phi),(1-k,-phi)]:
        a,b=x*cos(phase)/2,x*sin(phase)/2
        if frequency:
            u,v=q['u'][abs(frequency)-1],q['v'][abs(frequency)-1]
            u[0]+=a
            u[1]+=b
            sign=1 if frequency>0 else -1
            v[0]-=b*sign
            v[1]+=a*sign
        else:
            q['center'][0]+=a
            q['center'][1]+=b
    q['u'][k-1][2]=z*sin(phi)
    q['v'][k-1][2]=z*cos(phi)
    return q


def family(label,n,k,w,h,separation,extra):
    half=hypot(w,h)/2
    radius=19.86-half
    if label=='chain':
        r=radius/(1+(n-1)*separation/2)
        curves=[]
        for i in range(n):
            q=loop(0.,r,x=(i-(n-1)/2)*r*separation)
            if i%2:q['v'][0]=[0.,0.,r]
            curves.append(q)
    elif label=='trefoil':
        a=radius/3
        curves=[]
        for i in range(n):
            # The standard three-crossing parametrization, scaled and translated.
            q=loop((i-(n-1)/2)*separation,0.)
            q['u'][0]=[0.,a,0.]
            q['u'][1]=[0.,-2*a,0.]
            q['v'][0]=[a,0.,0.]
            q['v'][1]=[2*a,0.,0.]
            q['v'][2]=[0.,0.,a*extra]
            curves.append(q)
    elif label=='serpentine':
        curves=[]
        for i in range(n):
            q=loop((i-(n-1)/2)*separation,0.)
            q['u'][0]=[.79*radius,0.,0.]
            q['v'][1]=[0.,.68*radius,0.]
            q['v'][0]=[0.,0.,extra]
            curves.append(q)
    else:
        a=(half+separation)*(sqrt(2) if label=='braid' else 1.)
        r=radius-a
        if label=='braid':
            curves=[braid(r,a,a*extra,k,tau*j/n) for j in range(n)]
        elif label=='pairs':
            dz=a*extra+half+.1
            curves=[braid(r,a,a*extra,k,pi*(j%2),(-1 if j<2 else 1)*dz) for j in range(n)]
        else:raise ValueError(label)
    return base(family='curve_3d',count=n,build=w,height=h,curves=curves)


def inputs():
    for n,w,h,d in product((2,3,4),(1.2,1.8),(1.,2.),(1.16,1.5)):
        yield 'chain',n,0,w,h,d,0.
    for h,a in product((.8,1.4,2.),(.55,1.)):
        yield 'trefoil',1,0,1.7,h,0.,a
    for n,h,d,z in product((2,3),(.75,1.3),(2.4,4.),(1.6,2.8)):
        yield 'serpentine',n,0,1.65,h,d,z
    for label,k,w,h,gap,aspect in product(('braid','pairs'),(1,2,3),(1.,1.3),(.63,.87),(.08,.48),(1.,1.22)):
        yield label,4,k,w,h,gap,aspect


def sample(curve,n=256):
    points=[]
    for k in range(n):
        t=tau*k/n
        x=curve['center'].copy()
        for h,(u,v) in enumerate(zip(curve['u'],curve['v']),1):
            for j in range(3):
                x[j]+=u[j]*cos(h*t)+v[j]*sin(h*t)
        points.append(x)
    return points


def screen(run,pars,levels,st):
    c=family(*pars)
    factor=6 if c['count']<=3 else 4
    results=[]
    for l in levels:
        result=run(dict(config=c,level=l,counts=[st],mode='screen',factor=factor))
        if 'error' in result:return dict(issue=result['error'])
        results.append(result['cases'][0])
    bearing=max(r['bearing'] for r in results)
    fill=max(r['fill'] for r in results)
    cost=max(r['pack'] for r in results)+max(r['beam']+r['attachments']+r['projected'] for r in results)
    issue='|'.join(k for k,failed in [('bearing',bearing>99.7),('fill',fill>.948)] if failed)
    return dict(issue=issue,bearing_mpa=bearing,fill=fill,estimate_kg=cost,factor=factor)


def search(run):
    parameters={f'L{i:03}':p for i,p in enumerate(inputs())}
    save(HERE/'linked_parameters.json',parameters)
    coarse=[]
    grouped={}
    for key,pars in parameters.items():
        label,n,k,*_=pars
        st={1:384,2:192,3:144,4:128}[n]
        c=family(*pars)
        top=crossings([sample(curve) for curve in c['curves']])
        row=dict(name=key,label=label,count=n,k=k,stations=st,**top,**screen(run,pars,[7],st))
        coarse.append(row)
        if not row['issue']:
            grouped.setdefault((label,k),[]).append(row)
        if len(coarse)%20==0:print(len(coarse),flush=True)
    table(HERE/'linked_screen.csv',coarse)
    fine=[]
    for group,choices in grouped.items():
        for row in sorted(choices,key=lambda v:v['estimate_kg'])[:2]:
            key=row['name']
            fine.append(dict(name=key,label=row['label'],k=row['k'],stations=row['stations'],
                             **screen(run,parameters[key],LEVELS,row['stations'])))
    table(HERE/'linked_fine.csv',fine)
    for row in sorted(fine,key=lambda r:r.get('estimate_kg',1e99))[:8]:print(row,flush=True)


def compare(run):
    # Six winding layouts represented two ways. These are
    # calibration cases. No score or topology credit for duplicates.
    for n,k in product((3,4),(1,2,3)):
        x,z,r=1.63,1.7,17.5
        common=dict(build=.99,height=.74,count=n,major_radius=r)
        a=base(family='contour_toroid',pitch_number=k,contour=dict(a=[x,0.,0.,0.],b=[0.]*4,
                 c=[z,0.,0.,0.],d=[0.]*4,alpha=[0.]*3,continuous=True),**common)
        b=base(family='curve_3d',curves=[braid(r,x,z,k,tau*j/n) for j in range(n)],**common)
        err=0.
        for j,path in enumerate(b['curves']):
            for i,v in enumerate(sample(path,128*k)):
                t=tau*i/(128*k)
                theta=k*t+tau*j/n
                rho=r+x*cos(theta)
                err=max(err,*(abs(p-q) for p,q in zip(v,[rho*cos(t),rho*sin(t),z*sin(theta)])))
        assert err<1e-12
        e1=run(dict(mode='energy',config=a,level=7,factor=1))['kwh']
        e2=run(dict(mode='energy',config=b,level=7,factor=k))['kwh']
        assert abs(e1/e2-1)<1e-10
        yield dict(count=n,k=k,quadrature=44*k,max_xyz_m=err,contour_kwh=e1,cartesian_kwh=e2,
                   relative_difference=abs(e1/e2-1))


def full(run,name,levels):
    import csv
    with (HERE/'linked_fine.csv').open() as f:
        row,=[r for r in csv.DictReader(f) if r['name']==name]
    pars=read(HERE/'linked_parameters.json')[name]
    factor=int(row['factor'])
    c=family(*pars)
    c['fill']=min(.95,ceil(1000*(float(row['fill'])+.0006))/1000)
    c=tune_current(run,c,10,factor)
    for l in levels:
        q=dict(config=c,mode='full',factor=factor,stations=int(row['stations']),integrate=True,level=l)
        show(name,q,replay(run,name,q))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('jobs',nargs='*')
    a=p.parse_args()
    with Runner() as run:
        if not a.jobs:
            table(HERE/'representations.csv',compare(run))
            search(run)
        for spec in a.jobs:
            name,levels=spec.split(':')
            full(run,name,list(map(int,levels.split(','))))
