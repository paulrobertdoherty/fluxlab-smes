"""Experiments to separate spacing, alignment, solver cap and load transfer."""
import argparse
from common import HERE,WORK,Runner,read,replay,show,TARGET,save


def request(key):
    q=read(HERE/'four_rings.json')
    q.pop('ring')
    q.update(lp_steps=150000)
    if key=='wide':
        q['config']=read(HERE/'wide.json')['config']
        return q
    if key=='rebuilt':
        return dict(read(HERE/'rebuilt.json'),lp_steps=150000,segments=512)
    if key=='spatial':
        # Identity test on the independently seeded spatial array.
        return dict(read(WORK/'raw/arrays0139n100_10.json')['request'],level=7,lp_steps=150000)
    if key=='phase':
        return dict(q,segments=448)
    if key=='scaled':
        return dict(q,stations=112,factor=7,segments=448)
    if key=='half':
        return dict(q,stations=112,factor=7,segments=224)
    if key=='dense':
        return dict(q,segments=1024)
    raise ValueError(key)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('keys',nargs='+')
    opt=parser.parse_args()
    with Runner() as run:
        for key in opt.keys:
            q=request(key)
            name='matched_'+key
            show(name,q,replay(run,name,q))
            if key=='wide':
                # Explicitly change drive, no credit as a same-current comparison.
                r=replay(run,name,q)
                factor=(TARGET/r['energy_kwh'])**.5
                c=q['config']
                c['current']*=factor
                for p in c['poses']:p['current']*=factor
                save(HERE/'wide_O1_matched.json',q)
                show(name+'_retuned',q,replay(run,name+'_retuned',q))
