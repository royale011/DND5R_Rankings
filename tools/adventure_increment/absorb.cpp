// A closed experiment on one-target jobs, not a replacement for the dice adapter.
// Every transition still executes after the cap. Never truncate raw expected damage.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <chrono>
#include <iostream>
#include <vector>
#include <map>
#include <tuple>
#include <sstream>
#include <string>
#include <stdexcept>
#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <psapi.h>
#ifdef far
#undef far
#endif
#else
#include <fstream>
#endif
using namespace std;
using Clock=chrono::steady_clock;
using Real=double;
using Die=array<int,3>;
using Bag=vector<Die>;
using Vec=vector<Real>;
static map<Bag,Vec> distributions;
static void check(bool ok){if(!ok)throw runtime_error("unknown kernel or lost probability");}
static int64_t peak(){
#ifdef _WIN32
    PROCESS_MEMORY_COUNTERS pm{};
    check(GetProcessMemoryInfo(GetCurrentProcess(), &pm, sizeof pm)!=0);
    return int64_t(pm.PeakWorkingSetSize);
#else
    // Linux getrusage can include the Python launcher before exec.
    ifstream f("/proc/self/status");
    string s;
    while(getline(f,s)) if(s.rfind("VmHWM:",0)==0)return stoll(s.substr(6))*1024;
    throw runtime_error("missing process high water mark");
#endif
}
static long long mark(){return chrono::duration_cast<chrono::nanoseconds>(Clock::now().time_since_epoch()).count();}
static const Vec& rolls(const Bag& d){
    auto it=distributions.find(d);
    if(it!=distributions.end())return it->second;
    Vec p{1};
    for(auto [count,faces,minimum]:d)for(int j=0;j<count;j++){
        Vec q(p.size()+faces);
        for(int i=1;i<=faces;i++)for(size_t k=0;k<p.size();k++)q[k+max(i,minimum)]+=p[k]/faces;
        p.swap(q);
    }
    return distributions.emplace(d,move(p)).first->second;
}
struct Hit {
    int start,flat,bonus,graze,threshold,natural,vex,adv,studied,tattoo,elf,retry,far,force;
    Bag dice;
};
struct Path {
    Vec prob;
    Real mass=0;
    Real raw=0,done=0;
    void extend(int n){if(int(prob.size())<n)prob.resize(n);}
};
struct Roll {
    Real miss=0,normal=0,critical=0,twenty=0;
    void add(int r,int ac,const Hit& h,Real p){
        if(r==20)twenty+=p;
        else if(r>=h.threshold)critical+=p;
        else if(r==1||r+h.bonus<ac)miss+=p;
        else if(h.force)critical+=p;
        else normal+=p;
    }
};
static Roll faces(int ac,const Hit& h,bool token,bool reroll){
    bool edge=h.adv||token;
    // Re-match the chosen historical kernel, including long-range penalty
    // cancellation and the single retained replacement roll for this scope.
    int n=(!reroll&&!h.far&&edge)?(h.elf?3:2):1;
    bool low=h.far&&!edge;
    Roll v;
    for(int r=1;r<=20;r++) {
        auto cdf=[n](Real p){ return n==3?p*p*p:n==2?p*p:p;};
        Real weight=low?(41-2*r)/400.0:cdf(r/20.)-cdf((r-1)/20.);
        v.add(r,ac,h,weight);
    }
    return v;
}
struct Totals {
    int hp;Vec tail;
    int64_t cells=0, updates=0,maxWidth=0,bytes=0,steps=0;
};
static void shift(Path& dest,const Path& p,Real weight,const Vec& step,int offset,int cap,Totals& perf){
    if(weight==0)return;
    const int n=p.prob.size(), m=step.size();
    const int top=min(cap,n+m-2+offset);
    dest.extend(top+1);
    Real mean=offset;
    for(int i=0;i<m;i++)mean+=i*step[i];
    dest.mass+=p.mass*weight;
    dest.raw+=weight*(p.raw+p.mass*mean);
    Real passed=p.done;
    for(int i=0;i<m;i++){
        if(!step[i])continue;
        int threshold=max(0,perf.hp-offset-i);
        if(threshold<int(perf.tail.size()))passed+=step[i]*perf.tail[threshold];
        const int begin=offset+i;
        const Real scale=weight*step[i];
        const int end=min(n,max(0,cap-begin));
        auto* src=p.prob.data();
        auto* dst=dest.prob.data();
        if(end>0){
            for(int k=0;k<end;k++)dst[k+begin]+=scale*src[k];
        }
        perf.updates+=end;
    }
    dest.done+=weight*passed;
    // A tail shares probability mass, not a future attack state. Its future
    // raw expectation continues through the full mass and first moment above.
}
static void solve(const string& msg,bool absorbed) {
    auto start=mark();
    istringstream f(msg);
    int trials,hp,rounds,n;
    Real ac;
    f>>trials>>hp>>ac>>rounds>>n;
    check(f.good()&&n>0&&n<=36&&rounds>=1&&trials>0&&ac>0&&ac<100&&hp>0&&hp<1000);
    vector<Hit> actions(n);
    int tattoos=0;
    for(auto& h:actions){
        int bag=0;
        f>>h.start>>h.flat>>h.bonus>>h.graze>>h.threshold>>h.natural>>h.vex>>h.adv>>h.studied>>h.tattoo
          >>h.elf>>h.retry>>h.far>>h.force>>bag;
        check(!f.fail()&&bag>=0&&bag<=60&&h.flat>=0&&h.natural>=0&&h.graze>=0);
        h.dice.resize(bag);
        tattoos+=h.tattoo;
        for(auto& d:h.dice){
            f>>d[0]>>d[1]>>d[2];
            check(!f.fail()&&d[0]>0&&d[1]>0&&d[1]<=20&&d[2]>0&&d[2]<=d[1]);
        }
    }
    string extra;check(!(f>>extra));
    int cap=absorbed?hp:10000000;
    Totals record{hp,{}};
    int64_t cost=0;
    // Bits: advantage on the next attack, a reroll spent this turn, tattoo charges spent.
    map<int,Path> current;
    current[0]={{1},1,0};
    Real worst=0;
    const Vec zero={1};
    for(int idx=0;idx<n;idx++){
        const Hit& h=actions[idx];
        map<int,Path> next;
        bool keepInk=tattoos>10;
        auto build=mark();
        const Vec* dist[2][2];
        for(int ink=0;ink<2;ink++)for(int crit=0;crit<2;crit++){
            auto bag=h.dice;
            if(ink&&h.tattoo)bag.push_back({4,6,1});
            if(crit)for(auto& d:bag)d[0]*=2;
            dist[ink][crit]=&rolls(bag);
        }
        cost+=mark()-build;
        for(const auto& [key,p]:current){
            // For every still-live state store a positive survival CDF
            // below HP. Include the absorbed mass once, not per extra die.
            record.tail.resize(min(int(p.prob.size()),hp));
            Real reverse=0;
            for(int i=int(record.tail.size())-1;i>=0;i--){
                reverse+=p.prob[i];
                record.tail[i]=reverse;
            }
            const int spent=key>>2, retry=h.start?0:(key&2),token=key&1;
            const bool use=h.tattoo&&spent<10;
            int charges=keepInk?spent+int(use):0;
            auto add=[&](Roll prob,int flag,Real w){
                auto& hit=next[(charges<<2)|flag|h.vex];
                shift(hit,p,prob.normal*w,*dist[use][0],h.flat,cap,record);
                shift(hit,p,prob.critical*w,*dist[use][1],h.flat,cap,record);
                shift(hit,p,prob.twenty*w,*dist[use][1],h.flat+h.natural,cap,record);
                if(prob.miss*w>0)shift(next[(spent<<2)|flag|h.studied],p,prob.miss*w,zero,h.graze,cap,record);
            };
            const Real hi=ac-floor(ac);
            for(int side=0;side<=(hi>0);side++){
                int threshold=int(ac)+side;
                Real amount=side?hi:1-hi;
                auto r=faces(threshold,h,token,false);
                if(h.retry&&!retry&&r.miss>0){
                    add(faces(threshold,h,token,true),2,amount*r.miss);
                    r.miss=0;
                }
                add(r,retry,amount);
            }
        }
        Real normal=0;
        int64_t bytes=0;
        for(auto& [key,p]:next){
            if(!p.mass)continue;
            normal+=p.mass;
            if(absorbed&&int(p.prob.size())==hp+1){
                Real low=0;for(int k=0;k<hp;k++)low+=p.prob[k];
                Real rest=p.mass-low;
                check(rest>-2e-11);
                check(abs(p.done-rest)<2e-10);
                p.prob[hp]=p.done;
            }
            record.steps++;
            record.cells+=p.prob.size();
            record.maxWidth=max(record.maxWidth,(int64_t)p.prob.size());
            bytes+=p.prob.capacity()*sizeof(Real);
        }
        for(auto& [k,p]:current)bytes+=p.prob.capacity()*sizeof(Real);
        record.bytes=max(record.bytes,bytes+int64_t(record.tail.capacity()*sizeof(Real)));
        worst=max(worst,abs(normal-1.));check(worst<2e-10);
        for(auto it=next.begin();it!=next.end();)if(!it->second.mass)it=next.erase(it);else ++it;
        current.swap(next);
    }
    // Use the same positive masses in both solvers. Compute the smaller
    // first moment directly. In particular, never sum a long saturated tail
    // into an effective result just above HP and pick it over a legal tie.
    Real raw=0,eff=0,kill=0,mass=0,original=0,small=0,missing=0;
    for(const auto& [key,p]:current) {
        raw+=p.raw;
        for(int i=0;i<min(hp,int(p.prob.size()));i++){
            Real pr=p.prob[i];
            mass+=pr;small+=i*pr;missing+=(hp-i)*pr;
        }
        mass+=p.done;kill+=p.done;
        if(!absorbed){
            Real independent=0;
            for(int i=0;i<int(p.prob.size());i++){
                if(i>=hp)independent+=p.prob[i];
                original+=i*p.prob[i];
            }
            check(abs(independent-p.done)<2e-10);
        }
    }
    check(abs(mass-1)<2e-10);
    eff=missing<hp*mass/2?hp-missing/mass:(small+hp*kill)/mass;
    if(!absorbed)check(abs(raw-original)<2e-8);
    raw/=mass;
    check(raw+1e-8>=eff&&eff>=0&&eff<=hp&&kill>=0&&kill<=mass);
    Real variance=kill*(hp-eff)*(hp-eff);
    for(const auto& [key,p]:current)for(int i=0;i<min(hp,int(p.prob.size()));i++){
        Real delta=i-eff;
        variance+=p.prob[i]*delta*delta;
    }
    kill/=mass;variance/=mass;
    auto end=mark();
    static int index=0;
    static int64_t high=0;
    if(!(index++%64)||cin.peek()==EOF)high=peak();
    cout.precision(17);
    // Variance is for the entire capped damage distribution. There was no
    // sample. A legacy screening width belongs to the policy, not this row.
    cout<<"LAW2 "<<raw/rounds<<' '<<eff/rounds<<' '<<min(1.,kill)<<' '<<variance<<' '<<rounds
        <<' '<<record.steps<<' '<<record.cells<<' '<<record.updates<<' '<<record.maxWidth
        <<' '<<record.bytes<<' '<<high<<' '<<end-start<<' '<<cost<<' '<<abs(mass-1)<<'\n';
}
int main(int argc,char** argv) try {
    check(argc==2&&(string(argv[1])=="cap"||string(argv[1])=="full"));
    ios::sync_with_stdio(false);cin.tie(nullptr);
    string s;while(getline(cin,s)){solve(s,string(argv[1])=="cap");}
    return 0;
}catch(const exception& e){cerr<<e.what()<<'\n';return 2;}
