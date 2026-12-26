"""O2b. Fixed support mesh under changes to the transverse field quadrature.

The nodal loads are defined by a work-conserving projection in this model.
Read WIDE.md for the per-span beam check and what load transfer omits.
"""
from fractions import Fraction as Q
import argparse
import json

from common import HERE,WORK,save,table,base,loop
from certificate import (exact,LOW,HIGH,V,I,S,PI,TAU,C,SF,SIGT,SIGC,LIMIT,BC,CT,CC,
                         sin_small,imax,imin,pos,cholesky)
from wide_fields import DIM,GRIDS,read_rows

R,W,H,PITCH=[Q(x,10**6) for x in DIM]
Z=[PITCH*Q(i,2) for i in (-3,-1,1,3)]
G=[Q('-0.5'),Q('-0.2'),Q('0.15'),Q('0.5')]
RHO=[R+g*W for g in G]
A=Q('.34')
Y=[z+side*A for z in Z for side in (-1,1)]
N=128
SIN=sin_small(PI/N)
SINC=SIN/(PI/N)
COS=(1-SIN.sq()).sqrt()
L=2*V(R)*SIN
AREA=V(W*H)
DIAG=V(W*W+H*H).sqrt()
BEND=V('.0001')/(2*V(R)-DIAG)


def setup():
    amps=[16694.57,16880.25,16880.25,16694.57]
    cfg=base(family='curve_3d',count=4,curves=[loop(float(z),float(R)) for z in Z],
        connection='independent',poses=[dict(current=v) for v in amps],
        build=float(W),height=float(H),fill=.244,current=max(amps))
    return dict(config=cfg,model='O2b',stations=N,sectors=N,
                radial_m=list(map(float,RHO)),vertical_m=list(map(float,Y)))


def validate(q):
    # Verify all material and geometry inputs against the declared model.
    ref=json.loads(json.dumps(setup()),parse_float=Q)
    for key,value in ref.items():assert q[key]==value,key
    pos(V(20)-V(R)-DIAG/2)
    pos(V(PITCH)-DIAG-V(R)*(TAU/1024).sq()/4)
    pos(V(R)-DIAG/2-V('.02'))
    pos(V(A-H/2))
    pos(V(PITCH-2*A))
    pos(V(R-W/2))


def radial_weights(k):
    for b in range(k):
        x=Q(2*b+1-k,2*k)
        j=next(i for i in range(3) if G[i]<=x<=G[i+1])
        t=(x-G[j])/(G[j+1]-G[j])
        assert (1-t)*RHO[j]+t*RHO[j+1]==R+W*x
        yield V(R+W*x),((j,V(1-t)),(j+1,V(t)))


def loads(k,amps):
    """Compute the independent field and the exact bilinear generalized loads."""
    rows=read_rows(k)
    weights=list(radial_weights(k))
    lower=[]
    matrix=[]
    total=V(0)
    smooth=V(0)
    work=V(0)
    peak=[]
    depth=[]
    bearings=[]
    strains=[]
    need=[]
    for i in range(2):
        at=V(amps[i])
        gross,torque,fz,mx=V(0),V(0),V(0),V(0)
        inductance=[V(0)]*4
        F=[[[V(0),V(0)] for _ in RHO] for _ in range(2)]
        for b in range(k):
            y=H*Q(2*b+1-k,2*k)
            t=(y+A)/(2*A)
            assert 0<t<1 and (1-t)*Y[2*i]+t*Y[2*i+1]==Z[i]+y
            axial=[V(1-t),V(t)]
            for r,coefs in weights:
                line=next(rows)
                br,bz=V(0),V(0)
                for j,(m,u,v,ms) in enumerate(line):
                    inductance[j]+=m
                    br+=u*amps[j]
                    bz+=v*amps[j]
                    smooth+=ms*amps[j]*amps[i]
                field=(br.sq()+bz.sq()).sqrt()
                mx=imax(mx,field)
                d=TAU*r*at/(k*k)
                X,Yf=d*bz,-d*br
                gross+=d*field
                torque+=y*X-(r-R)*Yf
                fz+=Yf
                work+=2*(r*X+(V(Z[i])+y)*Yf)
                for j,u in coefs:
                    for l,w in enumerate(axial):
                        a=u*w
                        F[l][j][0]+=a*X
                        F[l][j][1]+=a*Yf
        matrix.append([a/(k*k) for a in inductance])
        total+=sum(m*j for m,j in zip(matrix[-1],amps))*amps[i]
        lower.extend(F)
        peak.append(mx+V('2e-7')*at/(AREA/PI).sqrt())
        bearing=C*gross/(L*W*N)
        bearings.append(bearing)
        strain=BEND+bearing/65000000000
        strains.append(strain)
        pos(BC-peak[-1])
        pos(LIMIT-strain)
        cap=2_000_000_000*(1-peak[-1]/BC)/(1+peak[-1]/5)*(1-(strain/LIMIT).sq())
        need.append(at/(AREA*V('.85')*cap))
        bend=(C*gross*L/4+abs(SINC*torque-V(R)*(SINC-COS)*fz))/N
        depth.append((6*bend/(V(W)*SIGT)).sqrt())
    # Reversed z and reflected sources give the other two rows exactly.
    matrix+=[list(reversed(row)) for row in reversed(matrix)]
    pivot=cholesky(matrix)
    for j in range(4):
        for l in range(j):
            dif=matrix[j][l]-matrix[l][j]
            assert dif.lo<=0<=dif.hi
    force=lower+[[[x,-y] for x,y in row] for row in reversed(lower)]
    proj=sum(V(r)*a+V(z)*b for z,row in zip(Y,force) for r,(a,b) in zip(RHO,row))
    assert (work-proj).lo<=0<=(work-proj).hi
    stray=V(0)
    for row in rows:
        br=sum(a*s[1] for a,s in zip(amps,row))
        bz=sum(a*s[2] for a,s in zip(amps,row))
        stray=imax(stray,(br.sq()+bz.sq()).sqrt()*1000)
    return dict(k=k,energy=total,field_floor=smooth/(k*k),work=work,force=force,pivot=pivot,
                stray=stray,peak=imax(*peak),strain=imax(*strains),bearing=imax(*bearings),
                need=imax(*need),depth=depth+depth[::-1])


