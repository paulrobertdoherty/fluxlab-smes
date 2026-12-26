"""Exact bounds from integer hypotheses. Optional solver-load extraction is numerical."""
import argparse
from fractions import Fraction as Q
import math
import sys

from common import HERE, WORK, ROOT, CONTROLS, LEVELS, read, save, table

TIE = Q(1570, 1_312_000_000)
STRUT = Q(4420, 552_000_000)
UM = 10**6
A = Q(36674233)
LOW, HIGH = A * Q(4999,5000), A * Q(5001,5000)
CASES = [(name,l) for name in CONTROLS for l in LEVELS]


def raw(name,level):
    if name in CONTROLS:
        original=ROOT/f'target/bundle_sweep/{name}_{level}.json'
        if original.exists():
            return read(original)
    return read(WORK/f'raw/{name}_{level}.json')


def extract(name,level):
    sys.path.insert(0, str(HERE.parents[1]/'force_balance'))
    from results import member_loads
    item=raw(name,level)
    c=item['request']['config']
    r=item['result']
    n=item['request'].get('stations',128)*c['count']
    assert r['feasible'] and r['level']==level and r['current_margin']>=.15
    assert c['fill']>0 and c['connection'] in ('series','independent')
    assert len(r['packs'])==len(r['loads'])==c['count']
    if c['connection']=='series':
        assert not c['poses']
        electrical={}
    else:
        # Allow a common scale on a fixed vector of signed drives. Different
        # packs may have different areas. Keep magnitudes for the fill law.
        electrical=dict(pack_drive_area=[[math.floor(abs(p['current'])*p['turns']),
                           math.ceil(p['build']*p['height']*UM)] for p in r['packs']])
    _,beams,local,bars=member_loads(r,n)
    nodes={tuple(b['link'][0]):[0.,0.,0.] for b in beams}
    assert len(nodes)==n
    for p in local:
        a,b=p['link']
        if tuple(a) in nodes:
            f=p['stress_pa']*math.pi*p['outer']**2/p['height']
            for i in range(3):
                nodes[tuple(a)][i]+=f*(b[i]-a[i])
    # Check global equilibrium from the installed bars as well as the solver metric.
    check={p:list(f) for p,f in nodes.items()}
    for p in bars:
        a,b=p['link']
        f=p['stress_pa']*math.pi*p['outer']**2/p['height']
        for x,sign in [(a,1),(b,-1)]:
            rem=check.setdefault(tuple(x),[0.,0.,0.])
            for i in range(3):
                rem[i]+=sign*f*(b[i]-a[i])
    err=max(abs(v) for row in check.values() for v in row)
    assert err < 1., err
    # Integer coordinates in micrometres, forces in newtons. Hypothesis
    # widths below allow one unit on EACH component, not merely nearest rounding.
    coords=[[round(x*UM) for x in p]+[round(v) for v in f] for p,f in nodes.items()]
    volume=r['mass']['conductor']/(8500*c['fill'])
    return dict(name=name,level=level,coils=c['count'],stations=coords,
                energy_lo_Wh=math.floor(r['energy_kwh']*1000),energy_hi_Wh=math.ceil(r['energy_kwh']*1000),
                fixed_lo_kg=math.floor(r['mass_kg']-math.fsum(x['mass'] for x in bars)),
                local_lo_kg=math.floor(math.fsum(x['mass'] for x in local+beams)),
                pickup_lo_kg=math.floor(math.fsum(x['mass'] for x in local)),
                beam_lo_g=[math.floor(x['mass']*1000) for x in beams],
                volume_lo_litre=math.floor(volume*1000),area_hi_mm2=math.ceil(c['build']*c['height']*UM),
                drive_lo_At=math.floor(c['current']*c['turns']),
                field_strain_lo=[[math.floor(l['peak_t']*UM),math.floor(l['strain']*10**9)] for l in r['loads']],
                **electrical)


def work_cut(pairs):
    # Distances in micrometres, forces in N. Choose a piecewise-linear test
    # with slope TIE or -STRUT on each interval, zero displacement at 0.
    ordered=sorted(pairs+[(0,0)])
    total=sum(v for _,v in ordered)
    tail=0
    result=Q(0)
    hi=ordered[-1][0]
    for x,f in reversed(ordered):
        dx=hi-x
        if dx:
            # For intervals on the negative side the anchored work uses
            # minus the sum of forces on the left instead of the right.
            value=tail if x>=0 else tail-total
            result+=dx*max(TIE*value,-STRUT*value)
        tail+=f
        hi=x
    return result/UM


