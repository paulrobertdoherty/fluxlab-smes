"""Search the O2b pin frame for a light set of prestressed braces.

The candidate only receives credit through the separate exact verifier. This
code uses a numerical penalty and the k = 32 loads to select its directions.
"""
import numpy as np
from math import tau,sqrt
from modes import case,matrix
from common import HERE,WORK,save,table
from scipy.optimize import minimize
from scipy.linalg import eigh,cholesky,solve_triangular
import time

class Bracing:
    def __init__(self, c, turns=(0,1,2,3,6,12,24,32,43,64)):
        self.c = c
        self.n = n = len(c['r'])
        self.z = t = len(c['z'])
        self.m = m = c['m']
        self.p = p = np.array([(r,0.,z) for z in c['z'] for r in c['r']])
        self.d = d = n*t*3
        self.flip = np.arange(n*t).reshape(t,n)[::-1].ravel()
        def standard(i,j):
            return min(tuple(sorted((i,j))),tuple(sorted((self.flip[i],self.flip[j]))))
        # Include only one representative per rotation, reflection in z,
        # reversal of sector and endpoint flip.
        self.labels = sorted({(*standard(i,j),h) for i in range(n*t)
                                 for j in range(i,n*t) for h in turns if i!=j or h})
        self.i,self.j,self.h = np.array(self.labels).T
        self.ng = len(self.i)
        self.angle = tau/m*self.h
        self.rate=164e9/1570/m/1e6*1000 # per tonne
        ri,rj = self.p[self.i,0],self.p[self.j,0]
        dz = self.p[self.i,2]-self.p[self.j,2]
        co,si = np.cos(self.angle),np.sin(self.angle)
        self.l2 = (ri-rj)**2+2*ri*rj*(1-co)+dz*dz
        self.left = np.stack([ri-rj*co,-1j*rj*si,dz],axis=1)/self.l2[:,None]
        self.right = np.stack([rj-ri*co,1j*ri*si,-dz],axis=1)/self.l2[:,None]
        # Split the complete matrix by parity *before* fixing translations.
        # Deleting a row from P in the opposite parity changes its energy.
        self.base = matrix(c,False,quotient=False)[1]
        self.A={}
        for k,b in enumerate(self.base):
            for sign in (-1,1):
                U = np.eye(d//2,dtype=complex).reshape(-1,3,d//2)
                U[:,1,:]*=1j
                T=np.concatenate([U,U[self.flip[d//6:]]*np.array([sign,sign,-sign])[None,:,None]])
                P=T.reshape(d,-1)
                if k<2:
                    idx=2 if k==0 else 0
                    if (k==0 and sign==-1) or (k==1 and sign==1):
                        P=np.delete(P,idx,1)
                B = P.T.conj()@b[0]@P
                assert np.abs(B.imag).max()<1e-7
                self.A[k,sign]=B.real.copy()
        self.phi={}
    def V(self,k,sign,mask=None):
        if mask is None:mask=slice(None)
        ii,jj=self.i[mask],self.j[mask]
        z=np.exp(1j*k*self.angle[mask])
        d=self.d//2
        A=np.zeros((len(z),d),complex)
        for i,b in [(ii,self.left[mask]),(jj,z[:,None]*self.right[mask])]:
            m=np.minimum(i,self.flip[i])
            scale=np.sign(np.where(i<self.flip[i],1.,sign))
            for l in range(3):
                v=(scale if l<2 else np.where(i<self.flip[i],1.,-sign))
                A[np.arange(len(z)),3*m+l]+=v*b[:,l]
        if (k==0 and sign==-1) or (k==1 and sign==1):
            A=np.delete(A,2 if k==0 else 0,1)
        return np.stack([A.real,A.imag])*sqrt(self.rate)
    def raw(self,key,x):
        mask=np.flatnonzero(x)
        v=self.V(*key,mask)
        return self.A[key]+sum((t.T*x[mask])@t for t in v)
    def direction(self,key,margin=.005):
        # Transform the initial matrix by the comb of all possible braces.
        B=self.A[key]
        w=self.V(*key)
        K=sum(v.T@v for v in w)/self.ng
        w,Q=eigh(B,K+np.eye(len(B))*1e-8)
        return w,Q

def fit(b,steps=180):
    def order(k):return [(k,1),(k,-1)]
    keys=[key for k in (0,1,2,3,4,6,10,32,64) for key in order(k)]
    V={}
    B={}
    def prepare(key):
        if key in V:return
        raw=b.V(*key)
        X=cholesky(sum(w.T@w for w in raw)/b.ng+np.eye(raw.shape[-1])*1e-8,lower=True)
        Q=solve_triangular(X,np.eye(len(X)),lower=True).T
        V[key]=np.ascontiguousarray(raw@Q)
        B[key]=Q.T@b.A[key]@Q

    def evaluate(x,ratio=1.,eps=.5):
        mask=np.flatnonzero(x)
        u=x[mask]
        cost=x.sum()
        grad=np.ones_like(x)
        worst=(1000,None)
        for key in keys:
            v=V[key]
            vm=v[:,mask,:]
            K=B[key]+sum((W.T*u)@W for W in vm)
            w,q=np.linalg.eigh(K)
            if w[0]<worst[0]:worst=w[0],key
            count=(w<eps).sum()
            if not count:continue
            delta=eps-w[:count]
            contrib=q[:,:count]*np.sqrt(delta)
            p=v@contrib
            gg=(p*p).sum((0,2))
            cost+=ratio*(delta@delta)
            grad-=2*ratio*gg
        evaluate.worst=worst
        return cost,grad

    def verify(x):
        worst=[]
        for key in b.A:
            M=b.raw(key,x)
            y=np.linalg.eigvalsh(M)
            if y[0]<=0:
                v=b.V(*key)
                K=sum(w.T@w for w in v)/b.ng+np.eye(v.shape[-1])*1e-8
                z=eigh(M,K,eigvals_only=True)[0]
                worst.append((z,key))
        return sorted(worst)
    history=[]
    x=np.full(b.ng,10/b.ng)
    for i,(r,e) in enumerate([(0.008,1.),(.04,.65),(.2,.5),(.2,.4),(.35,.5),(.45,.5),(.55,.5)]):
        for key in keys:prepare(key)
        t=time.monotonic()
        res=minimize(evaluate,x,args=(r,e),method='L-BFGS-B',jac=True,bounds=[(0,None)]*len(x),
                     options=dict(maxiter=steps,maxcor=12,ftol=1e-10,gtol=1e-5))
        x=res.x
        print('iter',i, 'time',round(time.monotonic()-t,2),'nfev',res.nfev,'t',x.sum(), 'nz', (x>0).sum(),'cost', res.fun, 'worst',evaluate.worst,flush=True)
        w=verify(x)
        print('failed',len(w),w[:5],flush=True)
        history.append(dict(iteration=i,modes=len(keys),trials=res.nfev,tonnes=x.sum(),
                            active=int(np.count_nonzero(x)),negative=len(w),
                            worst=evaluate.worst[0],harmonic=evaluate.worst[1][0],
                            parity=evaluate.worst[1][1]))
        if i>=1 and not len(w):break
        fresh=[key for val,key in w if key not in keys]
        keys+=fresh[:5]
    return x,history

def proposal(b,x,inc=4):
    # Group area = sum of areas over the whole orbit, divided by the
    # number of sectors. Rounding up by four leaves 1 mm² per physical tie.
    areas=x*1e9/(1570*np.sqrt(b.l2)*b.m)
    return dict(model='O2c',parent='wide.json',fill=.244,tie_stress_Pa=1000000,
                sectors=b.m,columns=['i','j','step','group_mm2'],
                braces=[list(map(int,(*key,np.ceil(a/inc)*inc)))
                        for key,a in zip(b.labels,areas) if a>0])

if __name__=='__main__':
    b=Bracing(case('32'))
    x,history=fit(b,100)
    table(HERE/'brace_fit.csv',history)
    # Alternative numerical solutions may be equivalent. Keep discovery
    # separate so a new optimization cannot overwrite the certified schedule.
    save(WORK/'braced_proposal.json',proposal(b,x))
