"""Replay the transition from the transverse screen to the fixed O2b input.

The score here allows mass and fill to change between meshes. In particular
a projected truss can cost less than a cut at the unprojected locations.
Use wide.py for a common hardware certificate.
"""
from math import pi, sin, hypot
import numpy as np
from scipy.optimize import minimize_scalar

from axis_model import case, network, E0
from common import HERE, read, table
from sensitivity import circular
from transverse import uniform_field


def project(c, k, g, a=.45, m=128):
    r, w, h = c['r'], c['w'], c['h']
    s = circular(c, k, payload=True, field=uniform_field)
    F = s['f'].reshape(-1, k, k, 2)
    p = s['p']
    z = (p[:k*k:k, 1] - c['z'][0]) / (2*a)
    U = np.vstack((.5-z, .5+z))
    vec = (p[:k, 0] - r) / w
    V = np.column_stack([np.interp(vec, g, q) for q in np.eye(len(g))])
    G = np.einsum('ab,ibjk,jt->iatk', U, F, V)
    X = np.array([(r+w*x, y+b*a) for y in c['z'] for b in [-1, 1] for x in g])
    b = network(X, G.reshape(-1, 2), m, min(w, h)/2, len(g))
    if b is None:
        return dict(issue='negative hoop')
    area = b['H'] / (2*m*sin(pi/m)*1312e6)
    H = np.sqrt(area/pi)
    sep = min((2*a-H[0::2]-H[1::2]).min(), (np.diff(g)*w-H[:, :-1]-H[:, 1:]).min())
    kg = b['ties'] + b['struts'] + s['minimum_beam_kg'] + s['repacked_kg']
    rod = np.sqrt(b['Cz']/(pi*m))
    diameter = 2*max(r+hypot(w, h)/2, r+w*g[-1]+rod[:, -1].max())
    return dict(estimate_wh_kg=E0/3600/kg, hoop_gap=sep, diameter=diameter,
                support_kg=b['ties']+b['struts'], unprojected_cut_kg=s['cut_kg'],
                fill=s['fill_needed'])


def comparisons():
    c = read(HERE/'transverse_choices.json')['n4_k16']
    c.update(r=19.05, drives=[.961, 1., 1., .961])
    offsets = (-.5, -.2, .15, .5)
    for g in [(-.5, .5), (-.5, -.3, .5), offsets, (-.5, -.24, 0, .24, .5)]:
        for a in [.23, .34, .44]:
            for m in [128, 256]:
                yield dict(stage='projection', radial=g, a=a, m=m, k=24, grade=.961,
                           **project(c, 24, g, a, m))
    for w, h in [(1.35, .435), (1.5, .405), (1.55, .36), (1.6, .355), (1.65, .345),
                 (1.65, .37), (1.75, .33), (1.85, .315), (1.95, .32), (2., .335)]:
        c = case(4, w, h, .01, r=19.89-w/2)

        def evaluate(grade, k):
            c.update(drives=[grade, 1., 1., grade])
            return project(c, k, offsets, .34, 128)

        opt = minimize_scalar(lambda x: -evaluate(x, 24)['estimate_wh_kg'],
                              method='bounded', bounds=(.9, 1.06), options={'xatol': 1e-4})
        for k in [24, 48]:
            yield dict(stage='section', radial=offsets, a=.34, m=128, w=w, h=h, k=k,
                       grade=opt.x, trials=opt.nfev, **evaluate(opt.x, k))
    c = case(4, 1.75, .34, .01, r=19.015)
    for g in [.969, .98, .99, .995]:
        c.update(drives=[g, 1., 1., g])
        for k in [32, 64, 88]:
            s = circular(c, k, payload=True, field=uniform_field)
            yield dict(stage='grade', w=1.75, h=.34, grade=g, k=k, need_end=s['required'][0],
                       need_inner=s['required'][1], inner_at=s['amps'][1],
                       unprojected_estimate=s['optimistic_wh_kg'])


if __name__ == '__main__':
    table(HERE/'wide_design.csv', comparisons())
