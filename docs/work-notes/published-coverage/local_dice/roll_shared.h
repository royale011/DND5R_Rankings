/* The native CPU and OpenCL tests compile these same finite, integer-only events. */
#ifdef __OPENCL_C_VERSION__
typedef uint u32; typedef ulong u64;
#define GLOBAL __global
#else
#include <cstdint>
using u32=std::uint32_t; using u64=std::uint64_t;
#define GLOBAL
#endif

static inline u32 step_base(u32 *state){u32 x=*state;x^=x<<13;x^=x>>17;x^=x<<5;return *state=x;}
static inline u32 step_scc(u32 *state){u32 x=(*state+=0x9e3779b9u);x=(x^(x>>16))*0x21f0aaadu;x=(x^(x>>15))*0x735a2d97u;return x^(x>>15);}
static inline u32 least(u32 a,u32 b){return a<b?a:b;}

static inline void block_roll(GLOBAL const u32 *jobs, GLOBAL const u32 *events, GLOBAL const u32 *tables,
                              GLOBAL const u32 *blocks, GLOBAL u64 *output, u32 index){
    GLOBAL const u32 *b=blocks+4*index;
    GLOBAL const u32 *j=jobs+16*b[0];
    const u32 hp=j[0],count=j[1],rounds=j[2],flags=j[10];
    u32 rng=b[3];u64 acc[15]={0};
    for(u32 trial=b[1];trial<b[1]+b[2];++trial){
        u32 damage[3]={0,0,0},unit_raw=0,unit_cap=0,previous=0;
        u32 react=j[8]^j[9]^((trial+1u)*0x9e3779b1u),lr=j[11];
        int remaining[4]={-1,-1,-1,-1};u32 begin=j[3];
        for(u32 turn=0;turn<rounds;++turn){
            u32 used=0;
            for(u32 i=begin;i<j[4+turn];++i){
                GLOBAL const u32 *e=events+20*i;
                if(e[7]&2u){if(e[7]&4u)used&=~2u;else if(!(e[7]&1u))used&=~1u;}
                u32 rolled=e[3];
                if(e[6]>1){
                    u64 product=(u64)step_base(&rng)*e[6];u32 slot=(u32)(product>>32),frac=(u32)product;
                    GLOBAL const u32 *pick=tables+3*(e[5]+slot);
                    rolled+=(pick[1]||frac<pick[0])?slot:pick[2];
                }
                for(u32 t=e[1];t<least(count,e[1]+e[2]);++t){
                    u32 bit=1u<<t;int failed=(!e[0]||(e[8]&bit))!=0;
                    if(!failed){u32 draw=step_base(&rng);failed=((e[15]&bit)||draw<e[12+t]);}
                    if(!failed && e[9] && damage[t]<hp){
                        for(u32 actor=0;actor<4;++actor){
                            u32 who=1u<<actor;
                            if(!(e[9]&who)||(used&who))continue;
                            if(remaining[actor]<0)remaining[actor]=(int)((e[10]>>(8*actor))&255u);
                            if(!remaining[actor])continue;
                            used|=who;--remaining[actor];
                            u32 draw=step_scc(&react);failed=((e[19]&bit)||draw<e[16+t]);
                            if(failed&&(flags&8u)&&lr){--lr;failed=0;}
                            break;
                        }
                    }
                    u32 amount=(failed?rolled:((e[7]&8u)?rolled/2:0))*e[4];
                    if(e[7]&1u){unit_raw+=amount;if(damage[t]<hp)unit_cap+=least(hp-damage[t],amount);}
                    damage[t]+=amount;
                }
            }
            if(flags&1u){
                u32 total=0,cap=0,killed=0;
                for(u32 t=0;t<count;++t){total+=damage[t];cap+=least(hp,damage[t]);killed+=damage[t]>=hp;}
                acc[6+turn]+=total-previous;previous=total;
                if(flags&2u){acc[9+turn]+=cap;acc[12+turn]+=(killed==count);}
            }
            begin=j[4+turn];
        }
        u32 raw=0,cap=0,dead=0;
        for(u32 t=0;t<count;++t){raw+=damage[t];cap+=least(hp,damage[t]);dead+=(damage[t]>=hp);}
        acc[0]+=raw;acc[1]+=cap;acc[2]+=(dead==count);acc[3]+=(u64)cap*cap;acc[4]+=unit_raw;acc[5]+=unit_cap;
    }
    for(u32 i=0;i<15;++i)output[index*15+i]=acc[i];
}
