"""A covering test for changes in cross-section quadrature.

O2a-k keeps the angular field, 128-beam rule, common fill and paired currents.
Replace each four-cell pack by k by k. Even an ideal free-standing truss at
the new load points has to pay the work bound. No explicit bar graph is assumed.
"""
from functools import lru_cache
from fractions import Fraction as Q
import argparse

from common import HERE,save,table
from certificate import (V,I,S,PI,TAU,LOW,HIGH,SIGT,CT,CC,C,BC,LIMIT,imax,hull,
                         sin_small,kernel,exact,pos)


class Grid:
    def __init__(self,name,k):
        record=exact(HERE/f'{name}.json')
        cfg=record['config']
        self.k=k
        self.name=name
        self.n=k*k
        assert len(cfg['curves'])==4 and record['stations']==128
        R=cfg['curves'][0]['u'][0][0]
        zs=[c['center'][2] for c in cfg['curves']]
        assert all(c['u'][0][0]==c['v'][0][1]==R for c in cfg['curves'])
        assert zs==[-z for z in reversed(zs)]
        w,h=cfg['build'],cfg['height']
        self.R,self.w,self.h=map(V,(R,w,h))
        self.z=list(map(V,zs))
        self.bend=V('.0001')/(2*self.R-(self.w.sq()+self.h.sq()).sqrt())
        self.core=V(Q('0.2235')*(w+h)/k)
        self.s=record['stations']
        delta=PI/self.s
        self.L=2*self.R*sin_small(delta)
        self.sinc=sin_small(delta)/delta
        self.cos=(1-sin_small(delta).sq()).sqrt()
        offsets=[Q(2*i+1-k,2*k) for i in range(k)]
        self.r=[V(R+w*q) for q in offsets]
        self.x=[(j,i,z+h*t) for j,z in enumerate(zs) for t in offsets for i in range(k)]
        # By mirror symmetry, compute only the bottom two receivers. Coefficients
        # below refer to *one* ampere-turn in both packs of a mirror pair.
        @lru_cache(None)
        def entries(a,r,dz):
            return kernel(self.r[a],self.r[r],V(dz),self.core)
        self.coeff=[]
        self.energy=[[V(0),V(0)],[V(0),V(0)]]
        for i,r,z in self.x[:2*self.n]:
            g=[[V(0),V(0),V(0)] for _ in range(2)]
            for j,a,b in self.x:
                m,br,bz=entries(a,r,abs(z-b))
                t=g[min(j,3-j)]
                t[0]+=m
                t[1]+=br if z>=b else -br
                t[2]+=bz
            for j in (0,1):
                # Other receiver half provides factor 2 against energy factor 1/2.
                self.energy[i][j]+=g[j][0]/(self.n**2)
            self.coeff.append((i,r,V(z),g[0][1]/self.n,g[1][1]/self.n,
                               g[0][2]/self.n,g[1][2]/self.n))
        entries.cache_clear()
        for row in self.energy:
            for a in row:pos(a)

    def upper(self,q,energy,pressure_only=False):
        # When testing bearing alone, checking LOW suffices by homogeneity.
        e0=q.sq()*self.energy[0][0]+(1-q).sq()*self.energy[1][1]
        e0+=q*(1-q)*(self.energy[0][1]+self.energy[1][0])
        if e0.lo<=0:return None
        t=(energy/e0).sqrt()
        drives=[q*t,(1-q)*t]
        fr=[V(0)]*self.k
        axial=V(0)
        gross=[V(0)]*2
        peaks=[V(0)]*2
        moment=[V(0)]*2
        vertical=[V(0)]*2
        for i,j,z,b0,b1,b2,b3 in self.coeff:
            r=self.r[j]
            br,bz=b0*drives[0]+b1*drives[1],b2*drives[0]+b3*drives[1]
            b=(br.sq()+bz.sq()).sqrt()
            length=TAU*r*drives[i]/self.n
            gross[i]+=b*length
            if pressure_only:continue
            f,g=length*bz,-length*br
            peaks[i]=imax(peaks[i],b)
            fr[j]+=2*f
            axial-=2*CC*z*g
            moment[i]+=(z-self.z[i])*f-(r-self.R)*g
            vertical[i]+=g
        bearing=[C*G/(self.w*self.L*self.s) for G in gross]
        pressure=imax(*bearing)
        if pressure.lo>100_000_000*S:return 'bearing',pressure
        if pressure_only:return None
        area=self.w*self.h
        fill=V('.05')
        beams=V(0)
        for j in (0,1):
            b=peaks[j]+V('2e-7')*drives[j]/(area/PI).sqrt()
            strain=self.bend+bearing[j]/65_000_000_000
            if b.lo>=BC.hi or strain.lo>=LIMIT.hi:return 'critical',V(0)
            # Optimistic Jc even on a box that crosses a cutoff.
            cap=2_000_000_000*(1-b.lower()/BC)/(1+b.lower()/5)*(1-(strain.lower()/LIMIT).sq())
            if cap.lo>0:
                fill=imax(fill,(drives[j].lower()/(V('.85')*area*cap)).lower())
            torque=abs(moment[j]*self.sinc-self.R*(self.sinc-self.cos)*vertical[j])
            bend=(C*gross[j]*self.L/4+torque)/self.s
            depth=(6*bend/(SIGT*self.w)).sqrt()
            beams+=2*1570*depth*self.L*self.w*self.s
        if fill.lo>V('.95').hi:return 'fill',fill
        radial=V(0)
        tail=V(0)
        for j in reversed(range(self.k)):
            tail+=fr[j]
            length=self.r[j]-(self.r[j-1] if j else V(0))
            radial+=length*imax(CT*tail,-CC*tail)
        pack=4*TAU*self.R*area*(1500+7000*fill)
        mass=beams+pack+imax(0,radial+axial)
        return 'score',energy/(3600*mass)


