"""Interval enclosure of O2a (continuous softened source circles, 2 x 2 cells).

No scipy, floating-point physics, quadrature of a singular kernel, or optimized
solver output is used here. See CERTIFICATE.md for assumptions and proofs.
"""
import argparse
from fractions import Fraction as Q
import json
from pathlib import Path

from common import HERE, SWEEP, save
from interval import I, S, as_i as V, hull, imax, imin, kernel, sin_small, PI, TAU, MU

LOW=V('36674233')*V('.9998')*3600
HIGH=V('36674233')*V('1.0002')*3600
SIGT=1312000000
SIGC=552000000
CT=V(1570)/SIGT
CC=V(4420)/SIGC
SF=V('1.5')
C=V('1.25')
BC=V('27.6')*(1-(V('4.2')/18).sq())
LIMIT=V('.0025')


def exact(file):
    return json.loads(Path(file).read_text(),parse_float=Q)


def pos(a):
    assert a.lo>0, a


def cholesky(M):
    n=len(M)
    L=[[V(0)]*n for i in range(n)]
    for i in range(n):
        for j in range(i+1):
            x=M[i][j]-sum(L[i][k]*L[j][k] for k in range(j))
            if i==j:
                pos(x)
                L[i][j]=x.sqrt()
            else:
                L[i][j]=x/L[j][j]
    return imin(*(L[i][i] for i in range(n)))