def network(v):
    # Hoop reactions on the two innermost columns. Radial compression carries
    # the two outside cells inward to column 1. A priced unloaded link joins
    # the two inside columns. Positive entries below are force magnitudes.
    heights=[]
    h=[]
    d=[]
    a=[]
    section=[V(0)]*4
    for i,row in enumerate(v['force']):
        x=[p[0] for p in row]
        h.extend([x[0]/(2*N*SIN),sum(x[1:])/(2*N*SIN)])
        d.extend([V(0),-(x[2]+x[3])/N,-x[3]/N])
        for j in range(4):section[j]+=row[j][1]/N
        if i<7:
            a.extend(section)
            heights.extend([V(Y[i+1]-Y[i])]*4)
    assert all(x.lo<=0<=x.hi for x in section)
    lengths=[V(b-u) for u,b in zip(RHO,RHO[1:])]*8
    gauges=[V(H/2)]*(len(d)+len(a))
    assert all(x.lo>0 for x in h+a+d[1::3]+d[2::3])
    lengths+=heights
    rods=d+a
    # Reference-gauge and solid-circle sizing.
    req_rod=[imax(V('.0001'),f/SIGC,4*f*SF*l.sq()/(PI.sq()*107000000000*g.sq()),
                 (4*f*SF*l.sq()/(PI*107000000000)).sqrt())
             for f,l,g in zip(rods,lengths,gauges)]
    return dict(hoop=h,rods=rods,lengths=lengths,hoop_area=[f/SIGT for f in h],
                rod_area=req_rod,depth=v['depth'])


