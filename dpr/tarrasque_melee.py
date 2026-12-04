"""Level-20 melee against the 2025 Tarrasque, with separate, finite actors."""
import argparse
import csv
from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path
import subprocess

from dpr.resource_matrix.model import OUT
from dpr.resource_matrix.subclasses.deployment_ex import has_trait,monster


NAMES={"fighter":"战士底盘","ek":"奥法骑士","samurai":"武士","echo":"回音骑士（EGW对照）",
       "valor":"勇气炮台（战2／契2／诗16；近战改手）","blade":"剑咏者（FRHoF）"}
TIMING={"contact":"接敌时已专注","gone":"震后无CME，保留攻击动作",
        "reopen":"震后或冷启，主动作重开","none":"未施CME"}
COPY={"":"无","fresh4":"新鲜／普通长柄，四环已预施","spent4":"两次如潮已耗／普通长柄，四环已预施",
      "dry":"两次如潮与四环已耗／普通长柄","bare":"新鲜／无武器，四环已预施",
      "lost":"新鲜／震断唯一四环，普通长柄","reserve":"新鲜／保留四环现开，普通长柄"}


@dataclass(frozen=True)
class Case:
    cls: str
    source: str
    rank: int
    timing: str
    kit: str="ordinary"
    copy: str=""
    sim_boon: bool=False
    # Isolate the established nine-attack benchmark by voluntarily declining
    # Pole Strike. The published equal-budget comparison uses all legal attacks.
    pommel: bool=True


def attack(parts,bonus,*,vorpal=False,ink=False,graze=0,forgo=False):
    return dict(parts=parts,bonus=bonus,vorpal=vorpal,ink=ink,graze=graze,forgo=forgo)


def build(case,*,unit=False,cme=True,same_actions=True):
    cls="ek" if unit else case.cls
    giant=case.kit=="extreme" and not unit
    enchanted=giant
    foresight=giant
    haste=holy=giant
    boon=not unit and cls!="valor" and not case.sim_boon
    if cls=="blade":boon=True
    studied=cls in ("fighter","ek","samurai","echo")
    native_slot=case.rank if case.timing not in ("gone","none") else 0
    if unit:native_slot=4 if case.copy in ("fresh4","spent4","bare","reserve") else 0
    reopen=(case.copy=="reserve" if unit else case.timing=="reopen") and (cme or same_actions)
    r=native_slot if cme else 0
    d8s=max(0,r-2) if r else 0
    surge=(case.copy not in ("spent4","dry") if unit else cls!="blade")
    unarmed=unit and case.copy=="bare"
    sam_spirit=cls=="samurai" and not foresight
    adv=foresight or sam_spirit
    strength=7 if giant else 5
    blade_class=cls in ("valor","blade")
    result=[]

    def hit(style,*,forgo=False):
        true=style=="true"
        off=style=="nick"
        butt=style=="pommel"
        heavy=not blade_class and not unarmed
        vorpal=enchanted and not off and not unarmed
        stat=5 if true else strength
        enhancement=3 if vorpal else 0
        # GWM: on-turn Heavy weapon attacks only as part of the Attack action.
        # The BA opposite end has no proficiency-to-damage bonus.
        flat=stat+enhancement+(6 if heavy and not butt else 0)
        if unarmed:
            parts=[("bludgeoning",[],1+stat)]
        else:
            face=4 if butt else 10 if heavy else 6
            floor=3 if heavy else 1
            typ=("radiant" if true else "bludgeoning" if butt else "vorpal" if vorpal else "slashing")
            parts=[(typ,[(3 if giant else 1,face,floor)],flat)]
        if style=="blade_cantrip":
            parts.append(("thunder",[(3,8,1)],0))
        if true:parts.append(("radiant",[(3,6,1)],0))
        if d8s:parts.append(("cold",[(d8s,8,1)],0))
        if holy and not off:parts.append(("radiant",[(2,8,1)],0))
        graze=0
        if heavy and case.pommel:
            # The old nine-attack calibration also declined the Graze benefit.
            graze=stat if vorpal and not butt else stat//2
        return attack(parts,6+stat+enhancement,vorpal=vorpal,ink=enchanted,
                      graze=graze,forgo=forgo)

    actions=1+int(surge)-int(reopen)
    # A SCAG/TCE Booming Blade melee hit is legal against Reflective Carapace.
    # Its optional movement damage never lands inside this acting turn.
    for i in range(actions):
        if unarmed:result.extend(hit("unarmed") for _ in range(4))
        elif blade_class:
            # Valor's printed fixed spells include True Strike, not Booming Blade.
            result.extend((hit("true" if cls=="valor" else "blade_cantrip"),hit("main")))
            if i==0:result.append(hit("nick"))
        else:
            row=[hit("blade_cantrip" if cls=="ek" and j==0 else "main",
                     forgo=(cls=="samurai" and i==0 and j==0)) for j in range(4)]
            if cls=="samurai" and i==0:row.append(hit("main"))
            if cls=="echo":row.append(hit("main"))
            result.extend(row)
    if haste:result.append(hit("main"))
    if blade_class:
        # A BA can follow an action-casting-time spell. When only the setup
        # spell was cast this still works, but the Light/Nick attack required a
        # genuine Attack action. Haste receives one literal weapon attack only.
        if actions or reopen:result.append(hit("main"))
    elif (actions or haste) and not unarmed and case.pommel and not sam_spirit:
        result.append(hit("pommel"))
    return dict(attacks=result,ink=enchanted,boon=boon,studied=studied,adv=adv)


