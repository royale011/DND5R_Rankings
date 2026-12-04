"""XPHB Spike Growth / TCE Gathered Swarm against one grounded target on a real path."""
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path
import json
import os
import subprocess
import tempfile

from dpr.resource_matrix.model import auto, proficiency, slots
from dpr.resource_matrix.subclasses.adoption import mod_for


@dataclass(frozen=True)
class PathGeometry:
    feet: int
    out_after_push: bool = False
    loses_melee: bool = False
    retreat_after_round: bool = False
    enemy_walk_feet: int = 0
    note: str = ""


PATHS = {
    "full": PathGeometry(15, note="两端在荆棘中。可以水平交替推动，近战者沿场外的平行边跟进15尺。"),
    "edge5": PathGeometry(5, out_after_push=True, loses_melee=True,
                          note="仅5尺带刺，余下在场外；目标次轮远离荆棘但仍在普通武器的追击范围。"),
    "edge10": PathGeometry(10, out_after_push=True, loses_melee=True,
                           note="仅10尺带刺，随后推出场；余下近战若追不上，当回合不能再攻击它。"),
    "leave": PathGeometry(15, retreat_after_round=True,
                         note="第一敌方回合从该地面飞离／传送到无刺处，仍在武器能及处；后续集群改为直接伤害。"),
    "walk_out5": PathGeometry(15, retreat_after_round=True, enemy_walk_feet=5,
                             note="目标的首个敌方回合确实步行穿过5尺荆棘离场，仅这一次另受2d4。"),
}


def qualified(cls, level, lane, spec):
    return (cls=="Ranger" and level>=5 and getattr(spec,"short","")=="Swarmkeeper"
            and lane in ("close_burst","close_sustained","ranged_burst","ranged_sustained"))


def eligible_weapon(e):
    return (e.get("kind")=="attack" and bool(e.get("weapon")) and not any(e.get(k) for k in
            ("pet","deployedActor","simulacrumActor","classCompanion","markOnly","cantrip"))
            and e.get("actionEconomy")!="reaction")


def _own_bare_weapon(r):
    if r.conc or r.deploy or any(s in r.name for s in ("印记","微元素","CME","魂灵环绕","集群打击","荆棘丛生")):
        return False
    for turn in r.turns:
        for e in turn:
            if e.get("castSpell") or e.get("spikeGrowthRound") or e.get("swarmGrowth"):return False
            extras=e.get("onceBonus",[])
            if isinstance(extras,dict):extras=[extras]
            if any(isinstance(x,dict) and x.get("key") in ("集群打击","Gathered Swarm") for x in extras):return False
    return any(eligible_weapon(e) for turn in r.turns for e in turn)


