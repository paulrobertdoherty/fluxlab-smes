#pragma once
// Build without fast-math or contraction. Only IEC 60559 +,-,*,/,sqrt are used.
// The slot order and reflection identities are documented in WIDE.md.
#include <algorithm>
#include <array>
#include <bit>
#include <cassert>
#include <cfenv>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <limits>
#include <map>
#include <tuple>
#include <vector>

#if defined(__FAST_MATH__) || defined(NDEBUG)
#error "The certificate requires strict arithmetic and enabled assertions"
#endif
static_assert(std::numeric_limits<double>::is_iec559);
static_assert(sizeof(double)==sizeof(uint64_t));
static_assert(std::numeric_limits<double>::digits==53);
static_assert(std::endian::native==std::endian::little);

// Adjacent representable endpoints, including the two signed zeros.
inline double up(double a) {
    assert(std::isfinite(a));
    if (a==0) return std::numeric_limits<double>::denorm_min();
    auto bits=std::bit_cast<uint64_t>(a);
    return std::bit_cast<double>(a>0 ? bits+1 : bits-1);
}
inline double down(double a) { return -up(-a); }

struct I {
    double l,h;
    I():l(0),h(0) {}
    I(int a):l(a),h(a) {}
    I(double a,double b):l(a),h(b) { assert(l<=h); }
    I operator-() const { return {-h,-l}; }
    I sq() const {
        double u=l*l,v=h*h;
        return {l<=0 && h>=0 ? 0. : down(std::min(u,v)), up(std::max(u,v))};
    }
    I root() const {
        assert(l>=0);
        return {std::max(0.,down(std::sqrt(l))),up(std::sqrt(h))};
    }
};
I operator+(I a,I b) { return {down(a.l+b.l),up(a.h+b.h)}; }
I operator-(I a,I b) { return a+(-b); }
I operator*(I x,I y) {
    if (x.l>=0 && y.l>=0) return {down(x.l*y.l),up(x.h*y.h)};
    double a=x.l*y.l,b=x.l*y.h,c=x.h*y.l,d=x.h*y.h;
    return {down(std::min({a,b,c,d})),up(std::max({a,b,c,d}))};
}
I operator/(I x,I y) {
    assert(y.l>0);
    if (x.l>=0) return {down(x.l/y.h),up(x.h/y.l)};
    return x*I(down(1./y.h),up(1./y.l));
}
const I pi(0x1.921fb54442d18p+1,0x1.921fb54442d19p+1);
const I mu=pi/2500000;

I sine(I x) {
    assert(x.l>=0 && x.h<1);
    I term=x,sum=x;
    for (int i=1;i<12;i++) {
        term=-term*x.sq()/((2*i)*(2*i+1));
        sum=sum+term;
    }
    return sum+I(0,1e-24);  // 1/25! < 10^-24
}

struct Field { I M,Br,Bz; };
Field kernel(I a,I r,I z,I core,bool need_field=true) {
    I s=z.sq()+core.sq();
    I q=(r+a).sq()+s;
    I d=(a-r).sq()+s;
    I m=4*a*r/q;
    I ag=1,gm=(d/q).root(),corr=m/2;
    assert(m.l>0 && m.h<1);
    for (int i=0;i<10;i++) {
        I half=(ag-gm)/2;
        corr=corr+(1<<i)*half.sq();
        I tmp=(ag+gm)/2;
        gm=(ag*gm).root();
        ag=tmp;
    }
    corr=corr+I(0,((1<<11)*((ag-gm)/2).sq()).h);
    I K=pi/(2*I(gm.l,ag.h));
    I E=K*(1-corr);
    I M=mu*(a*r/m).root()*((2-m)*K-2*E);
    if (!need_field) return {M,0,0};
    I g=mu/(2*pi*q.root());
    return {M,g*z/r*(-K+(a.sq()+r.sq()+s)*E/d),g*(K+(a.sq()-r.sq()-s)*E/d)};
}
struct Row {
    I m,br,bz,smooth;
    void add(const Row &r,bool reverse=false) {
        m=m+r.m;
        br=br+(reverse ? -r.br : r.br);
        bz=bz+r.bz;
        smooth=smooth+r.smooth;
    }
    void write(int n) const {
        for (I x:{m/n,br/n,bz/n,smooth/n}) {
            assert(std::isfinite(x.l) && std::isfinite(x.h));
            assert(std::fwrite(&x.l,sizeof(double),1,stdout)==1);
            assert(std::fwrite(&x.h,sizeof(double),1,stdout)==1);
        }
    }
};
