// Circular influence enclosures. All geometry inputs are integer micrometres.
// Adjacent cells in different packs may have different dimensions and pitches.
#include "circular.hpp"

struct Pack {
    int r,z,w,h;
    std::vector<I> radius;
};

int main() {
    assert(std::fegetround()==FE_TONEAREST && up(0.)>0 && down(0.)<0);
    assert(std::bit_cast<uint64_t>(1.)==UINT64_C(0x3ff0000000000000));
    int n,k;
    assert(std::scanf("%d %d",&n,&k)==2 && n>=3 && n<=6 && k>=2 && k<=128);
    std::vector<Pack> p(n);
    int wph=20000000;
    for(auto &u:p) {
        assert(std::scanf("%d %d %d %d",&u.r,&u.z,&u.w,&u.h)==4);
        assert(u.r>=u.w && u.r<=20000000 && std::abs(u.z)<20000000);
        assert(u.w>0 && u.w<=2000000 && u.h>0 && u.h<=10000000);
        wph=std::min(wph,u.w+u.h);
        for(int i=0;i<k;i++)
            u.radius.push_back((I(u.r)+I(u.w)*(2*i+1-k)/(2*k))/1000000);
    }
    const I core=I(2235)*I(wph)/(I(10000)*1000000*k);
    using Key=std::tuple<int,int,int,int,long long>;
    std::map<Key,std::vector<Row>> cache;
    auto delta=[&](const Pack &u,const Pack &v,int a,int b) {
        return (u.z-v.z)*(2LL*k)+1LL*u.h*(2*a+1-k)-1LL*v.h*(2*b+1-k);
    };
    for(int id=0;id<(n+1)/2;id++){
        auto &u=p[id];
        std::vector<Row> acc(k*k*n);
        for(int source=0;source<n;source++){
            auto &v=p[source];
            for(int a=0;a<k;a++) for(int b=0;b<k;b++){
                long long dz=delta(u,v,a,b);
                Key key={u.r,u.w,v.r,v.w,std::abs(dz)};
                auto &row=cache[key];
                if(row.empty()){
                    assert(std::abs(dz)<(1LL<<52));
                    double t=static_cast<double>(std::abs(dz));
                    I offset=I(t,t)/(2000000*k);
                    row.resize(k);
                    for(int j=0;j<k;j++) for(int i=0;i<k;i++){
                        auto x=kernel(v.radius[i],u.radius[j],offset,core);
                        auto y=kernel(v.radius[i],u.radius[j],offset,2*core,false);
                        row[j].add({x.M,x.Br,x.Bz,y.M});
                    }
                }
                for(int j=0;j<k;j++)
                    acc[(a*k+j)*n+source].add(row[j],dz<0);
            }
            if(u.h!=v.h) cache.clear();
        }
        for(auto &row:acc) row.write(k*k);
    }
    for(int i=0;i<=96;i++) {
        I a=i?sine(pi*i/384):I(0);
        I rho=70*a*(1-a.sq()).root(),vertical=35*(1-2*a.sq());
        for(auto &v:p) {
            Row sum{};
            for(int b=0;b<k;b++){
                I dz=vertical-(I(v.z)+I(v.h)*(2*b+1-k)/(2*k))/1000000;
                for(I r:v.radius) {
                    if(!i) {
                        I q=r.sq()+dz.sq()+core.sq();
                        sum.bz=sum.bz+mu*r.sq()/(2*q*q.root());
                    } else {
                        auto f=kernel(r,rho,dz,core);
                        sum.br=sum.br+f.Br;
                        sum.bz=sum.bz+f.Bz;
                    }
                }
            }
            sum.write(k*k);
        }
    }
    assert(std::fflush(stdout)==0);
}
