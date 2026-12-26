"""Seek a geometry less sensitive to the number of cross-section cells.

This is a numerical shortlist using the work floor on a specific EM state.
No grid point here by itself supplies an upper bound for a parameter region.
"""
from functools import lru_cache
from math import pi,tau,hypot,sqrt
import sys
import numpy as np
from scipy.optimize import minimize
from scipy.special import ellipe,ellipk
from axis_model import MU,E0,grid,case
from sensitivity import circular
from common import HERE,table,save,read


@lru_cache(None)
def offsets(n,k,nz):
    i=np.arange(n)
    return (np.arange(1-n,n)[:,None,None,None],np.arange(1-nz,nz)[None,:,None,None],
            (np.arange(k)+.5)/k-.5,i[:,None]-i[None,:]+n-1)


def uniform_field(c,k,nz):
    """Fuse contributions with the same displacements on equally spaced packs."""
    n=len(c['z'])
    w,h=c['w'],c['h']
    dp,dz,off,ix=offsets(n,k,nz)
    pitch=c['z'][1]-c['z'][0]
    assert np.max(abs(np.diff(c['z'])-pitch))<1e-12
    a=(c['r']+w*off)[None,None,None,:]
    r=a.swapaxes(2,3)
    d=dp*pitch+dz*(h/nz)
    core=.2235*((w+h)/k if nz==k else w/k+h/nz)
    z2=d*d+core*core
    q=(r+a)**2+z2
    t=(r-a)**2+z2
    m=4*r*a/q
    K,E=ellipk(m),ellipe(m)
    M=MU*np.sqrt(a*r/m)*((2-m)*K-2*E)
    G=MU/(tau*np.sqrt(q))
    Br=G*d/r*(-K+(a*a+r*r+z2)*E/t)
    Bz=G*(K+(a*a-r*r-z2)*E/t)
    raw=np.stack([M,Br,Bz]).sum(axis=-1)
    # Each receiving vertical cell sees a window of nz neighbouring offsets.
    prefix=np.cumsum(raw,axis=2)
    merged=prefix[:,:,nz-1:,:].copy()
    merged[:,:,1:,:]-=prefix[:,:,:-nz,:]
    current=np.asarray(c['drives'])/(k*nz)
    potential,radial,vertical=np.einsum('aijbc,j->aibc',merged[:,ix],current)
    energy=np.einsum('ibc,i->',potential,current)/2
    gain=sqrt(E0/energy)
    p=grid(c['r'],c['z'],w,h,k,nz)
    j=np.repeat(current*gain,k*nz)
    b=np.hypot(radial,vertical).flatten()*gain
    f=(tau*p[:,0]*j*gain)[:,None]*np.column_stack([vertical.flatten(),-radial.flatten()])
    return p,j,b,f,None


def proposal(n,x):
    w_total,h,gap=x[:3]
    w=w_total/n
    r=19.97-hypot(w,h)/2
    drives=np.r_[x[3:],1.]
    drives=np.r_[drives,drives[:n-len(drives)][::-1]]
    assert len(drives)==n and np.all(drives==drives[::-1])
    c=case(n,w,h,gap,r,st=512//n)
    c['drives']=drives.tolist()
    return c


def search(levels):
    rows=[]
    summary=[]
    choices={}
    for n in range(3,9):
        nd=(n-1)//2
        bounds=[(max(3.5,3.5),min(6.6,2*n)),(.23,1.12),(.012,1.25)]+[(.65,1.14)]*nd
        x0=np.array([4.95,max(.34,.75-.095*(n-3)),.04]+[.89,.952,.985][:nd])
        for k in levels:
            key=f'n{n}_k{k}'
            options={}
            def cost(x):
                c=proposal(n,x)
                row=circular(c,k,field=uniform_field)
                feasible=(row['bearing_mpa']<=99.5 and row['fill_needed']<=.945)
                rows.append(dict(key=key,w=c['w'],h=c['h'],gap=x[2],
                    **{f'grade{i}':t for i,t in enumerate(x[3:])},
                    fill=row['fill_needed'],bearing=row['bearing_mpa'],upper=row['optimistic_wh_kg'],
                    eligible=int(feasible)))
                if feasible:
                    if row['optimistic_wh_kg']>options.get('value',0):
                        options.update(value=row['optimistic_wh_kg'],c=c,x=x.copy(),row=row)
                return (-row['optimistic_wh_kg']+max(0.,row['bearing_mpa']-99.5)*3
                        +max(0.,min(row['fill_needed'],2.)-.945)*100)
            start=len(rows)
            for method in ['Nelder-Mead','SLSQP']:
                res=minimize(cost,x0,method=method,bounds=bounds,options={'maxiter':140})
                x0=options.get('x',res.x)
            if not options:
                print(key,'no pass',flush=True)
                continue
            c=options['c']
            choices[key]=c
            v=options['row']
            result=dict(key=key,trials=len(rows)-start,n=n,w=c['w'],h=c['h'],
                pitch=c['z'][1]-c['z'][0],fill=v['fill_needed'],bearing=v['bearing_mpa'],
                optimistic=v['optimistic_wh_kg'])
            for j in [2,4,6,8,12,16,24,32]:
                check=circular(c,j,field=uniform_field)
                result[f'score_{j}']=check['optimistic_wh_kg']
                result[f'bearing_{j}']=check['bearing_mpa']
                result[f'fill_{j}']=check['fill_needed']
            print(key,len(rows)-start,*[round(result[m],5) for m in
                ('optimistic','score_16','score_32','w','h','pitch','fill','bearing','bearing_32')],flush=True)
            summary.append(result)
            save(HERE/'transverse_choices.json',choices)
            table(HERE/'transverse_best.csv',summary)
    table(HERE/'transverse_search.csv',rows)


if __name__=='__main__':search([4,8,16])