def cases():
    rows=[]
    for kit in ("ordinary","extreme"):
        for cls in ("fighter","ek","samurai","echo","valor","blade"):
            native={"ek":4,"valor":8,"blade":9}.get(cls,0)
            if not native:
                rows.append(Case(cls,"无本职CME",0,"none",kit))
            else:
                rows.extend(Case(cls,"本职位",native,t,kit) for t in ("contact","none","reopen"))
                rows.append(Case(cls,"本职最高位已花且震断",0,"gone",kit))
                if cls in ("valor","blade"):
                    rows.append(Case(cls,"前次已用最高位，改用下一环",native-1,"reopen",kit))
            if kit=="extreme":
                rows.extend(Case(cls,"八环魔咒武器",8,t,kit) for t in ("contact","gone","reopen"))
    for kit in ("ordinary","extreme"):
        for body_rank,source in ([(4,"本职四环")] if kit=="ordinary" else [(4,"本职四环"),(8,"仅本体八环插件")]):
            for cp in ("","fresh4","spent4","dry","bare","lost"):
                rows.append(Case("ek",source,body_rank,"contact",kit,cp,True))
            rows.append(Case("ek",source,0,"gone",kit,"lost",True))
            rows.append(Case("ek",source,body_rank,"reopen",kit,"reserve",True))
    rows.append(Case("fighter","旧九击证书／八环插件",8,"contact","extreme",pommel=False))
    return rows


def solve(scenarios):
    m=monster("Tarrasque")
    if m["source"]!="XMM" or not has_trait(m,"Reflective Carapace") or not any(
        a["name"]=="World-Shaking Movement" for a in m.get("legendary",())):
        raise ValueError("named monster version changed")
    def joint(c,enabled,same):
        return dict(own=build(c,cme=enabled,same_actions=same),
                    unit=build(c,unit=True,cme=enabled,same_actions=same) if c.copy else None)
    jobs=[joint(c,enabled,same) for c in scenarios for enabled,same in ((True,True),(False,True),(False,False))]
    args=dict(ac=m["ac"][0],hp=m["hp"]["average"],immune=m["immune"],resist=m["resist"],cases=jobs)
    run=subprocess.run(["node",str(Path(__file__).with_name("tarrasque_melee_exact.mjs"))],
                       input=json.dumps(args,separators=(",",":")),encoding="utf8",capture_output=True,check=True)
    data=json.loads(run.stdout)
    return [(c,*data[3*i:3*i+3]) for i,c in enumerate(scenarios)]


def initiative_probability(bonus,monster_bonus=18,advantage=False):
    """No alerted allies, identical ties share 50:50. This is a timing example."""
    weights=[(d,(2*d-1)/400 if advantage else .05) for d in range(1,21)]
    return sum(p/20*((d+bonus>e+monster_bonus)+.5*(d+bonus==e+monster_bonus))
               for d,p in weights for e in range(1,21))


def scene_note(c):
    remarks=[]
    if c.timing=="reopen":
        if "插件" in c.source:
            remarks.append("插件有剩余充能，正常魔法动作重开；动作如潮仅用于攻击")
        elif "下一环" in c.source:
            remarks.append("最高环位已经用掉；改用尚余的下一环位")
        else:
            remarks.append("本职所列环位尚未支出才可开；不生成第二枚唯一最高位")
    if c.timing=="gone":remarks.append("集中已断，本体本轮直接攻击")
    if c.copy=="reserve":remarks.append("副本自己保留了四环位，本轮先施法")
    if c.copy in ("spent4","dry"):remarks.append("副本两次如潮均已用尽，无法通过休息恢复")
    if c.kit=="extreme":
        remarks.append("支援者位于震波外；本体未被束缚，能在本回合接近；两位支援者的专注分别保持")
    return "。".join(remarks)


