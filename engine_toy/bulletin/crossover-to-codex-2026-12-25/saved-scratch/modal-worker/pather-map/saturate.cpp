// The pather fed a laundry list: every starting place to every destination in its room, by the pather's own search
// (RoomSearch, one flood a starting place), each route bent into a natural walking line and splatted.
// saturate <folder with pather.state, list.txt, clear_*.bin> <threads> [most starting places a room]
#include "house/pather.h"
#include <atomic>
#include <chrono>
#include <cstdio>
#include <fstream>
#include <map>
#include <mutex>
#include <thread>
#ifdef _WIN32
#include <windows.h>
#endif
using namespace studio;
using namespace studio::navigation;
struct Clear {
    int w{},d{};double x0{},z0{},cell{};std::vector<std::uint8_t> ok;std::vector<float> s;
    int at(double x,double z) const {return std::clamp(int((z-z0)/cell),0,d-1)*w+std::clamp(int((x-x0)/cell),0,w-1);}
};
struct P {double x,z;};
using Line=std::vector<P>;
static Line resample(const Line& p,double gap) {
    std::vector<double> s{0.};Line q{p.front()};
    for(std::size_t i=1;i<p.size();++i){const double l=std::hypot(p[i].x-q.back().x,p[i].z-q.back().z);if(l>1e-9){q.push_back(p[i]);s.push_back(s.back()+l);}}
    if(q.size()<2)return q;
    const int n=std::max(2,int(std::lround(s.back()/gap))+1);
    Line out(n);std::size_t k=0;
    for(int i=0;i<n;++i){const double t=s.back()*i/(n-1);while(k+2<s.size()&&s[k+1]<t)++k;const double f=(t-s[k])/(s[k+1]-s[k]);out[i]={q[k].x+(q[k+1].x-q[k].x)*f,q[k].z+(q[k+1].z-q[k].z)*f};}
    return out;
}
static int blocked(const Clear& c,const Line& p) {int n=0;for(const auto& q:resample(p,.04))n+=!c.ok[c.at(q.x,q.z)];return n;}
// Least change of curvature, ends held, pushed off whatever is nearer than 15 cm beyond the body.
static Line bend(const Clear& c,Line q,int rounds) {
    std::vector<std::array<double,4>> A,L;
    for(int it=0;it<rounds;++it) {
        if(it%15==0) {
            q=resample(q,.1);const int n=int(q.size());if(n<5)return q;
            A.assign(n,{});
            const auto add=[&](std::initializer_list<double> k,double w){const std::vector<double> v(k);for(int i=0;i+int(v.size())<=n;++i)for(std::size_t a=0;a<v.size();++a)for(std::size_t b=a;b<v.size();++b)A[i+b][b-a]+=w*v[a]*v[b];};
            add({1,-2,1},40.);add({-1,3,-3,1},400.);
        }
        const int n=int(q.size());L=A;Line z=q;
        for(int i=0;i<n;++i) {
            const int k=c.at(q[i].x,q[i].z);double w=1.;
            const double need=std::clamp(.15-double(c.s[k]),0.,.12);
            if(need>0.) {
                const int x=k%c.w,y=k/c.w;w=31.;
                if(x>0&&x<c.w-1&&y>0&&y<c.d-1){z[i].x+=need*(c.s[k+1]-c.s[k-1])/(2*c.cell);z[i].z+=need*(c.s[k+c.w]-c.s[k-c.w])/(2*c.cell);}
            }
            if(i<2||i>=n-2){w=1e6;z[i]=q[i];}
            L[i][0]+=w;z[i].x*=w;z[i].z*=w;
        }
        for(int i=0;i<n;++i) {   // banded Cholesky, three below the diagonal
            for(int j=std::max(0,i-3);j<=i;++j) {
                double v=L[i][i-j];for(int k=std::max(0,i-3);k<j;++k)if(j-k<=3)v-=L[i][i-k]*L[j][j-k];
                L[i][i-j]=i==j?std::sqrt(v):v/L[j][0];
            }
            for(int k=std::max(0,i-3);k<i;++k){z[i].x-=L[i][i-k]*z[k].x;z[i].z-=L[i][i-k]*z[k].z;}
            z[i].x/=L[i][0];z[i].z/=L[i][0];
        }
        for(int i=n-1;i>=0;--i) {
            for(int k=i+1;k<std::min(n,i+4);++k){z[i].x-=L[k][k-i]*z[k].x;z[i].z-=L[k][k-i]*z[k].z;}
            z[i].x/=L[i][0];z[i].z/=L[i][0];
        }
        q=std::move(z);
    }
    return q;
}
static Line natural(const Clear& c,const Line& raw) {
    const int base=blocked(c,raw);
    for(int rounds:{60,25,10,4}){auto n=bend(c,raw,rounds);if(blocked(c,n)<=base)return n;}
    return resample(raw,.1);
}
int main(int argc,char** argv) {
#ifdef _WIN32
    SetPriorityClass(GetCurrentProcess(),BELOW_NORMAL_PRIORITY_CLASS);
#endif
    const std::string home=std::string(argv[1])+"/";const int threads=std::atoi(argv[2]);const std::size_t most=argc>3?std::atoi(argv[3]):1u<<30;
    const auto began=std::chrono::steady_clock::now();
    const auto seconds=[&]{return std::chrono::duration<double>(std::chrono::steady_clock::now()-began).count();};
    Card card;{std::ifstream in(home+"pather.state",std::ios::binary);std::vector<std::uint8_t> b((std::istreambuf_iterator<char>(in)),{});MemoryInputArchive a(b);if(!card.deserialize(a)){std::puts("map refused");return 1;}}
    for(auto& b:card.solids)b.update(identity);
    const std::vector<double> open(card.door_opening_count,1.);
    const auto leaves=card.posed_leaves(open,-1);
    std::vector<std::vector<Vec>> from(card.rooms.size()),to(card.rooms.size());
    {std::ifstream in(home+"list.txt");std::string line;while(std::getline(in,line)){std::istringstream w(line);std::string k;int r;Vec p;if(w>>k>>r>>p[0]>>p[1]>>p[2])(k=="from"?from:to).at(r).push_back(p);}}
    std::map<int,Clear> clears;
    const auto clear=[&](double y)->const Clear* {const auto it=clears.find(int(std::lround(y/.05)));return it==clears.end()?nullptr:&it->second;};
    for(int k=-120;k<160;++k){std::ifstream in(home+"clear_"+std::to_string(k)+".bin",std::ios::binary);if(!in)continue;auto& c=clears[k];in.read((char*)&c.w,8);in.read((char*)&c.x0,24);c.ok.resize(std::size_t(c.w)*c.d);c.s.resize(c.ok.size());in.read((char*)c.ok.data(),c.ok.size());in.read((char*)c.s.data(),c.s.size()*4);}
    const auto& any=clears.begin()->second;const int W=any.w,D=any.d;
    constexpr int floors=4;const auto floor_of=[](double y){return y<-1.?0:y<1.5?1:y<5.?2:3;};
    // Rooms' grids first, side by side; then one flood a starting place.
    std::vector<int> order;for(int r=0;r<int(card.rooms.size());++r)if(!from[r].empty()&&!to[r].empty())order.push_back(r);
    std::ranges::sort(order,{},[&](int r){return -double(to[r].size())*from[r].size();});
    std::vector<RoomSearch> grids(card.rooms.size());
    const auto each=[&](std::size_t count,auto&& work){std::atomic<std::size_t> next{0};std::vector<std::jthread> pool;for(int t=0;t<threads;++t)pool.emplace_back([&,t]{for(std::size_t i;(i=next++)<count;)work(i,t);});};
    each(order.size(),[&](std::size_t i,int){const int r=order[i];auto all=from[r];all.insert(all.end(),to[r].begin(),to[r].end());all.erase(all.begin());
        grids[r].begin_to(card,r,from[r][0],std::move(all),leaves);while(!grids[r].step(card,1<<20));});
    std::printf("%zu rooms' grids in %.1f s\n",order.size(),seconds());std::fflush(stdout);
    struct Job{int room,source;};std::vector<Job> jobs;for(int r:order)for(std::size_t s=0;s<std::min(most,from[r].size());++s)jobs.push_back({r,int(s)});
    std::array<std::vector<double>,floors> total,node;for(auto* a:{&total,&node})for(auto& f:*a)f.assign(std::size_t(W)*D,0.);
    std::atomic<std::size_t> lines{0},missing{0},done{0};std::atomic<double> metres{0.};std::array<std::mutex,floors> lock;
    each(jobs.size(),[&](std::size_t i,int) {
        const auto [r,s]=jobs[i];thread_local RoomSearch search;thread_local int held=-1;
        if(held!=r){search=grids[r];held=r;}
        search.start(s);while(!search.step(card,1<<20));
        const std::size_t F=from[r].size(),count=F+to[r].size();
        const int level=floor_of(from[r][s][1]);std::map<int,float> none;std::vector<float> splat(std::size_t(W)*D,0.f);
        std::size_t made=0;double length=0.;
        for(std::size_t d=0;d<count;++d) {
            if(int(d)==s)continue;
            const auto path=search.path(int(d));if(path.empty()){++missing;continue;}
            const auto& goal=d<F?from[r][d]:to[r][d-F];
            Line raw{{from[r][s][0],from[r][s][2]}};double low=path[0][1];for(const auto& p:path){raw.push_back({p[0],p[2]});low=std::min(low,p[1]);}raw.push_back({goal[0],goal[2]});
            const auto* c=clear(low);if(!c)c=clear(from[r][s][1]);
            const auto line=c?natural(*c,raw):resample(raw,.1);
            for(const auto& q:resample(line,any.cell)){splat[any.at(q.x,q.z)]+=float(any.cell);length+=any.cell;}
            ++made;
        }
        lines+=made;double m=metres;while(!metres.compare_exchange_weak(m,m+length));
        if(made) {   // every starting place counts the same, however many it reaches
            std::lock_guard hold(lock[level]);auto& sum=total[level];const double w=1./made;for(std::size_t k=0;k<sum.size();++k)if(splat[k]!=0.f)sum[k]+=splat[k]*w/F;
            auto& raw=node[level];for(std::size_t k=0;k<raw.size();++k)raw[k]+=splat[k];
        }
        const auto n=++done;if(n%200==0){std::printf("%zu of %zu starting places, %zu lines, %.0f s\n",n,jobs.size(),lines.load(),seconds());std::fflush(stdout);}
    });
    for(int f=0;f<floors;++f){std::vector<float> a(total[f].begin(),total[f].end()),b(node[f].begin(),node[f].end());std::ofstream(home+"share_"+std::to_string(f)+".f32",std::ios::binary).write((char*)a.data(),a.size()*4);std::ofstream(home+"count_"+std::to_string(f)+".f32",std::ios::binary).write((char*)b.data(),b.size()*4);}
    std::printf("%zu starting places, %zu lines, %.0f km walked, %zu pairs with no way, %.0f s\n",jobs.size(),lines.load(),metres.load()/1000.,missing.load(),seconds());
}
