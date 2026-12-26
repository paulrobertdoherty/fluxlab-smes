"""Necessary fixed-structure check. A failed beam alone excludes the whole assembly."""
import math
from common import HERE,LEVELS,CONTROLS,table
from work_bound import raw


def beam_report(name):
    src=[raw(name,l) for l in LEVELS]
    cfg=src[0]['request']['config']
    assert all(s['request']['config']==cfg for s in src)
    rr=[s['result'] for s in src]
    beams=[r['structures'][:512] for r in rr]
    for line in beams:
        assert len(line)==512 and all(b['kind']=='winding beam' for b in line)
        for i,b in enumerate(line):
            assert b['link']==beams[0][i]['link']
            assert b['height']==beams[0][i]['height']
            assert abs(b['stress_pa']/1312e6-1)<1e-10
    envelope=[max(values) for values in zip(*[[b['mass'] for b in line] for line in beams])]
    for mesh,installed in zip(LEVELS,beams):
        for load,required in zip(LEVELS,beams):
            u=[(b['mass']/a['mass'])**2 for a,b in zip(installed,required)]
            yield dict(name=name,installed_level=mesh,load_level=load,
                  overloaded_beams=sum(v>1+1e-10 for v in u),worst_bending=max(u),
                  governing_zero_based=u.index(max(u)),installed_beam_kg=math.fsum(b['mass'] for b in installed),
                  all_mesh_minimum_kg=math.fsum(envelope),
                  add_to_installed_kg=math.fsum(x-a['mass'] for x,a in zip(envelope,installed)),
                  extra_if_sized_just_for_this_load_kg=math.fsum(max(0.,b['mass']-a['mass']) for a,b in zip(installed,required)))


if __name__=='__main__':
    table(HERE/'fixed_beams.csv',(r for name in CONTROLS for r in beam_report(name)))
