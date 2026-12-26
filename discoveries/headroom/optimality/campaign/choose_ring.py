"""Build a rounded, inspectable witness with a symmetric pair of independent drives."""
from scipy.optimize import minimize_scalar
from math import tau,ceil
from axis_model import screens
from common import HERE,save,table
from ring_check import make


def selected(r,w,h,dz):
    c=dict(r=r,z=[round(k*dz/2,6) for k in (-3,-1,1,3)],w=w,h=h,st=128)
    def mass(g):
        c['drives']=[g,1.,1.,g]
        out=screens(c,2,True)
        return out['kg']-out['fill']/85*7000*w*h*4*tau*r
    opt=minimize_scalar(mass,method='bounded',bounds=(.7,1.),options={'xatol':1e-11})
    mass(opt.x)
    v=screens(c,2,True)
    fill=v['fill']*.84/.85
    q=make(c,area_gain=1.0018,beam_gain=1.001,fill=ceil(1e5*(fill+.00012))/1e5,amp_gain=1.00004)
    return q,dict(r=r,w=w,h=h,dz=dz,grade=opt.x,kg_screen=opt.fun,bearing=v['bearing'],
                  fill=fill,score_screen=36674233/opt.fun,iterations=opt.nfev)


if __name__=='__main__':
    candidates=[(.96,.92,19.25,1.36),(.97,.92,19.3,1.37),(.96,.93,19.31,1.375),
                (.95,.92,19.30,1.345),(.97,.91,19.31,1.35)]
    results=[selected(r,w,h,dz) for w,h,r,dz in candidates]
    table(HERE/'ring_grades.csv',[s for _,s in results])
    q,s=min(((q,s) for q,s in results if s['bearing']<98.),key=lambda v:v[1]['kg_screen'])
    save(HERE/'four_rings.json',q)
    print(s)
