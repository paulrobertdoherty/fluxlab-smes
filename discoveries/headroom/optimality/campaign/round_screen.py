"""Planar O1 shortlist with analytic 2x2 loops and one period of the directed tripod rule.

Neglects circumferential variation in floating-point tripod ties. Global support
is a virtual-work estimate. No pass is inferred from this screen.
"""
import csv
import math
from itertools import combinations
from functools import lru_cache
import numpy as np

from axis_model import magnet,case,critical,bar_area,BC,CT,CC,pi,tau,sqrt,sin,hypot
from common import HERE, table, save
from axis_search import trials


@lru_cache(None)
def triples(n):
    return np.array(list(combinations(range(n),3)))


def local(c, mult):
    graded='radii' in c
    st=c['st']
    if graded:
        r,w,h=map(np.array,(c['radii'],c['widths'],c['heights']))
    else:
        r,w,h=c['r'],c['w'],c['h']
    n=len(c['z'])
    p,j,b,f,M=magnet(c)
    # O1 Mesh::new order. The y component is zero at t=0.
    order=np.array([[0,2,1,3] if reverse else [1,3,0,2]
                    for reverse in c.get('reversed',[False]*n)])
    F=f.reshape(n,4,2)[np.arange(n)[:,None],order]
    P=p.reshape(n,4,2)[np.arange(n)[:,None],order]
    current=j.reshape(n,4).sum(1)
    peak=b.reshape(n,4).max(1)+2e-7*current/(np.sqrt(w*h/pi) if graded else sqrt(w*h/pi))
    span=2*r*sin(pi/st)
    load=1.25*np.linalg.norm(F,axis=2).sum(1)/st
    bearing=load/(span*w)
    strain=.0001/(2*r-(np.hypot(w,h) if graded else hypot(w,h)))+bearing/65e9
    fill=max(.05,(current/(w*h*.845*np.maximum(1.,critical(peak,strain)))).max())
    pack=(tau*(r*w*h).sum() if graded else n*tau*r*w*h)*(1500+7000*fill)
    if bearing.max()>99.7e6 or fill>.949:
        return dict(error='bearing or fill',bearing=bearing.max()/1e6,fill=fill)
    nu=st*mult
    # Vectorize over every coil, phase in one station interval, and tripod choice.
    theta=tau*np.arange(mult)/nu
    col=np.cos(theta)[None,None,:]
    sn=np.sin(theta)[None,None,:]
    def spin(X,s):
        return np.stack((X[:,:,0,None]*col,X[:,:,0,None]*sn,X[:,:,1,None]+col*0),axis=-1)/s
    cell=spin(P,1)
    force=spin(F,nu)
    rays=np.array([[math.cos(tau*i/st),math.sin(tau*i/st),0.] for i in (0,1,-1,2)])
    frame=(r[:,None,None,None] if graded else r)*rays[None,:,None,:]
    stations=frame+np.array(c['z'])[:,None,None,None]*[0.,0.,1.]
    stations=np.repeat(stations,mult,axis=2)
    alpha=np.arange(mult)[None,None,:,None]/mult
    foot=stations[:,0:1]*(1-alpha)+stations[:,1:2]*alpha
    torque=np.cross(cell-foot,force).sum(axis=(1,2))
    depth=np.sqrt(6*(load*span/4+np.linalg.norm(torque,axis=1))/(1312e6*w))
    beam=st*1570*(w*span*depth).sum() if graded else st*1570*w*span*depth.sum()
    remaining=force.copy()
    kg=0.
    global_r=np.zeros(n) if graded else 0.
    gauge=(np.minimum(w,h).min() if graded else min(w,h))/2
    for k in range(4):
        pts=np.concatenate([cell[:,k+1:],stations],axis=1).transpose(0,2,1,3)
        D=cell[:,k,:,None,:]-pts
        lengths=np.linalg.norm(D,axis=-1)
        U=D/lengths[:,:,:,None]
        ids=triples(len(U[0,0]))
        trials=U[:,:,ids,:]
        cof=np.cross(trials[:,:,:,[1,2,0],:],trials[:,:,:,[2,0,1],:])
        det=(trials[:,:,:,0,:]*cof[:,:,:,0,:]).sum(-1)
        valid=abs(det)>=1e-5
        forces=(remaining[:,k,:,None,None,:]*cof).sum(-1)/np.where(valid,det,1.)[:,:,:,None]
        lens=lengths[:,:,ids]
        cost=(lens*np.where(forces>=0,forces*(1570/2724e6),-forces*(4420/828e6))).sum(-1)
        best=np.where(valid,cost,np.inf).argmin(-1)
        jj=np.arange(n)[:,None]
        kk=np.arange(mult)[None,:]
        N=forces[jj,kk,best]
        L=lens[jj,kk,best]
        bars=trials[jj,kk,best]
        t,u=bar_area(N,L,1,gauge)
        kg+=st*((1570*t+4420*u)*L).sum()
        reactions=N[:,:,:,None]*bars
        dest=ids[best]
        for i in range(3-k):
            remaining[:,k+1+i]+=(reactions*(dest==i)[:,:,:,None]).sum(axis=2)
        for i in range(4):
            direction=rays[i] if graded else frame[0,i,0]
            radial=reactions*(dest==i+3-k)[:,:,:,None]*direction
            global_r+=st*(radial.sum(axis=(1,2,3)) if graded else radial.sum())
    fz=F[:,:,1].sum(1)
    axial=np.cumsum(fz)[:-1]
    global_z=(np.maximum(CC*axial,-CT*axial)*np.diff(c['z'])).sum()
    if graded:
        order=np.argsort(r)
        tail=np.cumsum(global_r[order][::-1])[::-1]
        projected=global_z+(np.diff(r[order],prepend=0)*np.maximum(CT*tail,-CC*tail)).sum()
    else:
        projected=global_z+max(global_r*CT,-global_r*CC)
    return dict(error='',pack=pack,beam=beam,pickup=kg,projected=projected,
                kg=pack+beam+kg+projected,fill=fill,bearing=bearing.max()/1e6,peak=peak.max())


def designs():
    for name,c in trials():
        n=len(c['z'])
        if n<=6:
            c['st']={3:160,4:128,5:96,6:80}[n]
            yield name,c


def main():
    rows=[]
    for name,c in designs():
        for k in (2,4):
            v=local(c,k)
            rows.append(dict(name=name,n=len(c['z']),mult=k,**v))
            if v['error']:break
    table(HERE/'round_screen.csv',rows)
    for n in range(3,7):
        best={}
        for row in rows:
            if n==row['n'] and not row['error']:
                best[row['name']]=max(best.get(row['name'],0.),row['kg'])
        print(n,sorted(best.items(),key=lambda x:x[1])[:6],flush=True)


if __name__=='__main__':main()
