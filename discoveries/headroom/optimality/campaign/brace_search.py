"""Numerical search for virtual motions. See brace_bound.py for the independent check."""
from math import pi,tau,sin,cos,sqrt
import numpy as np
from scipy.optimize import linprog
from modes import case,braces,matrix
from common import HERE,save,table


class Search:
    def __init__(self,c):
        self.c=c
        self.m=m=c['m']
        self.p=p=np.array([(r,0.,z) for z in c['z'] for r in c['r']])
        self.d=d=p.size
        self.s=stations=len(p)
        self.base=matrix(c,True)[1]
        a,b,cidx=np.indices((m//2+1,stations,stations)).reshape(3,-1)
        keep=(a>0)|(b<cidx)
        self.turn,self.i,self.j=a[keep],b[keep],cidx[keep]
        phi=tau*self.turn/m
        self.cs,self.sn=np.cos(phi),np.sin(phi)
        ri,rj=p[self.i,0],p[self.j,0]
        dz=p[self.j,2]-p[self.i,2]
        self.l2=(ri-rj)**2+2*ri*rj*(1-self.cs)+dz*dz
        # Local axis components of the relative strain dual, x_i - R x_j.
        self.a=np.column_stack([ri-rj*self.cs,-rj*self.sn,-dz])/self.l2[:,None]
        self.b=np.column_stack([rj-ri*self.cs,ri*self.sn,dz])/self.l2[:,None]
        self.moves=[]
        self.price=[]
        self.pairs={}
        self.categories=[]

    def add(self,k,u):
        # Normalize the displacement so that the work loss over the full
        # frame is one unit. The unknowns below are measured in 100,000 kg.
        m=self.m
        w=-np.real(u.conj()@self.base[k][0]@u)*1e6*m
        if w<=0:return
        u=u/sqrt(w)
        if k in (0,1):u=np.insert(u,2 if not k else 0,0.)
        u=u.reshape(-1,3)
        self.moves.append((k,u))
        phase=np.exp(1j*tau*k/self.m*np.arange(m//2+1))[self.turn]
        strain=np.sum(self.a*u[self.i],axis=1)+phase*np.sum(self.b*u[self.j],axis=1)
        price=abs(strain)**2*(107e9/4420)*1e5
        self.price.append(price)
        self.categories.append(k)

    def start(self):
        for k in [0,1,2,3,4,5,6,7,8,9,10,12,16,24,32,self.m//2]:
            B=self.base[k]
            Z=B[1:].sum(0)
            L=np.linalg.cholesky(Z+np.eye(len(Z))*1.e-9)
            M=np.linalg.inv(L)
            eig,v=np.linalg.eigh(M@B[0]@M.T.conj())
            if eig[0]<0:self.add(k,M.T.conj()@v[:,0])

    def lp(self):
        A=np.asarray(self.price)
        ids=set(A.argmax(1))
        for _ in range(100):
            mask=sorted(ids)
            sol=linprog(-np.ones(len(A)),A_ub=A[:,mask].T,b_ub=np.ones(len(mask)),method='highs-ds',
                        options={'threads':1,'primal_feasibility_tolerance':1e-9,
                                 'dual_feasibility_tolerance':1e-9})
            if not sol.success:
                sol=linprog(-np.ones(len(A)),A_ub=A[:,mask].T,b_ub=np.ones(len(mask)),method='highs-ipm',
                            options={'threads':1,'primal_feasibility_tolerance':1e-8,
                                     'dual_feasibility_tolerance':1e-8})
            assert sol.success,sol.message
            ratios=sol.x@A
            if ratios.max()<=1+1e-7:
                self.edges=[(e,-value*1e5) for e,value in zip(mask,sol.ineqlin.marginals) if value<-1.e-9]
                self.weights=sol.x
                return -sol.fun*1e5
            ids.update(np.argpartition(ratios,-32)[-32:])
        raise ValueError('LP constraint separation stalled')

    def recover(self):
        # sqrt(weight) times each test motion. The rational replay is invariant
        # under a common rescaling of all motions.
        moves=[(k,u*sqrt(w)) for w,(k,u) in zip(self.weights,self.moves) if w>1e-10]
        scale=10**9/max(abs(u).max() for k,u in moves)
        return [dict(harmonic=k,pattern=np.rint(scale*np.stack([u.real,u.imag],axis=-1)).astype(np.int64).tolist())
                for k,u in moves]

    def improve(self,candidates,regularizer):
        # Move along the most negative eigenmodes after bracing at the
        # previous LP prices. A small full-rank term reduces oscillation.
        m=self.m
        results=[]
        for k in candidates:
            B=self.base[k]
            J=np.zeros((self.d,self.d),dtype=complex)
            for edge,mass in self.edges:
                i,j,a=self.i[edge],self.j[edge],self.turn[edge]
                v=np.zeros(self.d,dtype=complex)
                v[3*i:3*i+3]+=self.a[edge]
                v[3*j:3*j+3]+=self.b[edge]*np.exp(1j*tau*k*a/m)
                J+=mass*107000/(4420*m)*np.outer(v.conj(),v)
            if k in (0,1):
                id_=2 if not k else 0
                J=np.delete(np.delete(J,id_,axis=1),id_,axis=0)
            # Compare uniform local stiffness and the adversarial brace set.
            R=J+regularizer*B[1:].sum(0)+np.eye(len(J))*1.e-7
            L=np.linalg.cholesky(R)
            M=np.linalg.inv(L)
            val,V=np.linalg.eigh(M@B[0]@M.T.conj())
            if val[0]<0.:results.append((-val[0],k,M.T.conj()@V[:,0]))
        for _,k,v in results:
            self.add(k,v)


def discover(name,steps):
    problem=Search(case(name))
    problem.start()
    history=[]
    for i in range(steps+1):
        score=problem.lp()
        print(name,i,len(problem.price),round(score,2),len(problem.edges),flush=True)
        history.append(dict(name=name,iteration=i,duals=len(problem.price),value_kg=score,
                            motions=int(np.count_nonzero(problem.weights>1e-10))))
        save(HERE/('motions_'+name+'.json'),problem.recover())
        if i==steps:break
        problem.improve([1,2,3,4,5,6,8,10],(100,500,10,2500,40)[i%5])
    return history


if __name__=='__main__':
    rows=discover('round',12)+discover('32',18)
    table(HERE/'motion_search.csv',rows)
