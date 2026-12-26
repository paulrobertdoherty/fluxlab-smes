"""Cross-section quadrature and load tests in the circular angular limit.

The installed hardware exists ONLY for the two-by-two load paths. The other
rows test winding requirements, not the feasibility of the original bars.
"""
import math
from math import pi,tau,hypot,sqrt,sin,cos
import numpy as np

from common import CONTROLS,HERE,TARGET,read,table,WORK
from work_bound import raw
from axis_model import magnet,critical,CT,CC


def config(q):
    c=q['config']
    curves=c['curves']
    r=curves[0]['u'][0][0]
    assert all(v['u'][0][0]==v['v'][0][1]==r for v in curves)
    return dict(r=r,w=c['build'],h=c['height'],z=[v['center'][2] for v in curves],
                st=q['stations'],drives=[v['current']*c['turns'] for v in c['poses']])


def circular(c,k=2,operating=False,surface=1.,payload=False,field=magnet):
    """Continuous angular integration, k by k equal cells, with optional fixed drive."""
    n=len(c['z'])
    r,w,h,s=c['r'],c['w'],c['h'],c['st']
    p,j,b,f,M=field(c,k,k)
    gain=sum(c['drives'])/j.sum() if operating else 1.
    amps=j.reshape(n,-1).sum(1)*gain
    peak=b.reshape(n,-1).max(1)*gain+surface*2.e-7*amps/sqrt(w*h/pi)
    f*=gain**2
    delta=pi/s
    L=2*r*sin(delta)
    loads=np.linalg.norm(f,axis=1).reshape(n,-1).sum(1)*1.25/s
    bearing=loads/(w*L)
    strain=bearing/65e9+.0001/(2*r-hypot(w,h))
    current_limit=critical(peak,strain)
    required=np.divide(amps,w*h*.85*current_limit,out=np.full(n,np.inf),where=current_limit>0)
    torque=((p[:,1]-np.repeat(c['z'],k*k))*f[:,0]-(p[:,0]-r)*f[:,1]).reshape(n,-1).sum(1)
    sinc=sin(delta)/delta
    M_b=loads*L/4+np.abs(sinc*torque-r*(sinc-cos(delta))*f[:,1].reshape(n,-1).sum(1))/s
    depth=np.sqrt(6*M_b/(1312e6*w))
    beam_mass=1570*depth.sum()*s*w*L
    # Radial + vertical cuts. Optimistic bar pricing can ignore Euler.
    F=f.reshape(n*k,k,2)
    Fr=F[:,:,0].sum(0)
    tail=np.cumsum(Fr[::-1])[::-1]
    radial=np.maximum(CT*tail,-CC*tail)@np.diff(np.r_[0,p[:k,0]])
    lower=np.cumsum(F[:,:,1].sum(1))[:-1]
    axial=np.maximum(CC*lower,-CT*lower)@np.diff(p[::k,1])
    fill=max(.05,required.max())
    kg=n*tau*r*w*h*(1500+7000*fill)
    energy=TARGET*gain**2
    data=dict(k=k,energy_kwh=energy,peak_t=peak.max(),bearing_mpa=bearing.max()*1e-6,
              strain=strain.max(),fill_needed=required.max(),repacked_kg=kg,
              minimum_beam_kg=beam_mass,cut_kg=radial+axial,
              optimistic_wh_kg=energy*1000/(kg+beam_mass+axial+radial),
              virial_error=abs(1-np.sum(p*f)/(3.6e6*energy)))
    if payload:data.update(p=p,f=f,amps=amps,depth=depth,peak=peak,required=required)
    return data


def grid_tests(name):
    q=read(HERE/f'{name}.json')
    c=config(q)
    fill=q['config']['fill']
    for k in (2,3,4,6,8,12,16):
        row=circular(c,k,True)
        margin=1-.85*row['fill_needed']/fill
        tuned=circular(c,k)
        yield dict(name=name,fill=fill,margin=margin,**row,
            matched_gain=sqrt(TARGET/row['energy_kwh']),
            matched_fill=tuned['fill_needed'],matched_bearing_mpa=tuned['bearing_mpa'],
            matched_optimistic_wh_kg=tuned['optimistic_wh_kg'])


