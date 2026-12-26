"""Small outward-rounded fixed point intervals. Endpoints are integer multiples of 10^-32.
Only basic operations needed by the axisymmetric certificate are implemented.
"""
from fractions import Fraction
from math import isqrt, factorial

S=10**32


def as_i(x):
    if isinstance(x,I):return x
    if isinstance(x,int):return I(x*S,x*S)
    if isinstance(x,(str,Fraction)):
        q=Fraction(x)
        return I(q.numerator*S//q.denominator,-((-q.numerator*S)//q.denominator))
    raise TypeError('Input must be exact')


class I:
    __slots__=('lo','hi')
    def __init__(self,lo,hi):
        if type(lo)!=int or type(hi)!=int or lo>hi:raise ValueError((lo,hi))
        self.lo,self.hi=lo,hi

    def __add__(self,b):
        b=as_i(b)
        return I(self.lo+b.lo,self.hi+b.hi)

    __radd__=__add__

    def __neg__(self):
        return I(-self.hi,-self.lo)

    def __sub__(self,b):
        b=as_i(b)
        return I(self.lo-b.hi,self.hi-b.lo)

    def __rsub__(self,b):
        return as_i(b)-self

    def __mul__(self,b):
        if isinstance(b,int):
            if b>=0:return I(self.lo*b,self.hi*b)
            return I(self.hi*b,self.lo*b)
        b=as_i(b)
        x=(self.lo*b.lo,self.hi*b.hi,self.lo*b.hi,self.hi*b.lo)
        return I(min(x)//S,-((-max(x))//S))

    __rmul__=__mul__

    def __truediv__(self,b):
        if isinstance(b,int) and b>0:return I(self.lo//b,-((-self.hi)//b))
        b=as_i(b)
        if b.lo<=0<=b.hi:raise ZeroDivisionError
        return self*I(S*S//b.hi,-((-S*S)//b.lo))

    def __rtruediv__(self,b):
        return as_i(b)/self

    def sq(self):
        low=0 if self.lo<=0<=self.hi else min(self.lo**2,self.hi**2)
        return I(low//S,-((-max(self.lo**2,self.hi**2))//S))

    def sqrt(self):
        if self.lo<0:raise ValueError('negative radicand')
        return I(isqrt(self.lo*S),isqrt(self.hi*S)+1)

    def __abs__(self):
        return I(0 if self.lo<=0<=self.hi else min(abs(self.lo),abs(self.hi)),max(-self.lo,self.hi))

    def __str__(self):
        return str(self.display())

    def display(self,places=9):
        def decimal(t):
            q=10**places
            a,b=divmod(abs(t),q)
            return ('-' if t<0 else '')+str(a)+('.'+str(b).zfill(places) if places else '')
        return [decimal(self.lo*10**places//S),decimal(-((-self.hi*10**places)//S))]

    def lower(self):return I(self.lo,self.lo)
    def upper(self):return I(self.hi,self.hi)


def hull(a,b):return I(as_i(a).lo,as_i(b).hi)


def imax(*items):
    v=[as_i(x) for x in items]
    return I(max(x.lo for x in v),max(x.hi for x in v))


def imin(*items):
    return -imax(*[-as_i(x) for x in items])


def atan_inv(n):
    # Alternating series for atan(1/n), truncated after a negative term.
    a=sum(Fraction((-1)**k,(2*k+1)*n**(2*k+1)) for k in range(26))
    return hull(a,a+Fraction(1,53*n**53))


PI=16*atan_inv(5)-4*atan_inv(239)
TAU=2*PI
MU=PI/2500000


def sin_small(x):
    x=as_i(x)
    assert 0<=x.lo and x.hi<=S
    term=x
    total=x
    for k in range(1,12):
        term=(-term*x.sq())/((2*k)*(2*k+1))
        total+=term
    return total+hull(0,Fraction(1,factorial(25)))


def elliptic(m):
    """AGM evaluation with rigorous infinite-sum tail, parameter m = k²."""
    assert 0<=m.lo and m.hi<S
    a=as_i(1)
    g=(1-m).sqrt()
    corr=m/2
    for k in range(10):
        d=(a-g)/2
        corr+=2**k*d.sq()
        a,g=(a+g)/2,(a*g).sqrt()
    # Each subsequent half-difference is at most half its predecessor,
    # so the doubled-weight square terms decrease by a factor at least 2.
    corr+=hull(0,2**11*((a-g)/2).sq())
    K=PI/(2*I(g.lo,a.hi))
    return K,K*(1-corr)


def kernel(a,r,z,core):
    s=z.sq()+core.sq()
    q=(a+r).sq()+s
    d=(a-r).sq()+s
    m=4*a*r/q
    K,E=elliptic(m)
    M=MU*(a*r/m).sqrt()*((2-m)*K-2*E)
    t=MU/(TAU*q.sqrt())
    br=t*z/r*(-K+(a.sq()+r.sq()+s)*E/d)
    bz=t*(K+(a.sq()-r.sq()-s)*E/d)
    return M,br,bz