def ceil_schedule(vals,gain,factor):
    result=[]
    for x in vals:
        n=-((-(x*gain).hi*factor)//S)
        result.append(n/factor)
    return result


def size(q,states):
    frames=[network(v) for v in states]
    def common(key,gain,scale):
        return ceil_schedule([imax(*values) for values in zip(*(f[key] for f in frames))],
                             V(gain),scale)
    rods=common('rod_area','1.012',10**6)
    q['installed']=dict(depth_m=common('depth','1.006',10**4),
        hoop_m2=common('hoop_area','1.012',10**6),radial_m2=rods[:24],vertical_m2=rods[24:])
    return q


def verify(q,v):
    """Full fixed-hardware test. The returned intervals alone do not prove balance."""
    validate(q)
    m=q['installed']
    frame=network(v)
    fill=V(q['config']['fill'])
    depth=list(map(V,m['depth_m']))
    ht=list(map(V,m['hoop_m2']))
    rod=list(map(V,m['radial_m2']+m['vertical_m2']))
    assert (len(depth),len(ht),len(m['radial_m2']),len(m['vertical_m2']))==(4,16,24,28)
    for e in depth+ht+rod:
        pos(e)
        pos(2-e)
    pos(V(H)-imax(*depth))
    f,l=frame['rods'],frame['lengths']
    u_beam=imax(*[(a/b).sq() for a,b in zip(v['depth'],depth)])
    u_hoop=imax(*[a/(SIGT*b) for a,b in zip(frame['hoop'],ht)])
    u_rod=imax(*[a/(SIGC*b) for a,b in zip(f,rod)])
    u_euler=imax(*[4*x*SF*y.sq()/(PI*107000000000*z.sq()) for x,y,z in zip(f,l,rod)])
    u_gauge=imax(*[4*x*SF*y.sq()/(PI.sq()*107000000000*V(H/2).sq()*z)
                   for x,y,z in zip(f,l,rod)])
    arc=[2*SIN*r for r in RHO[:2]]*8
    moment=N*(sum(x*y for x,y in zip(frame['hoop'],arc))-sum(x*y for x,y in zip(f,l)))
    assert (moment-v['work']).lo<=0<=(moment-v['work']).hi
    # Geometric envelope and spacing of parallel bars. Distinct systems,
    # like the beams and the winding, still share volume in this idealization.
    hoop_r=[(ar/PI).sqrt() for ar in ht]
    rod_r=[(ar/PI).sqrt() for ar in rod]
    radius=V(R)+DIAG/2
    top=V(Z[-1])+DIAG/2
    for i in range(8):
        for j in range(2):
            tr=hoop_r[2*i+j]
            radius=imax(radius,V(RHO[j])+tr)
            top=imax(top,abs(V(Y[i]))+tr)
            if i:pos(V(Y[i]-Y[i-1])-tr-hoop_r[2*i-2+j])
        pos(V(RHO[1]-RHO[0])*COS-hoop_r[2*i]-hoop_r[2*i+1])
        for j in range(3):
            rr=rod_r[3*i+j]
            radius=imax(radius,V(RHO[j+1])+rr)
            top=imax(top,abs(V(Y[i]))+rr)
    for i in range(7):
        for j in range(4):
            rr=rod_r[24+4*i+j]
            radius=imax(radius,V(RHO[j])+rr)
            top=imax(top,imax(abs(V(Y[i])),abs(V(Y[i+1])))+rr)
    pos(V(RHO[0])*SIN-imax(*rod_r))
    pos(imin(*[V(b-a) for a,b in zip(RHO,RHO[1:])])-2*imax(*rod_r))
    pos(imin(*[V(b-a) for a,b in zip(Y,Y[1:])])-2*imax(*rod_r))
    pos(20-radius)
    pos(35-(radius.sq()+top.sq()).sqrt())
    for key,columns in [('depth_m',1),('hoop_m2',2),('radial_m2',3),('vertical_m2',4)]:
        rows=[m[key][j:j+columns] for j in range(0,len(m[key]),columns)]
        assert rows==rows[::-1]
    pack_vol=4*TAU*R*AREA
    sc=pack_vol*8500*fill
    matrix=pack_vol*1500*(1-fill)
    beams=1570*N*L*W*sum(depth)
    ties=1570*N*sum(x*y for x,y in zip(ht,arc))
    rods=4420*N*sum(x*y for x,y in zip(rod,l))
    mass=sc+matrix+beams+ties+rods
    energy=v['energy']
    score=energy/(3600*mass)
    margin=1-V('.85')*v['need']/fill
    virial=abs(v['work']/energy-1)
    delta=1-v['field_floor']/energy
    tests=dict(band_low=energy-LOW,band_high=HIGH-energy,margin=margin-V('.15'),
               bearing=V(100000000)-v['bearing'],strain=LIMIT-v['strain'],
               hardware=1-imax(u_beam,u_hoop,u_rod,u_euler,u_gauge),
               virial=V('.12')-virial,field=V('.10')-delta,target=score-20)
    issues=[k for k,a in tests.items() if a.lo<=0]
    out=dict(energy_Wh=energy/3600,wh_kg=score,kg=mass,conductor_kg=sc,matrix_kg=matrix,
        beams_kg=beams,hoops_kg=ties,rods_kg=rods,spare_kg=energy/72000-mass,
        peak_T=v['peak'],margin=margin,required_fill=v['need'],bearing_MPa=v['bearing']/1000000,
        strain=v['strain'],beam=u_beam,tie=u_hoop,compression=u_rod,euler=u_euler,gauge=u_gauge,
        field_error_upper=delta,virial_error=virial,pivot=v['pivot'],stray_35m_mT=v['stray'],
        diameter_m=2*radius,height_m=2*top)
    return out,issues


def states(grids):
    q=setup()
    amp=[V(str(p['current']))*1000 for p in q['config']['poses']]
    for k in grids:
        v=loads(k,amp)
        print(k,'Wh',v['energy']/3600,'fill',v['need'],'field',v['peak'],'stray',v['stray'],flush=True)
        yield v


def main():
    if not __debug__:raise RuntimeError('Assertions required')
    parser=argparse.ArgumentParser()
    parser.add_argument('--size',action='store_true')
    parser.add_argument('k',nargs='*',type=int,default=GRIDS)
    args=parser.parse_args()
    vs=list(states(args.k))
    file=HERE/'wide.json'
    if args.size:
        q=size(setup(),vs)
        save(file,q)
    q=exact(file)
    ledger={}
    for v in vs:
        result,issues=verify(q,v)
        print(v['k'],result['wh_kg'],result['margin'],result['diameter_m'],issues,flush=True)
        ledger[str(v['k'])]=dict(issues=issues,**{k:x.display(11) for k,x in result.items()})
    if tuple(args.k)==GRIDS:
        assert all(not item['issues'] for item in ledger.values())
        save(HERE/'wide_certificate.json',ledger)
    elif args.k==[2,4,8,16] and not args.size:
        assert all(item['issues'] for item in ledger.values())
        save(HERE/'wide_rejections.json',ledger)


if __name__=='__main__':main()