def variations(name):
    q=read(HERE/f'{name}.json')
    c=config(q)
    h=q['ring']
    m=h['sectors']
    fill=q['config']['fill']
    for param,deltas in (
        ('nominal',[0.]),('current_fraction',[-.001,-.0001,.0001,.001]),
        ('area_fraction',[-.01,-.002,.01]),('beam_depth_fraction',[-.01,.01]),
        ('fill_change',[-.0002,.0002]),('width_m',[-.001,.001]),('height_m',[-.001,.001]),
        ('radius_m',[-.001,.001]),('pitch_m',[-.001,.001])):
        for dx in deltas:
            item={param:dx}
            d=dict(c,r=c['r']+item.get('radius_m',0.),w=c['w']+item.get('width_m',0.),
                   h=c['h']+item.get('height_m',0.),
                   z=np.asarray(c['z'])+np.arange(-1.5,2.,1.)*item.get('pitch_m',0.),
                   drives=np.asarray(c['drives'])*(1+item.get('current_fraction',0.)))
            state=circular(d,2,True,payload=True)
            actual=fill+item.get('fill_change',0.)
            A=1+item.get('area_fraction',0.)
            hoop=A*np.asarray(h['hoop'])
            radial=A*np.asarray(h['radial'])
            axial=A*np.asarray(h['axial'])
            depth=np.asarray(h['depth'])*(1+item.get('beam_depth_fraction',0.))
            F=state['f'].reshape(8,2,2)
            x=state['p'].reshape(8,2,2)
            lengths=np.diff(x[:,:,1],axis=0)
            S=sin(pi/m)
            H=F[:,:,0].sum(1)/(2*m*S)
            D=-F[:,1,0]/m
            N=np.cumsum(F[:,:,1],axis=0)[:-1]/m
            assert min(D.min(),H.min(),N.min())>0
            gap=np.diff(x[:,0,1])-np.convolve(np.sqrt(hoop/pi),[1,1],mode='valid')
            rods=np.r_[N.flatten(),D]
            lengths=np.r_[lengths.flatten(),np.diff(x[:,:,0],axis=1).flatten()]
            areas=np.r_[axial.flatten(),radial]
            euler=np.max(4*1.5*rods*lengths**2/(pi*107e9*areas**2))
            comp=np.max(rods/(552e6*areas))
            tie=np.max(H/(1312e6*hoop))
            beam=np.max((state['depth']/depth)**2)
            margin=1-.85*state['fill_needed']/actual
            diameter=2*d['r']+hypot(d['w'],d['h'])
            pack=4*tau*d['r']*d['w']*d['h']*(1500+7000*actual)
            kg=pack+m*(4420*areas@lengths+1570*hoop@(2*S*x[:,0,0]))
            kg+=1570*depth.sum()*d['st']*d['w']*2*d['r']*sin(pi/d['st'])
            violations='|'.join(k for k,v in [
                ('energy',abs(state['energy_kwh']/TARGET-1)>.0002),('margin',margin<.15),
                ('bearing',state['bearing_mpa']>100.),('strain',state['strain']>.0025),
                ('beam',beam>1),('tie',tie>1),('compression',comp>1),('Euler',euler>1),
                ('diameter',diameter>40.),('hoop space',min(gap)<0)] if v)
            yield dict(name=name,parameter=param,change=dx,energy_kwh=state['energy_kwh'],
                       peak_t=state['peak_t'],bearing_mpa=state['bearing_mpa'],margin=margin,
                       beam=beam,tie=tie,compression=comp,euler=euler,diameter_m=diameter,
                       kg=kg,wh_kg=state['energy_kwh']*1000/kg,failed_tests=violations)


def scenarios():
    for name in (*CONTROLS,'four_rings_256','A4_311_256'):
        r=raw(name,10)['result']
        assert r['feasible']
        # Place one allowance at each distinct structural vertex, irrespective
        # of valence. Idealized coincident endpoints count once.
        nodes={tuple(round(x,7) for x in p) for b in r['structures'] for p in b['link']}
        e=r['energy_kwh']*1000
        kg=r['mass_kg']
        for per in (0,5,20,30,50):
            included=kg+per*len(nodes)
            yield dict(name=name,vertices=len(nodes),kg_per_vertex=per,kg=included,
                wh_kg=e/included,spare_at_20_kg=e/20-included,
                break_even_kg_per_vertex=(e/20-kg)/len(nodes),stray_mt=r['stray_mt'],
                **{f'passes_{cap}mT':int(r['stray_mt']<=cap) for cap in (230,240,250,270,300)})


if __name__=='__main__':
    names=('four_rings','A4_311')
    table(HERE/'grid_sensitivity.csv',(v for n in names for v in grid_tests(n)))
    table(HERE/'tolerances.csv',(v for n in names for v in variations(n)))
    table(HERE/'connection_and_field.csv',scenarios())