def cover(problem,limit):
    pressure_only=limit==0
    energy=LOW if pressure_only else hull(LOW,HIGH)
    stack=[(V(0),V(1),0)]
    leaves=[]
    while stack:
        l,r,depth=stack.pop()
        assert depth<=27
        x=problem.upper(hull(l,r),energy,pressure_only)
        if x and (x[0]!='score' or x[1].hi<V(limit).lo):
            why,val=x
            leaves.append([l.lo,r.hi,why,val.lo,val.hi,depth])
        else:
            mid=(l+r)/2
            stack.extend([(mid.lower(),r,depth+1),(l,mid.upper(),depth+1)])
    assert leaves[0][0]==0 and leaves[-1][1]==S
    assert all(a[1]>=b[0] for a,b in zip(leaves,leaves[1:]))
    score=max((x[4] for x in leaves if x[2]=='score'),default=0)
    pressure=min((x[3] for x in leaves if x[2]=='bearing'),default=0)
    cnt=sum(x[2]=='bearing' for x in leaves)
    row=dict(name=problem.name,k=problem.k,cells=len(leaves),bearing_exclusions=cnt,
             max_depth=max(v[-1] for v in leaves),
             upper_Wh_kg=I(score,score).display(6)[1] if score else '',
             min_excluded_MPa=(I(pressure,pressure)/1000000).display(6)[0],
             excluded_all=int(cnt==len(leaves)))
    print(row,flush=True)
    return row,leaves


def main():
    if not __debug__:raise RuntimeError('Assertions required')
    jobs=[('four_rings',4,'19.60'),('four_rings',6,0),('four_rings',8,0),
          ('A4_311',6,'19.75')]
    rows=[]
    ledger={}
    for name,k,limit in jobs:
        line,cells=cover(Grid(name,k),limit)
        ledger[f'{name}_{k}']=cells
        rows.append(line)
    save(HERE/'pack_cover.json',dict(scale=S,columns=['q_lo','q_hi','test','lo','hi','depth'],
        units=dict(score='Wh/kg',bearing='Pa',fill='fraction',critical='zero flag'),cases=ledger))
    table(HERE/'pack_bounds.csv',rows)


if __name__=='__main__':main()
