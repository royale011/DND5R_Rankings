"""Fit and audit the v2.3 display bands from saved stage percentages; no dice are rolled."""
import argparse
import csv
import math
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import lru_cache
from itertools import pairwise
from pathlib import Path

from .resource_matrix.model import CN, OUT
from .resource_matrix.rank_bands import RANKS


SUSTAINED = "单体持续"
BURST = "单体爆发 T1–T3"
LATE_BURST = "单体爆发 T4"
AREA = "通用范围"
FAR_AREA = "T4 远程范围"
GROUPS = (SUSTAINED, BURST, LATE_BURST, AREA, FAR_AREA)
# Frozen v2.2 lower limits from S+ to C-. D starts strictly above 3, E at 1.
OLD = {
    SUSTAINED: (30,26,23,20,18,100/6,100/7,12.5,100/9,10,100/12,6.25),
    BURST: (40,36,32,28,24,20,17.5,15,12.5,10,100/12,6.25),
    LATE_BURST: (30,28,26,24,22,20,17.5,15,12.5,10,100/12,6.25),
    AREA: (45,40,35,30,25,20,17.5,15,12.5,10,100/12,6.25),
    FAR_AREA: (49,46.7,45,30,25,20,17.5,15,12.5,10,100/12,6.25),
}


def group_for(lane, tier):
    if lane not in CN.values() or tier not in range(1,5):
        raise ValueError((lane,tier,"unknown DPR lane or tier"))
    if lane.endswith("持续"):
        return SUSTAINED
    if lane.endswith("爆发"):
        return LATE_BURST if tier == 4 else BURST
    return FAR_AREA if tier == 4 and lane == "远程范围" else AREA


@dataclass(frozen=True)
class Point:
    who: str
    scope: str
    cls: str
    tier: int
    lane: str
    score: float
    error: float