def routes(cls,level,lane,spec,base,*,geometry="full",precast=False):
    """New rows only. Put full rows behind spike_path and let the native/HM/CME rows compete."""
    if not qualified(cls,level,lane,spec):return []
    if geometry not in PATHS:raise ValueError(geometry)
    path=PATHS[geometry];near=lane.startswith("close");sustain=lane.endswith("sustained")
    copies=sum(rank>=2 for rank in slots("Ranger",level))
    if copies<(2 if sustain else 1):return []
    face=8 if level>=11 else 6
    dc=8+proficiency(level)+mod_for("Ranger",level,spec)
    ans=[]
    for r in base:
        if not _own_bare_weapon(r):continue
        for last_only in ((False,True) if near and path.loses_melee else (False,)):
            lines=[]
            for i,turn in enumerate(r.turns):
                opening=(i==0 and not precast)
                info={"geometry":geometry,"elapsed":bool(i),"retreat":path.retreat_after_round,"walkCells":path.enemy_walk_feet//5}
                # The cast itself deals nothing and expends the main Magic action.
                marker=auto([],0,swarmGrowthRound=info)
                seq=[marker]
                if not opening:
                    pos=[j for j,e in enumerate(turn) if eligible_weapon(e)]
                    for j,e in enumerate(turn):
                        if j not in pos:
                            if e.get("kind")=="attack" and e.get("actionEconomy")=="reaction":continue
                            seq.append(e);continue
                        policy=dict(cells=path.feet//5,dc=dc,face=face,eligible=not last_only or j==pos[-1],
                                    outAfterPush=path.out_after_push,losesMelee=near and path.loses_melee,
                                    knockProne=near and level>=11 and not path.loses_melee)
                        seq.append(dict(e,swarmGrowth=policy,proneAdv=True) if policy["knockProne"] else dict(e,swarmGrowth=policy))
                lines.append(seq)
            mode="预铺" if precast else "冷启"
            if last_only:mode+="／留到末击"
            name=f"荆棘丛生（{mode}，{geometry}）／"+r.name
            access=replace(r.access,special=max(r.access.special,int(precast)))
            ledger=(f"集群守卫。自己准备并支付二环荆棘丛生，每场一次，专注10分钟。{path.note}"
                    f" 每回合主人的武器命中才可选推动；力量DC{dc}过则无伤，失败每实际5尺2d4。"
                    f"离开地面后仍可攻击，集群改为每回合一次1d{face}；两种用法互斥。"
                    +("事前另付完整魔法动作。" if precast else "首轮魔法动作布场，没有攻击动作。"))
            ans.append(r.variant(name=name,turns=lines,access=access,conc=True,ledger=r.ledger+" "+ledger))
    return ans


def geometry_tag(route):
    """Only the full, repeatable path is a central opportunity; other geometries are sensitivities."""
    for turn in route.turns:
        for event in turn:
            if "swarmGrowthRound" in event:
                return "spike_path" if event["swarmGrowthRound"]["geometry"]=="full" else None
    return None


def grapple_sensitivity(level,strength_mod,foe_str,foe_dex,con_mod,*,speed=30,owner_inside=False,
                        already_grappled=False,owned_ground=True):
    """One owner turn with one free hand. Enemy resists a new grapple using its better save."""
    if level<5 or speed<0 or speed%5:raise ValueError((level,speed))
    dc=8+proficiency(level)+strength_mod
    grapple=1.0 if already_grappled else min(1.,max(0.,(dc-max(foe_str,foe_dex)-1)/20))
    # Grapple drag and difficult terrain add ONE extra foot per foot, each.
    # Both move; the target travels with the ranger and pays only actual distance.
    cells=speed//(5*(2+int(owner_inside)))
    keep=min(1.,max(0.,(11+con_mod)/20))
    checks=owner_inside and owned_ground
    expected=sum(keep**i for i in range(cells)) if checks else cells
    hazard_hp=5*expected*grapple
    return dict(grapple_dc=dc,grapple_success=grapple,weapon_attacks_replaced=int(not already_grappled),
                required_free_hands=1,dragged_feet=5*cells,owner_walk_damage=hazard_hp if owner_inside else 0.,
                owner_spell_damage=hazard_hp if owned_ground else 0.,field_owner_damage=hazard_hp,
                concentration_lasts=1.-grapple+grapple*(keep**cells if checks else 1.))

@lru_cache(None)
def _staged_kernel(patch):
    """Tests can use a future kernel without touching the one used by live workers."""
    official=Path(__file__).resolve().parent/'resource_matrix'
    content=Path(patch).read_bytes()
    if b'if(e.swarmGrowthRound)' not in content or b'if(e.swarmGrowth)' not in content:
        raise ValueError("selected kernel does not implement Swarmkeeper terrain")
    temp=tempfile.TemporaryDirectory(prefix="dpr-spike-growth-")
    directory=Path(temp.name);(directory/'subclasses').mkdir()
    (directory/'simulate.mjs').write_bytes(content)
    for name in ("martial_events.mjs","orb.mjs"):
        (directory/'subclasses'/name).write_bytes((official/'subclasses'/name).read_bytes())
    return temp,directory/'simulate.mjs'


def node(jobs,samples,seed,*,kernel=None):
    """Frozen deployments must supply the reviewed future kernel for marked jobs."""
    if not jobs:return []
    from dpr.resource_matrix.engine import node as formal_node
    if not any("swarmGrowthRound" in e for j in jobs for turn in j["turns"] for e in turn):
        return formal_node(jobs,samples,seed)
    official=Path(__file__).resolve().parent/'resource_matrix'/'simulate.mjs'
    patch=kernel or os.environ.get("DPR_SPIKE_GROWTH_KERNEL")
    if patch:
        keep,actual=_staged_kernel(str(Path(patch).resolve()))
    else:
        if b'if(e.swarmGrowthRound)' not in official.read_bytes():
            raise RuntimeError("set DPR_SPIKE_GROWTH_KERNEL to the reviewed future simulate.mjs for this audit")
        actual=official
    data=json.dumps(dict(jobs=jobs,trials=samples,seed=seed),separators=(",",":"))
    got=subprocess.run(["node",str(actual)],input=data,encoding="utf8",capture_output=True,check=True)
    output=json.loads(got.stdout)
    if len(output)!=len(jobs):raise ValueError("incomplete spike-growth result")
    return output
