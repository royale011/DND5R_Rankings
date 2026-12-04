"""Pre-encounter terrain, a particular enemy's movement, and exclusive spell choices."""
from collections import defaultdict
from math import fsum
from .cleave import NAMES as CLEAVE_NAMES,condition_factors


CONDITION_NAMES={
    **CLEAVE_NAMES,
    "ring_edge":"地形·单敌有可往返边界","ring_pair":"地形·两敌共享可往返边界",
    "ring_hold":"敌方回合·指定敌人留在环内","ring_chase":"敌方回合·指定敌人追入",
    "ring_arcanum":"八环秘奥·闪电之环","ring_other_arcanum":"八环秘奥·其他法术",
    "ring_mastery":"奥秘领域八环选法·闪电之环","ring_other_mastery":"奥秘领域八环选法·其他法术",
    "spike_path":"地形·荆棘中有十五尺合法路径",
    "pack_peer":"同一名邻敌盟友也选择协同战斗风格",
    "ring_siberys":"另列·已选西伯瑞斯恩惠","ring_steed":"部署·大型幻影驹已就位",
    "ring_steed_longstrider":"部署·幻影驹另获大步奔行",
}
CONDITIONS=frozenset(CONDITION_NAMES)
MOUNTS=frozenset(("ring_steed","ring_steed_longstrider"))
MAP_FLAGS=frozenset(("ring_edge","ring_pair","ring_hold","ring_chase"))
EMPTY=frozenset()
# Order is low, central, high. These are scenario priors, not pickup surveys.
EDGE=(.25,.50,.70);PAIR=(.10,.25,.38)
HOLD=(.12,.25,.45);CHASE_GIVEN_HOLD=(.10,.25,.45)
ARCANUM=(.10,.22,.40);MASTERY=(.06,.16,.32)
SPIKE={"close":(.15,.30,.50),"ranged":(.25,.45,.65)}
STEED_LEARNED={"Wizard":(.40,.60,.80),"Bard":(.15,.30,.50)}
STEED_TIME=(.20,.35,.55);STEED_SPACE=(.30,.50,.70);LONGSTRIDER=(.08,.20,.40)


class PreparedScopes(dict):
    """The original long-prep tables remain directly readable and unchanged."""
    def __init__(self,tables,cls,level,spec,option):
        super().__init__(tables)
        self.owner=(cls,level,spec,option)


def _index(variant):
    return 0 if variant=="scarce" else 2 if variant in ("rich","extreme") else 1


def _cross(first,second):
    return [(a|b,pa*pb) for a,pa in first for b,pb in second if pa and pb]


def condition_distribution(owner,possible,variant,lane=None):
    """Project a level's physical and character choices only onto the requested flags."""
    cls,level,spec,option=owner
    idx=_index(variant);wanted=CONDITIONS & possible
    state=[(EMPTY,1.)]
    for factor in condition_factors(owner,wanted,variant):state=_cross(state,factor)
    if "pack_peer" in wanted:
        p=(.01,.025,.05)[idx]
        state=_cross(state,[(EMPTY,1-p),({"pack_peer"},p)])
    if level>=15 and (cls in ("Bard","Druid","Sorcerer","Warlock","Wizard")
                      or cls=="Cleric" and spec and spec.name=="Arcana Domain" and level>=17):
        terrain=wanted & {"ring_edge","ring_pair"}
        if terrain or wanted & MOUNTS:
            # The pair map is within the single-enemy open map. Absent flags
            # are projected away after assigning the real mutually exclusive map.
            state=_cross(state,[(EMPTY,1-EDGE[idx]),({"ring_edge"},EDGE[idx]-PAIR[idx]),
                                ({"ring_edge","ring_pair"},PAIR[idx])])
        if wanted & MOUNTS and cls in STEED_LEARNED:
            funded=STEED_LEARNED[cls][idx]*STEED_TIME[idx]*STEED_SPACE[idx]
            spell=LONGSTRIDER[idx]
            mounted=[]
            for s,p in state:
                if "ring_edge" not in s:
                    mounted.append((s,p));continue
                mounted.extend(((s,p*(1-funded)),(s|{"ring_steed"},p*funded*(1-spell)),
                                (s|MOUNTS,p*funded*spell)))
            state=mounted
        if wanted & {"ring_hold","ring_chase"} and (lane is None or not lane.endswith("burst")):
            h=HOLD[idx];c=CHASE_GIVEN_HOLD[idx]
            state=_cross(state,[(EMPTY,1-h),({"ring_hold"},h*(1-c)),({"ring_hold","ring_chase"},h*c)])
        spell_choice=(("ring_arcanum","ring_other_arcanum",ARCANUM[idx]) if cls=="Warlock" else
                      ("ring_mastery","ring_other_mastery",MASTERY[idx]) if cls=="Cleric" else None)
        if spell_choice and (wanted & set(spell_choice[:2])):
            ring,other,p=spell_choice
            # A holder of another unique eighth-level spell cannot profit from
            # map/behavior conditions that gate Lightning Ring alone. Folding
            # such identical alternatives saves scoring the same physical row.
            if not wanted & {"ring_siberys","ring_steed","ring_steed_longstrider"}:
                state=[(s|{ring},mass*p) for s,mass in state]+[(frozenset((other,)),1-p)]
            else:
                state=_cross(state,[({ring},p),({other},1-p)])
    if "spike_path" in wanted and cls=="Ranger" and level>=5 and spec and spec.name=="Swarmkeeper":
        if lane not in ("close_sustained","ranged_sustained","close_burst","ranged_burst"):
            if lane is None:raise ValueError("Swarmkeeper terrain needs the actual lane")
        else:
            p=SPIKE[lane.split("_")[0]][idx]
            state=_cross(state,[(EMPTY,1-p),({"spike_path"},p)])
    result=defaultdict(float)
    for scope,p in state:result[frozenset(scope)&wanted]+=p
    if abs(fsum(result.values())-1)>1e-12:raise ValueError(("area conditions",owner,variant))
    return dict(result)