@lru_cache(maxsize=1)
def _certificates():
    subject={"fighter":"Fighter","ek":"EldritchKnight","samurai":"Fighter/Samurai/XGE",
             "echo":"Fighter/Echo Knight/EGW","valor":"ValorTurret"}
    selected=[
        ("base-8",Case("fighter","八环插件",8,"contact","extreme")),
        ("ek-8",Case("ek","八环插件",8,"contact","extreme")),
        ("samurai-8",Case("samurai","八环插件",8,"contact","extreme")),
        ("echo-8",Case("echo","八环插件",8,"contact","extreme")),
        ("ek-sim-4-4",Case("ek","本职四环",4,"contact","extreme","fresh4",True)),
        ("ek-sim-8-4",Case("ek","仅本体八环插件",8,"contact","extreme","fresh4",True)),
        ("ek-spent-4-4",Case("ek","本职四环",4,"contact","extreme","spent4",True)),
        ("ek-after-shock",Case("ek","八环插件",8,"reopen","extreme")),
        ("valor-8",Case("valor","本职八环",8,"contact","extreme")),
    ]
    rows=[]
    for (key,_),(c,a,_,_) in zip(selected,solve([case for _,case in selected])):
        gear=("斩首弯刀、血怒刺青；副手普通弯刀；第3同调位预留"
              if c.cls=="valor" else "斩首长柄刀、血怒刺青；第3位为魔咒武器插件或预留")
        load=gear+"；巨化药水、预见术、加速术及神圣武器只给本体；"+c.source+"；"+TIMING[c.timing]
        if c.copy:load+="；拟像"+COPY[c.copy]+"，替换战斗英武恩惠"
        note=("巨型本体已在可触及位置；强酸／寒冷／闪电CME选寒冷。DM判体型过大，斩首自然20只加30。"
              "未给队友独立攻击计分。"+("两名施法者均在自己15尺发散内命中；副本无魔装、药水或队友强化。"
              if c.copy else ""))+scene_note(c)
        rows.append(dict(subject=subject[c.cls],task="单回合击杀超预算满血目标",
                         loadout=load,prob=a["kill"],raw=a["raw"],effective=a["cap"],note=note,
                         owner_effective=a["ownCap"],unit_effective=a["unitCap"],
                         evidence_id="tarrasque-melee-20-"+key))
    return tuple(rows)


def ex_witnesses():
    """Single-turn named evidence; inclusion alone does not award a tier EX."""
    return tuple(dict(row) for row in _certificates())


def export(path):
    data=solve(cases())
    with path.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow(["身份","资源","CME来源","来源／原先环阶","实案本体有效CME环阶","时点","恩惠","拟像状态","本体攻击次数","拟像攻击次数",
                    "本体平均命中","本体平均重击","拟像平均命中","拟像平均重击","无CME同动作原始HP","无CME同动作有效HP",
                    "无CME同动作击杀概率","无CME保留攻击原始HP","无CME保留攻击有效HP","无CME保留攻击击杀概率",
                    "有CME实案原始HP","有CME实案有效HP","同动作CME原始增量HP","同动作CME有效增量HP",
                    "计启动机会后原始净增HP","计启动机会后有效净增HP","本体原始HP","本体单独有效HP",
                    "拟像原始HP","拟像在同一剩余血池有效净增HP","本体单独击杀概率","本体及拟像击杀概率","具名状态","资源与时点约束"])
        for c,a,b,best in data:
            active_rank=c.rank if c.timing in ("contact","reopen") else 0
            w.writerow([NAMES[c.cls],"极限同预算" if c.kit=="extreme" else "常规武器／独立",c.source,c.rank,active_rank,TIMING[c.timing],
                        "幻术学派宗师" if c.sim_boon else "无史诗恩惠" if c.cls=="valor" else "战斗英武",
                        COPY[c.copy],len(build(c)["attacks"]),len(build(c,unit=True)["attacks"]) if c.copy else 0,
                        a["ownHits"],a["ownCrit"],a["unitHits"],a["unitCrit"],b["raw"],b["cap"],b["kill"],
                        best["raw"],best["cap"],best["kill"],a["raw"],a["cap"],a["raw"]-b["raw"],a["cap"]-b["cap"],
                        a["raw"]-best["raw"],a["cap"]-best["cap"],a["ownRaw"],a["ownCap"],a["unitRaw"],a["unitCap"],
                        a["ownKill"],a["kill"],"条件EX" if a["kill"]>=.5 else "未达50%",scene_note(c)])
    return data


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=OUT/"official"/"tarrasque-melee.csv")
    opt=parser.parse_args()
    rows=export(opt.out)
    print(f"{len(rows)} named melee scenarios -> {opt.out}")