def work_floor(h):
    # Round the radial force down to integer N plus at most 1 N error.
    # This avoids denominators growing as products of hundreds of radii.
    radii=[]
    axial=[]
    penalty=Q(0)
    for x,y,z,fx,fy,fz in h['stations']:
        r=math.isqrt(x*x+y*y)
        assert r>0
        radii.append((r,(x*fx+y*fy)//r))
        axial.append((z,fz))
        # ||delta x|| <= 2 um, ||delta F|| <= 2 N. Radial normalization
        # at the truncated radius costs at most an additional 2 um * STRUT.
        penalty+=STRUT*(2*(abs(x)+abs(y)+abs(z)+2)+4*(abs(fx)+abs(fy)+abs(fz))+r)
    raw_cost=work_cut(radii)+work_cut(axial)
    return max(Q(0),raw_cost-penalty/UM)


def sqrt_lo(q):
    return Q(math.isqrt((q.numerator*10**24)//q.denominator),10**12)


def fill_floor(h, s):
    a=sqrt_lo(s)
    j0=Q(2_000_000_000)
    bc=Q('27.6')*(1-(Q('4.2')/18)**2)
    need=Q(1,20)
    inputs=h.get('pack_drive_area',[(h['drive_lo_At'],h['area_hi_mm2'])]*h['coils'])
    assert len(inputs)==len(h['field_strain_lo'])==h['coils']
    for (b,e),(drive,area) in zip(h['field_strain_lo'],inputs):
        assert drive>0 and area>0
        B=b*a/UM
        strain=min(Q(1),s)*e/10**9
        assert B<bc and strain<Q(1,400)
        jc=j0*(1-B/bc)/(1+B/5)*(1-(strain*400)**2)
        need=max(need,drive*a*UM/(Q(85,100)*area*jc))
    return need


def rectangle(h, truss, elo, ehi):
    """Lower bound the mass throughout a Wh interval, same local topology."""
    s=elo/h['energy_hi_Wh']
    pack=Q(h['volume_lo_litre'],1000)*(1500+7000*fill_floor(h,s))
    mass=pack+h['local_lo_kg']*min(s,sqrt_lo(s))+s*truss
    return ehi/mass


def subdivide(h,truss,n=32):
    delta=(HIGH-LOW)/n
    return max(rectangle(h,truss,LOW+i*delta,LOW+(i+1)*delta) for i in range(n))


def report(h, truss, graph=None):
    s=LOW/h['energy_hi_Wh']
    fixed=Q(h['energy_hi_Wh'])/(h['fixed_lo_kg']+truss)
    row=dict(name=h['name'],level=h['level'],cut_floor_kg=math.floor(truss),
             fixed_upper_mWh_kg=math.ceil(1000*fixed),
             fill_floor_ppm=math.floor(UM*fill_floor(h,s)),
             drive_fill_upper_mWh_kg=math.ceil(1000*subdivide(h,truss)))
    if graph is not None:
        row.update(graph_floor_kg=math.floor(graph),
                   graph_fixed_upper_mWh_kg=math.ceil(Q(h['energy_hi_Wh']*1000)/(h['fixed_lo_kg']+graph)),
                   graph_drive_fill_upper_mWh_kg=math.ceil(1000*subdivide(h,graph)))
    return row


def common_structure(items,cuts,graphs):
    """Relax the same installed hardware requirement, retaining separate
    beam, pickup and global bars. A member may be reused between load cases
    for free within its class. Do not add masses from separate meshes.
    """
    assert len(items)==len(cuts)==len(graphs) and len(items)>1
    assert len({len(h['beam_lo_g']) for h in items})==1
    assert all(len(h['beam_lo_g'])==len(h['stations']) for h in items)
    assert len({h['name'] for h in items})==1
    # Scale s = (I/I0)^2 must be compatible with every input energy.
    s0=max(LOW/h['energy_hi_Wh'] for h in items)
    s1=min(HIGH/h['energy_lo_Wh'] for h in items)
    assert 0<s0<=s1
    beams=Q(sum(max(x) for x in zip(*(h['beam_lo_g'] for h in items))),1000)
    pickup=max(h['pickup_lo_kg'] for h in items)
    volume=Q(max(h['volume_lo_litre'] for h in items),1000)
    def interval(a,b,global_kg):
        pack=volume*(1500+7000*max(fill_floor(h,a) for h in items))
        mass=pack+beams*sqrt_lo(a)+pickup*min(a,sqrt_lo(a))+global_kg*a
        return min(HIGH,b*max(h['energy_hi_Wh'] for h in items))/mass
    def bound(floor):
        t=(s1-s0)/32
        return math.ceil(1000*max(interval(s0+i*t,s0+(i+1)*t,floor) for i in range(32)))
    return dict(name=items[0]['name'],beam_lo_g=int(beams*1000),pickup_lo_kg=pickup,
                fill_floor_ppm=math.floor(UM*max(fill_floor(h,s0) for h in items)),
                cut_common_upper_mWh_kg=bound(max(cuts)),
                graph_common_upper_mWh_kg=bound(max(graphs)))


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--extract',action='store_true')
    p.add_argument('--graph',action='store_true')
    args=p.parse_args()
    if not __debug__:raise RuntimeError('Enable assertions.')
    file=HERE/'work_inputs.json'
    if args.extract:
        save(file,[extract(*case) for case in CASES])
    inp=read(file)
    assert [(v['name'],v['level']) for v in inp]==CASES
    rows=[]
    cuts=[]
    graphs=[]
    for h in inp:
        cost=work_floor(h)
        graph=None
        if args.graph:
            from graph import check
            graph=check(h)
            cuts.append(cost)
            graphs.append(graph)
        row=report(h,cost,graph)
        rows.append(row)
        print(row,flush=True)
    if args.graph:
        table(HERE/'work_bounds.csv',rows)
        common=[common_structure(inp[i:i+4],cuts[i:i+4],graphs[i:i+4]) for i in (0,4)]
        table(HERE/'work_common.csv',common)


if __name__=='__main__':
    main()