def no_deployment_scope(scope):
    # A map and the character's chosen spell survive. A previously summoned
    # mount, including its own separately funded buff, is removed.
    return (scope & CONDITIONS)-MOUNTS


def probability_records():
    """Document denominators: in particular a pursuit is conditional on staying."""
    rows=(
        ("pack_peer","已选协同战斗风格且有合格邻敌盟友","同一位盟友本身也选此风格，3/13有本职风格的职业乘以约一成相应选法",( .01,.025,.05)),
        ("ring_edge","能使用闪电之环","单侧或双敌共有可重复的边界",EDGE),
        ("ring_pair","能使用闪电之环","双敌共边，属于所有可重复边界的一部分",PAIR),
        ("ring_hold","指定目标在施法者之后行动","该敌每个计入的回合在环内结束",HOLD),
        ("ring_chase","已属于敌方留下情形","撤出后该敌实际追入，且仍留下",CHASE_GIVEN_HOLD),
        ("ring_arcanum","15级起魔契师","唯一八环秘奥选闪电之环",ARCANUM),
        ("ring_other_arcanum","15级起魔契师","唯一八环秘奥选其他法术",tuple(1-p for p in ARCANUM)),
        ("ring_mastery","17级起奥秘领域牧师","八环法师法术选闪电之环",MASTERY),
        ("ring_other_mastery","17级起奥秘领域牧师","八环法师法术选其他法术",tuple(1-p for p in MASTERY)),
        ("spike_path","5级起集群守卫的近距单体","地表及目标位置允许十五尺真实强迫移动",SPIKE["close"]),
        ("spike_path","5级起集群守卫的远程单体","地表及目标位置允许十五尺真实强迫移动",SPIKE["ranged"]),
        ("ring_siberys","另列艾伯伦史诗恩惠的实名配置","通用模型未给该战役及恩惠任何机会",(0.,0.,0.)),
        ("ring_steed","法师，已具备相应开放边界","书中有法术 × 11分钟准备且1小时内到场 × 另容纳大型坐骑",tuple(a*b*c for a,b,c in zip(STEED_LEARNED["Wizard"],STEED_TIME,STEED_SPACE))),
        ("ring_steed","吟游诗人，已具备相应开放边界","已选魔法奥秘 × 11分钟准备且1小时内到场 × 另容纳大型坐骑",tuple(a*b*c for a,b,c in zip(STEED_LEARNED["Bard"],STEED_TIME,STEED_SPACE))),
        ("ring_steed_longstrider","已经就位的本职幻影驹","另准备大步奔行，付款一环及战前动作",LONGSTRIDER),
    )
    out=[(code,CONDITION_NAMES[code],owner,denominator,*prior) for code,owner,denominator,prior in rows]
    from .cleave import geometry,weapon_shares,RANGE_FLAGS,WEAPON_FLAGS
    views=("scarce","base","rich")
    for i,code in enumerate(RANGE_FLAGS):
        out.append((code,CONDITION_NAMES[code],"近距双目标","四种阵形、两目标间距及触及范围",*(geometry(v)[i] for v in views)))
    for cls in ("Barbarian","Fighter","Paladin","Ranger","Warlock"):
        for i,code in enumerate(WEAPON_FLAGS):
            out.append((code,CONDITION_NAMES[code],cls+"常规卡","事先训练并携带此种武器；圣武士限重武，刃契另占一般专长",
                        *(weapon_shares(cls,11,None,"ordinary",v)[i] for v in views)))
    return out
