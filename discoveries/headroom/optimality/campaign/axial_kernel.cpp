// Equal-pitch coaxial packs, including the face samples used by FluxLab.
#include "circular.hpp"

int main() {
    assert(std::fegetround()==FE_TONEAREST && up(0.)>0 && down(0.)<0);
    assert(std::bit_cast<uint64_t>(1.)==UINT64_C(0x3ff0000000000000));
    int n, level, r0, width, height, step, nr, nz;
    assert(std::scanf("%d%d%d%d%d%d%d%d",&n,&level,&r0,&width,&height,&step,&nr,&nz)==8);
    assert(n>=2 && n<=16 && level>=1 && level<=10);
    assert(nr>=1 && nr<=200 && nz>=1 && nz<=240);
    assert(r0>=10000000 && r0<=20000000 && width>=1000 && width<=2000000);
    assert(height>=1000 && height<=10000000 && step>height && step<=20000000);
    const I R=I(r0)/1000000, w=I(width)/1000000;
    const I h=I(height)/1000000, pitch=I(step)/1000000;
    const I dr=w/nr, dz=h/nz, core=I(2235)/10000*(dr+dz);
    std::vector<I> radius(nr), z(nz);
    for (int j=0;j<nr;j++) radius[j]=R+dr*(2*j+1)/2;
    for (int b=0;b<nz;b++) z[b]=h*(2*b+1-nz)/(2*nz);

    // Each source pack has the same unit-current distribution. Only the
    // signed pack separation, target radius and relative axial offset matter.
    auto emit=[&](int i,I r,I y,bool center,bool probe=false,bool axis=false) {
        for (int j=0;j<n;j++) {
            I base=probe ? y-pitch*(2*j+1-n)/2 : y+pitch*(i-j);
            Row sum{};
            for (I s:z) {
                I d=base-s;
                for (I a:radius) {
                    if (axis) {
                        I t=a.sq()+d.sq()+core.sq();
                        sum.bz=sum.bz+mu*a.sq()/(2*t*t.root());
                        continue;
                    }
                    auto f=kernel(a,r,d,core);
                    sum.br=sum.br+f.Br;
                    sum.bz=sum.bz+f.Bz;
                    if (center) {
                        I m=4*a*r/((a+r).sq()+d.sq()+core.sq());
                        assert(m.l>0.015 && m.h<1.-1.e-15);
                        sum.m=sum.m+f.M;
                        sum.smooth=sum.smooth+kernel(a,r,d,2*core,false).M;
                    }
                }
            }
            sum.write(nr*nz);
        }
    };
    for (int i=0;i<(n+1)/2;i++) {
        for (I y:z) for (I r:radius) emit(i,r,y,true);
        for (int j=0;j<=2*level;j++) {
            I t=I(j)/(2*level);
            I y=h*(t-I(1)/2);
            emit(i,R,y,false);
            emit(i,R+w,y,false);
            emit(i,R+w*t,-h/2,false);
            emit(i,R+w*t,h/2,false);
        }
    }
    for (int j=0;j<=32;j++) {
        I a=j ? sine(pi*j/128) : I(0);
        I r=70*a*(1-a.sq()).root();
        emit(0,r,35*(1-2*a.sq()),false,true,j==0);
    }
    assert(std::fflush(stdout)==0);
}
