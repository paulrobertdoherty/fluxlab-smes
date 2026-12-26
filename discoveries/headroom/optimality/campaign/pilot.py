"""First full tests of the new study runner and two independently seeded families."""
import copy
import math
from common import HERE, WORK, TARGET, LEVELS, Runner, read, save, spatial, replay, show


def tune_current(run, c, level, factor=1):
    e=run(dict(mode='energy',level=level,config=c,factor=factor))
    ratio=math.sqrt(TARGET/e['kwh'])
    d=copy.deepcopy(c)
    d['current']*=ratio
    for p in d['poses']:
        if p.get('current') is not None:
            p['current']*=ratio
    return d


def pilot(run):
    c = read(WORK/'axial_screen.json')['graded0786']['config']
    # Widen wall allowances modestly at the first graded test.
    for p in c['poses']:
        for k in ['band','former']:
            p[k]=min(1.,1.12*p[k])
    c = tune_current(run,c,10)
    for level in [5,*LEVELS]:
        q=dict(config=c,mode='full',level=level,integrate=True)
        show('gradePilot',q,replay(run,'gradePilot',q))
    for name,wave in [('wavePilot',1.2),('circlePilot',0.)]:
        c=spatial(5,19.,.97,.82,2.5,wave)
        factor=6
        rows = [run(dict(config=c,mode='screen',level=l,counts=[102],factor=factor)) for l in LEVELS]
        print(rows,flush=True)
        c['fill']=math.ceil(1000*max(row['cases'][0]['fill']+.001 for row in rows))/1000
        c=tune_current(run,c,10,factor)
        q=dict(config=c,mode='full',level=10,integrate=True,stations=102,factor=factor)
        show(name,q,replay(run,name,q))


if __name__=='__main__':
    with Runner() as run:
        pilot(run)