class Problem:
    def __init__(self,file):
        q=exact(file)
        cfg=q['config']
        self.hw=q['ring']
        ref=exact(SWEEP/'g2011_128.json')['config']
        for k in ('sc','reinforcement','support','limits','coupling','safety','concentration',
                  'prestress_mpa','auxiliary_mass','min_bend_radius','strand_thickness',
                  'clearance','mirror_z','rotational_symmetry'):
            assert cfg[k]==ref[k]
        assert cfg['sc']['id']=='nb3sn' and cfg['turns']==1000
        assert cfg['count']==len(cfg['curves'])==len(cfg['poses'])==4
        assert cfg['family']=='curve_3d' and cfg['connection']=='independent'
        assert all(set(p)=={'current'} for p in cfg['poses'])
        self.fill=V(cfg['fill'])
        self.drive=[V(p['current']*1000) for p in cfg['poses']]
        assert self.drive[0].lo==self.drive[3].lo and self.drive[1].lo==self.drive[2].lo
        assert all(1<=a.lo//S<=10**10 for a in self.drive)
        self.R=V(cfg['curves'][0]['u'][0][0])
        for curve in cfg['curves']:
            assert curve['center'][:2]==[0,0]
            assert curve['u']==[[cfg['curves'][0]['u'][0][0],0,0]]+[[0]*3]*3
            assert curve['v']==[[0,cfg['curves'][0]['u'][0][0],0]]+[[0]*3]*3
        self.z=[V(curve['center'][2]) for curve in cfg['curves']]
        assert [a.lo for a in self.z]==[-a.hi for a in reversed(self.z)]
        self.w,self.h=V(cfg['build']),V(cfg['height'])
        self.s=self.hw['stations']
        self.m=self.hw['sectors']
        assert (self.s,self.m)==(128,256)
        self.span=2*self.R*sin_small(PI/self.s)
        self.halfangle=PI/self.s
        self.sinc=sin_small(self.halfangle)/self.halfangle
        self.cos=(1-sin_small(self.halfangle).sq()).sqrt()
        self.diag=(self.w.sq()+self.h.sq()).sqrt()
        self.area=self.w*self.h
        self.volume=TAU*self.R*self.area*4
        self.bend=V('.0001')/(2*self.R-self.diag)
        self.core=V('.2235')*(self.w+self.h)/2
        self.x=[(self.R+sign*self.w/4,z+side*self.h/4)
                for z in self.z for side in [-1,1] for sign in [-1,1]]
        self.umatrix,self.br,self.bz=self.kernels(1)
        self.min_pivot=cholesky(self.umatrix)
        self.grades=[[V(int(j//4 in group))/4 for j in range(16)]
                     for group in ((0,3),(1,2))]
        self.br_g,self.bz_g=([self.fields(M,g) for g in self.grades] for M in (self.br,self.bz))
        self.k=[[sum(a*b*M for u,a in enumerate(g) for b,M in zip(f,self.umatrix[u]))/2
                 for f in self.grades] for g in self.grades]

    def kernels(self,mult):
        triples=[[kernel(a,r,z-b,mult*self.core) for a,b in self.x] for r,z in self.x]
        return tuple([[v[k] for v in row] for row in triples] for k in range(3))

    def fields(self,M,j):
        return [sum(a*b for a,b in zip(row,j)) for row in M]

    def energy(self,A,B):
        return self.k[0][0]*A.sq()+2*self.k[0][1]*A*B+self.k[1][1]*B.sq()

    def stray(self,A,B):
        """The 193 sample latitudes of solver::stray_field in the circular limit.

        Mirror symmetry supplies the southern samples, and each latitude has
        constant magnitude. Use the nonsingular on-axis limit at the pole.
        """
        samples=[]
        amps=[a/4 for a in (A,B,B,A) for _ in range(4)]
        for k in range(97):
            half=sin_small(PI*k/384)
            r=70*half*(1-half.sq()).sqrt()
            z=35*(1-2*half.sq())
            br,bz=V(0),V(0)
            for (a,b),i in zip(self.x,amps):
                if k==0:
                    d=a.sq()+(z-b).sq()+self.core.sq()
                    bz+=i*MU*a.sq()/(2*d*d.sqrt())
                else:
                    _,radial,vertical=kernel(a,r,z-b,self.core)
                    br+=i*radial
                    bz+=i*vertical
            samples.append((br.sq()+bz.sq()).sqrt()*1000)
        return imax(*samples)

    def state(self,A,B):
        # Total ampere-turns of one end and one middle pack, respectively.
        currents=[A,B,B,A]
        fr,fz,field=[],[],[]
        for i,(r,_) in enumerate(self.x):
            br=self.br_g[0][i]*A+self.br_g[1][i]*B
            bz=self.bz_g[0][i]*A+self.bz_g[1][i]*B
            field.append((br.sq()+bz.sq()).sqrt())
            length_amp=TAU*r*currents[i//4]/4
            fr.append(length_amp*bz)
            fz.append(-length_amp*br)
        depths,bearings,strains,peaks,fills=[],[],[],[],[]
        for j,amp in enumerate(currents):
            ids=range(4*j,4*j+4)
            gross=sum((fr[i].sq()+fz[i].sq()).sqrt() for i in ids)
            P=sum((self.x[i][1]-self.z[j])*fr[i]-(self.x[i][0]-self.R)*fz[i] for i in ids)
            torque=abs(P*self.sinc-self.R*(self.sinc-self.cos)*sum(fz[i] for i in ids))
            moment=(C*gross*self.span/4+torque)/self.s
            depth=(6*moment/(SIGT*self.w)).sqrt()
            bearing=C*gross/(self.s*self.span*self.w)
            strain=self.bend+bearing/65000000000
            peak=imax(*(field[i] for i in ids))+V('2e-7')*amp/(self.area/PI).sqrt()
            depths.append(depth)
            bearings.append(bearing)
            strains.append(strain)
            peaks.append(peak)
            # Interval nodes straddling a cutoff use the most optimistic
            # end for a floor. No monotonicity across a sign change is needed.
            if peak.lo>=BC.hi or strain.lo>=LIMIT.hi:
                fills.append(V(2))
            elif peak.hi>=BC.lo or strain.hi>=LIMIT.lo:
                cap=2000000000*(1-peak.lower()/BC)/(1+peak.lower()/5)*(1-(strain.lower()/LIMIT).sq())
                fills.append((amp/(self.area*V('.85')*cap)).lower() if cap.lo>0 else V(0))
            else:
                cap=2000000000*(1-peak/BC)/(1+peak/5)*(1-(strain/LIMIT).sq())
                fills.append(amp/(self.area*V('.85')*cap))
        ri=self.x[0][0]
        work=sum((CT*ri-CC*(r-ri))*fr[i]-CC*z*fz[i] for i,(r,z) in enumerate(self.x))
        trace=sum(r*fr[i]+z*fz[i] for i,(r,z) in enumerate(self.x))
        return dict(fr=fr,fz=fz,fill=imax(V('.05'),*fills),need=imax(*fills),peak=imax(*peaks),
                    bearing=imax(*bearings),strain=imax(*strains),depths=depths,
                    beams=self.beams(depths),work=work,trace=trace)

    def beams(self,depths):
        return sum(depths)*self.s*self.span*self.w*1570

    def pack(self,fill):
        return self.volume*(1500+7000*fill)

    def verify(self):
        A,B=self.drive[:2]
        energy=self.energy(A,B)
        pos(energy-LOW)
        pos(HIGH-energy)
        state=self.state(A,B)
        pos(self.fill-state['fill'])
        pos(V('.95')-self.fill)
        pos(BC-state['peak'])
        pos(LIMIT-state['strain'])
        pos(V(100000000)-state['bearing'])
        pos(2*self.R-self.diag-V('.04'))
        pos(self.w-V('.001'))
        pos(2-self.w)
        pos(self.h-V('.001'))
        pos(10-self.h)
        pos(self.R-self.w/2)
        for j in range(3):
            pos(self.z[j+1]-self.z[j]-self.diag-self.R*(TAU/1024).sq()/4)
        radius=self.R+self.diag/2
        height=self.z[3]-self.z[0]+self.diag
        outer=self.z[-1]+self.diag/2
        beam_depth=[V(d) for d in self.hw['depth']]
        beam_util=imax(*[(a/b).sq() for a,b in zip(state['depths'],beam_depth)])
        pos(1-beam_util)
        for d in beam_depth:
            pos(d)
            pos(self.h-d)
        struts=[]
        hoops=[]
        axial=[V(0),V(0)]
        m=self.m
        fr,fz=state['fr'],state['fz']
        sep=[]
        for k in range(8):
            a,z=self.x[2*k]
            b,_=self.x[2*k+1]
            h=fr[2*k]+fr[2*k+1]
            area=V(self.hw['hoop'][k])
            radius_t=(area/PI).sqrt()
            hoops.append((h/(2*m*sin_small(PI/m)),area,2*a*sin_small(PI/m)))
            pos(radius_t)
            pos(radius-a-radius_t)
            pos(outer-abs(z)-radius_t)
            if k:
                sep.append(z-self.x[2*k-2][1]-radius_t-last)
                pos(sep[-1])
            last=radius_t
            struts.append((-fr[2*k+1]/m,V(self.hw['radial'][k]),b-a))
            for side in (0,1):
                axial[side]+=fz[2*k+side]/m
                if k!=7:
                    struts.append((axial[side],V(self.hw['axial'][k][side]),
                                   self.x[2*k+2][1]-z))
        # Equality here follows algebraically from the mirror pairs. A
        # numerical interval containing zero alone would not prove balance.
        assert all(x.lo<=0<=x.hi for x in axial)
        for force,area,length in hoops+struts:
            pos(force)
            pos(length-V('1e-8'))
            pos(area)
        gauge=imin(self.w,self.h)/2
        young=107000000000
        for _,area,_ in struts:
            radius_s=(area/PI).sqrt()
            pos(radius-self.x[1][0]-radius_s)
            pos(outer-self.x[-1][1]-radius_s)
            pos(self.x[0][0]*sin_small(PI/m)-radius_s)
        pos(20-radius)
        pos(35-(radius.sq()+outer.sq()).sqrt())
        tie_util=imax(*(f/(SIGT*a) for f,a,_ in hoops))
        comp_util=imax(*(f/(SIGC*a) for f,a,_ in struts))
        price_util=imax(*(4*f*SF*l.sq()/(a*PI.sq()*young*gauge.sq()) for f,a,l in struts))
        euler_util=imax(*(4*f*SF*l.sq()/(PI*young*a.sq()) for f,a,l in struts))
        pos(1-imax(tie_util,comp_util,price_util,euler_util))
        ties=sum(a*l*m*1570 for _,a,l in hoops)
        rods=sum(a*l*m*4420 for _,a,l in struts)
        # Assert equality of force-length and projected virtual work via
        # independent expressions, in addition to the analytic proof.
        pricing=sum(f*l*m*CT for f,_,l in hoops)+sum(f*l*m*CC for f,_,l in struts)
        assert (pricing-state['work']).lo<=0<=(pricing-state['work']).hi
        virial=abs(1-state['trace']/energy)
        pos(V('.12')-virial)
        # Comparison with the square of the kernel's Fourier multiplier.
        smooth=self.kernels(2)[0]
        j=[a/4 for a in self.drive for _ in range(4)]
        field_lo=sum(a*b for a,b in zip(j,self.fields(smooth,j)))/2
        pos(field_lo-V('.9')*energy)
        pack=self.pack(self.fill)
        beams=self.beams(beam_depth)
        mass=pack+beams+ties+rods
        score=energy/(3600*mass)
        pos(score-20)
        margin=1-V('.85')*state['need']/self.fill
        pos(margin-V('.15'))
        return dict(energy_Wh=energy/3600,diameter_m=2*radius,height_m=height,peak_T=state['peak'],
                    stray_35m_mT=self.stray(A,B),
                    margin=margin,bearing_MPa=state['bearing']/1000000,strain=state['strain'],
                    gram_min_cholesky=self.min_pivot,virial_error=virial,
                    field_energy_error_upper=1-field_lo/energy,hoop_clearance_m=imin(*sep),
                    beam_util=beam_util,tie_util=tie_util,strut_util=comp_util,
                    gauge_util=price_util,euler_util=euler_util,
                    conductor_kg=8500*self.volume*self.fill,matrix_kg=1500*self.volume*(1-self.fill),
                    beams_kg=beams,ties_kg=ties,rods_kg=rods,kg=mass,wh_kg=score,
                    truss_strength_floor_kg=state['work'])

    def upper(self,grade,energy):
        # q=A/(A+B) normalizes both drives, including the two endpoints.
        # Positive cross coefficients. Bound scale jointly from energy and q.
        g=1-grade
        unit=self.energy(grade,g)
        if unit.lo<=0:return None
        scale=(energy/unit).sqrt()
        v=self.state(grade*scale,g*scale)
        if v['bearing'].lo>100000000*S or v['fill'].lo>V('.95').hi:
            return V(0)
        mass=self.pack(v['fill'])+v['beams']+imax(0,v['work'],CT*v['trace'])
        return energy/(3600*mass)


def cover(p,score,tolerance):
    queue=[(V(0),V(1),LOW,HIGH,0)]
    leaves=[]
    while queue:
        a,b,c,d,depth=queue.pop()
        assert depth<=48
        bound=p.upper(hull(a,b),hull(c,d))
        if bound is not None and bound.hi<=score.lo+tolerance.lo:
            leaves.append([a.lo,b.hi,c.lo,d.hi,bound.hi,depth])
        elif depth<14 or (b-a).hi*S>((d-c)/LOW).hi*S:
            mid=(a+b)/2
            queue.extend([(a,mid.upper(),c,d,depth+1),(mid.lower(),b,c,d,depth+1)])
        else:
            mid=(c+d)/2
            queue.extend([(a,b,c,mid.upper(),depth+1),(a,b,mid.lower(),d,depth+1)])
    return leaves


def main():
    if not __debug__:raise RuntimeError('Assertions required')
    args=argparse.ArgumentParser()
    args.add_argument('name',nargs='?',default='four_rings')
    args.add_argument('--cover',action='store_true')
    opt=args.parse_args()
    p=Problem(HERE/f'{opt.name}.json')
    witness=p.verify()
    data={k:v.display(10) for k,v in witness.items()}
    if opt.cover:
        leaves=cover(p,witness['wh_kg'],V('.05'))
        hi=max(x[4] for x in leaves)
        data.update(cells=len(leaves),max_depth=max(x[5] for x in leaves),
                    upper_wh_kg=I(hi,hi).display(10)[1],
                    absolute_gap_wh_kg=(I(hi,hi)-witness['wh_kg']).display(10)[1])
        save(HERE/f'{opt.name}_cells.json',dict(scale=S,columns=[
            'q_lo','q_hi','joules_lo','joules_hi','upper_Wh_kg','depth'],cells=leaves))
        save(HERE/f'{opt.name}_certificate.json',data)
    print(json.dumps(data,indent=2))


if __name__=='__main__':main()
