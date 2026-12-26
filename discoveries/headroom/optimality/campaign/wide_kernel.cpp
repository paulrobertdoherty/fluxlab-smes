// Interval kernel for equal-pitch, equal-section circular stacks of four packs.
#include "circular.hpp"

int main() {
    assert(std::fegetround()==FE_TONEAREST && up(0.)>0 && down(0.)<0);
    assert(std::bit_cast<uint64_t>(1.)==UINT64_C(0x3ff0000000000000));
    int k,r0,width,height,step;
    assert(std::scanf("%d %d %d %d %d",&k,&r0,&width,&height,&step)==5);
    assert(k>=2 && k<=256 && r0>width && step>height && width>0 && height>0);
    I R=I(r0)/1000000,w=I(width)/1000000,h=I(height)/1000000,pitch=I(step)/1000000;
    I core=I(2235)/10000*(w+h)/k;
    std::vector<I> r(k),z(k);
    for (int i=0;i<k;i++) {
        r[i]=R+w*(2*i+1-k)/(2*k);
        z[i]=h*(2*i+1-k)/(2*k);
    }
    // First sum over source radii. Only 7k-3 distinct absolute displacements
    // for each radial pair. A reversed displacement changes only Br's sign.
    std::vector<std::vector<Row>> rows(4*(2*k-1),std::vector<Row>(k));
    auto index=[&](int p,int d){return p*(2*k-1)+d+k-1;};
    for (int p=0;p<4;p++) {
        for (int d=(p==0?0:1-k);d<k;d++) {
            I dz=pitch*p+h*d/k;
            auto &row=rows[index(p,d)];
            for (int i=0;i<k;i++) for (int j=0;j<k;j++) {
                auto f=kernel(r[j],r[i],dz,core);
                auto smooth=kernel(r[j],r[i],dz,2*core,false);
                row[i].add({f.M,f.Br,f.Bz,smooth.M});
            }
        }
    }
    // In each half-stack cell emit the four ungrouped per-At coefficients
    // (M, Br, Bz, M at 2*core), one set for each source pack.
    for (int i=0;i<2;i++) for (int a=0;a<k;a++) for (int j=0;j<k;j++) {
        for (int source=0;source<4;source++) {
            Row sum{};
            for (int b=0;b<k;b++) {
                int p=i-source,d=a-b;
                bool reverse=(p<0 || (p==0 && d<0));
                if (reverse) { p=-p; d=-d; }
                sum.add(rows[index(p,d)][j],reverse);
            }
            sum.write(k*k);
        }
    }
    // Axisymmetric 35 m probe on the northern 97 latitudes. Reflection
    // supplies all southern magnitudes. The on-axis limit is evaluated directly.
    for (int i=0;i<=96;i++) {
        I a=i ? sine(pi*i/384) : I(0);
        I rho=70*a*(1-a.sq()).root(),vertical=35*(1-2*a.sq());
        for (int source=0;source<4;source++) {
            Row sum{};
            I center=pitch*(2*source-3)/2;
            for (int b=0;b<k;b++) for (int j=0;j<k;j++) {
                I dz=vertical-center-z[b];
                if (!i) {
                    I s=r[j].sq()+dz.sq()+core.sq();
                    sum.bz=sum.bz+mu*r[j].sq()/(2*s*s.root());
                } else {
                    auto f=kernel(r[j],rho,dz,core);
                    sum.br=sum.br+f.Br;
                    sum.bz=sum.bz+f.Bz;
                }
            }
            sum.write(k*k);
        }
    }
    assert(std::fflush(stdout)==0);
}