def read_points(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        result=[Point(r["身份"], r["范围"], r["职业"], int(r["Tier"]), r["分项"],
                      float(r["查档用未舍入%"]), float(r["误差参照pp"])) for r in csv.DictReader(stream)]
    if len({(p.who,p.tier,p.lane) for p in result})!=len(result):raise ValueError("duplicate stage cells")
    if any(not math.isfinite(x) or x<0 for p in result for x in (p.score,p.error)):
        raise ValueError("nonfinite or negative measured value")
    return result


def letter(value, cuts, e_min, e_max):
    if value == 0:
        return "F"
    if value < e_min:
        return "E-"
    if value <= e_max:
        return "E"
    return next((rank for rank, cut in zip(RANKS, cuts) if value >= cut), "D")


class Population:
    def __init__(self, points, error_factor=2.0, floor=.025):
        self.rows = [p for p in points if p.score > 0]
        self.x = sorted(p.score for p in self.rows)
        # One support observation per class/phase/lane and equivalent output.
        # Six decimal places are used only for support counting, never for grading.
        groups = {}
        for p in self.rows:
            key = (p.cls, p.tier, p.lane, round(p.score, 6))
            if key not in groups or p.error > groups[key].error:
                groups[key] = p
        self.units = sorted(p.score for p in groups.values())
        self.lows, self.highs = self.envelopes(self.rows,error_factor,floor)
        self.unit_lows, self.unit_highs = self.envelopes(groups.values(),error_factor,floor)
        self.stress_low, self.stress_high = self.envelopes(groups.values(),2*error_factor,floor)
        ordered = sorted(self.rows,key=lambda p:p.score)
        self.left_limit = [-math.inf]
        for p in ordered:
            self.left_limit.append(max(self.left_limit[-1],p.score+max(floor,error_factor*p.error)))
        self.right_limit = [math.inf]
        for p in reversed(ordered):
            self.right_limit.append(min(self.right_limit[-1],p.score-max(floor,error_factor*p.error)))
        self.right_limit.reverse()
        self.support = max(3, math.ceil(math.sqrt(len(self.units))/3))

    @staticmethod
    def envelopes(points, factor, floor):
        pairs = [(p.score, max(floor, factor*p.error)) for p in points]
        return sorted(x-e for x,e in pairs), sorted(x+e for x,e in pairs)

    def exposures(self, cut):
        return (bisect_right(self.lows,cut) - bisect_left(self.highs,cut),
                bisect_right(self.unit_lows,cut) - bisect_left(self.unit_highs,cut))

    def position(self, cut, *, inclusive=False):
        search = bisect_right if inclusive else bisect_left
        return search(self.x,cut), search(self.units,cut)

    def edge_cost(self, cut):
        raw, units = self.exposures(cut)
        inner = bisect_right(self.units,cut+.10)-bisect_left(self.units,cut-.10)
        wide = bisect_right(self.units,cut+.50)-bisect_left(self.units,cut-.50)
        # Central 0.20 pp density relative to the surrounding 0.80 pp.
        density = 4*(inner+.25)/(wide-inner+1)
        stress = bisect_right(self.stress_low,cut)-bisect_left(self.stress_high,cut)
        return (raw*len(self.units)/max(1,len(self.x))+units)/2 + .2*stress + .45*min(4,density)


def gap_options(populations, old, lo, hi, *, minimum=.05):
    scores = sorted(set(x for pop in populations for x in pop.x))
    for a,b in pairwise(scores):
        if b < lo or a > hi or b-a <= minimum+1e-12:
            continue
        indices=[bisect_right(p.x,a) for p in populations]
        left=max(p.left_limit[i] for p,i in zip(populations,indices))
        right=min(p.right_limit[i] for p,i in zip(populations,indices))
        middle = round(min(hi,max(lo,(a+b)/2)), 2)
        guarded = round(min(hi,b-minimum/2,max(lo,a+minimum/2,(left+right)/2)), 2)
        for value in dict.fromkeys((old,middle,guarded)):
            if lo-1e-10 <= value <= hi+1e-10 and a < value < b:
                yield value, a, b


def anchor(populations, old, radius, *, upper=math.inf, minimum_upper=1):
    """Preserve a well-buffered old split. If moving, prefer its membership when safe."""
    values = sorted(x for p in populations for x in p.x)
    former = bisect_left(values,old)
    candidates = []
    for cut,a,b in gap_options(populations,old,old-radius,old+radius):
        i = bisect_left(values,cut)
        if cut >= upper or bisect_left(values,upper)-i < minimum_upper:
            continue
        risk = sum(pop.exposures(cut)[0] for pop in populations)
        candidates.append(((risk, abs(i-former), cut != old, abs(cut-old), -(b-a), cut),cut))
    return min(candidates)[1] if candidates else old


def exceptional_far_area(population):
    """Test whether the old A+ interval contains an isolated, upper-half alternative."""
    old_minus,old_plus=OLD[FAR_AREA][2:4]
    halfway=(old_plus+old_minus)/2
    lower=[x for x in population.x if old_plus<=x<halfway]
    higher=[x for x in population.x if halfway<=x<old_minus]
    if lower and higher:
        a,b=max(lower),min(higher)
        cut=round((a+b)/2,2)
        if b-a >= (old_minus-old_plus)/5 and not population.exposures(cut)[0]:
            return cut
    return None


@dataclass(frozen=True)
class Edge:
    values: tuple
    positions: tuple
    cost: float


def make_edge(pops, values, cost=0., *, inclusive=False):
    return Edge(tuple(values), tuple(p.position(x,inclusive=inclusive) for p,x in zip(pops,values)), cost)


def free_edges(pops, old, width, lo, hi, *, anchor_weight=1.):
    best = {}
    for cut,a,b in gap_options(pops,old,lo,hi):
        cost = sum(p.edge_cost(cut) for p in pops) / len(pops)
        transferred = 0.
        for pop in pops:
            r,g = pop.position(cut); previous_r,previous_g = pop.position(old)
            transferred += (abs(r-previous_r)/max(1,len(pop.x)) + abs(g-previous_g)/max(1,len(pop.units)))/2
        # Moving 5% of an otherwise equivalent distribution costs one unit.
        cost += 20*transferred/len(pops)
        cost += anchor_weight*((cut-old)/width)**2 + .12/(.05+b-a)
        edge = make_edge(pops,[cut]*len(pops),cost)
        # In the same empty interval keep the better-buffered placement.
        if edge.positions not in best or (cost,abs(cut-old)) < (best[edge.positions].cost,abs(best[edge.positions].values[0]-old)):
            best[edge.positions] = edge
    return sorted(best.values(),key=lambda edge:edge.values)


@lru_cache(maxsize=16384)
def imbalance(left, right):
    # Only penalize neighboring populations outside a broad 3:1 tolerance.
    ratio = (max(left,right)+1)/(min(left,right)+1)
    return max(0.,math.log(ratio/3))**2


def solve(pops, names, tops, e_max, balance=1.):
    layers = [[make_edge(pops,[e_max]*len(pops),inclusive=True)]]
    old_ascending = [[e_max] for _ in pops]
    for i in range(11,-1,-1):
        nominal = [OLD[name][i] for name in names]
        for grid,x in zip(old_ascending,nominal):
            grid.append(x)
        if i in tops:
            layers.append([make_edge(pops,tops[i])]); continue
        x = nominal[0]
        lower = OLD[names[0]][i+1] if i<11 else e_max
        higher = OLD[names[0]][i-1]
        width = (higher-lower)/2
        if i==3 and names[0]==AREA:
            choices = free_edges(pops,x,1.,x-1.5,x+1.5,anchor_weight=2.)
        else:
            choices = free_edges(pops,x,width,max(e_max+.1,x-1.8*width),x+1.8*width)
        if not choices:raise ValueError((names,i,"no measured gap"))
        layers.append(choices)
    layers.append([make_edge(pops,[math.inf]*len(pops))])
    # A state keeps the last two cuts; the next step can compare adjacent bands.
    states = {(0,0):(0., (), ())}
    for index in range(1,len(layers)):
        nxt = {}
        intervals = {}
        for b,prev in enumerate(layers[index-1]):
            for c,cur in enumerate(layers[index]):
                if index < len(layers)-1 and any(v-u < .4*(grid[index]-grid[index-1])-1e-9
                                                  for u,v,grid in zip(prev.values,cur.values,old_ascending)):
                    continue
                counts = tuple((v[0]-u[0],v[1]-u[1]) for u,v in zip(prev.positions,cur.positions))
                lack = 0.
                for (n,m),p in zip(counts,pops):
                    lack += (40 if n==0 else 0) + 10*max(0.,1-m/p.support)**2
                    # There are 13 ordinary grades above E. A grade can be 2.5
                    # times their mean share without any crowding penalty.
                    total=len(p.x)-bisect_right(p.x,e_max)
                    groups=len(p.units)-bisect_right(p.units,e_max)
                    excess=max(n/max(1,total),m/max(1,groups))*13/2.5-1
                    lack += 25*max(0.,excess)**2
                intervals[b,c] = counts,cur.cost + balance*lack/len(pops)
        for (a,b),(cost,prior,path) in states.items():
            for c in range(len(layers[index])):
                if (b,c) not in intervals:continue
                counts,term = intervals[b,c]
                disparity = sum((imbalance(n,m)+imbalance(g,h))/2 for (n,g),(m,h) in zip(prior,counts))
                scarce_cliffs=0
                for (n,_),(m,_),pop,name in zip(prior,counts,pops,names):
                    smaller_rank=14-index if n<=m else 13-index
                    protected=3 if name in (AREA,FAR_AREA) else 1
                    if smaller_rank>=protected and min(n,m)<=pop.support and max(n,m)>4*max(1,min(n,m)):
                        scarce_cliffs+=1
                score = cost+term+balance*(6*disparity+8*scarce_cliffs)/len(pops)
                if (b,c) not in nxt or score < nxt[b,c][0]:
                    nxt[b,c] = score,counts,(*path,c)
        if not nxt:raise ValueError((names,index,"no ordered scale within movement windows"))
        states=nxt
    _,_,path=min(states.values(),key=lambda x:x[0])
    chosen=[layer[i].values for layer,i in zip(layers[1:-1],path[:-1])]
    return {name:tuple(v[j] for v in reversed(chosen)) for j,name in enumerate(names)}


def fit(points, *, error_factor=1., floor=.025, balance=1.):
    grouped = defaultdict(list)
    for p in points:grouped[group_for(p.lane,p.tier)].append(p)
    pops = {k:Population(grouped[k],error_factor,floor) for k in GROUPS}
    all_pops=list(pops.values())
    e_min=anchor(all_pops,1,.10); e_max=anchor(all_pops,3,.30)
    answer={}
    for name in GROUPS[:3]:
        p=pops[name];old=OLD[name][0]
        top=anchor([Population(grouped[name],2*error_factor,floor)],old,1,
                   minimum_upper=min(2,sum(x>=old for x in p.x)) or 1)
        answer.update(solve([p],[name],{0:(top,)},e_max,balance))
    area_tops={}
    for name in (AREA,FAR_AREA):
        p=pops[name];upper=math.inf;seq=[]
        for index in range(3):
            nominal=OLD[name][index]
            radius=1 if index==0 else min(2.,(OLD[name][index-1]-nominal)/2)
            if name==FAR_AREA and index==2 and (exception:=exceptional_far_area(p)) is not None:
                top=exception
            else:
                # A meteor-strength reference can have an empty grade in the
                # other distance/tiers. Never lower an area anchor just to fill it.
                needed=int(any(nominal<=x<upper for x in p.x))
                top=anchor([p],nominal,radius,upper=upper,minimum_upper=needed)
            seq.append(top);upper=top
        area_tops[name]=seq
    tops={i:tuple(area_tops[n][i] for n in (AREA,FAR_AREA)) for i in range(3)}
    answer.update(solve([pops[AREA],pops[FAR_AREA]],[AREA,FAR_AREA],tops,e_max,balance))
    return answer,e_min,e_max


def validate_active(result,lo,hi):
    from .resource_matrix.rank_bands import E_MIN_PERCENT,E_MAX_PERCENT,bands_for
    for lane,title in CN.items():
        for stage in range(1,5):
            if bands_for(lane,stage)[:-4]!=result[group_for(title,stage)]:
                raise ValueError((lane,stage,'measured proposal differs from frozen scale'))
    if (lo,hi)!=(E_MIN_PERCENT,E_MAX_PERCENT):raise ValueError('measured low anchors differ')


def calibration_inputs():
    """The signed population that defined v2.3, before later builds were measured."""
    import hashlib
    data=OUT.parent/"dpr-rank-density-v23/calibration-inputs.csv"
    if hashlib.sha256(data.read_bytes().replace(b"\r\n",b"\n")).hexdigest()!="1f72f62842abb1b03c5a617bca3709119dfa28b5893337d166d75f6af0308e35":
        raise ValueError("v2.3 定线时的身份、实值或误差参照已改变")
    return data


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tiers',type=Path,help='显式选择实测表；--check 单独使用时重放原始定线样本')
    parser.add_argument('--out',type=Path,help='导出分布、上下侧样本与换档明细')
    parser.add_argument('--sensitivity',action='store_true',help='另做参数敏感性及逐职业留出验证')
    parser.add_argument('--check',action='store_true',help='检验重新拟合与现行冻结档线逐项一致')
    args=parser.parse_args()
    source=args.tiers or (calibration_inputs() if args.check else OUT/'official/tiers.csv')
    points=read_points(source)
    data=[p for p in points if p.scope=='官方子职']
    result,lo,hi=fit(data)
    if args.check:
        validate_active(result,lo,hi)
    if args.out:
        from .rank_density_report import diagnostics
        diagnostics(points,(result,lo,hi),args.out,stability=args.sensitivity)
    elif args.sensitivity:parser.error('--sensitivity requires --out')
    print('E',lo,hi)
    for n,v in result.items():
        chosen=[p for p in data if group_for(p.lane,p.tier)==n]
        c=Counter(letter(p.score,v,lo,hi) for p in chosen)
        print(n,v,[c[r] for r in RANKS])


if __name__=='__main__':main()
