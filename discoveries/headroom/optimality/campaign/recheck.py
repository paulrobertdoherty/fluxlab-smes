"""Controlled one-factor replays. Original failed LP statuses remain in the ledger."""
import argparse
from common import Runner,HERE,WORK,read,save,replay,show


def cases(group):
    if group=='stock':
        q=read(HERE/'four_rings.json')
        q.pop('ring')
        q['stations']=12
        # At 12 stations a curve has the unmodified support count.
        yield 'sameField12',dict(q)
        q.pop('segments')
        q['factor']=1
        yield 'stock12',dict(q,stations=0)
        yield 'stock12sparse',dict(q)
        yield 'stock128',dict(q,stations=128)
    elif group=='pilot':
        q=read(WORK/'raw/wavePilot_10.json')['request']
        for level in (7,8,9):
            yield 'wavePilot',dict(q,level=level)
    elif group=='wave_retry':
        q=read(WORK/'raw/wavePilot_9.json')['request']
        yield 'wavePilot_extended',dict(q,lp_steps=150000)
    elif group=='retry':
        for key in ('four_ringsO1_512','circlePilot','roundA4_010_256','roundA4_010_512',
                    'rebuilt','arrays0138n128','arrays0139n100'):
            file=WORK/'raw'/f'{key}_10.json'
            if not file.exists():continue
            raw=read(file)
            if any('CLP could not' in msg for msg in raw['result'].get('violations',[])):
                yield key+'_extended',dict(raw['request'],lp_steps=150000)
    elif group=='angle':
        q=read(HERE/'four_rings.json')
        q.pop('ring')
        for n in (128,384,1024):
            yield f'four_ringsO1_{n}',dict(q,segments=n,lp_steps=150000)
    else:raise ValueError(group)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('groups',nargs='+')
    opt=parser.parse_args()
    with Runner() as run:
        for group in opt.groups:
            for name,q in cases(group):
                show(name,q,replay(run,name,q))
