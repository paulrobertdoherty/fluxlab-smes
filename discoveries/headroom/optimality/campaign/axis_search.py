"""Continuous grades and section search in the common-radius ring subfamily."""
from math import hypot
import random
import csv
import numpy as np

from common import HERE, WORK, table, save
from axis_model import case, screens


def trials():
    rnd=random.Random(404188)
    for n in range(3,9):
        for i in range(320):
            w=rnd.uniform(3.4,5.25)/n
            h=rnd.uniform(.36,1.04)
            gap=rnd.choice([.035,.1,rnd.uniform(.035,.75)])
            yield f'A{n}_{i:03}',case(n,w,h,gap,grade=rnd.uniform(.65,1.12),middle=rnd.uniform(.79,1.13))


def run():
    rows=[]
    for key,c in trials():
        r=screens(c)
        rows.append(dict(key=key,n=len(c['z']),w=c['w'],h=c['h'],
            gap=c['z'][1]-c['z'][0]-hypot(c['w'],c['h']),end=c['drives'][0],
            second=c['drives'][1],**r))
    table(HERE/'ring_screen.csv',rows)
    for n in range(3,9):
        good=sorted((r for r in rows if r['n']==n and not r['failure']),key=lambda r:r['kg'])
        print(n,len(good),good[:1],flush=True)


if __name__=='__main__': run()
