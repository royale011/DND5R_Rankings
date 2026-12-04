"""Review every granted source feature; separate numerical delivery from other explicit outcomes."""
import ast
from collections import defaultdict,Counter
import csv
from functools import cache
import gzip
from pathlib import Path
import re
from extension_damage_sources import HERE,ROOT,subjects,source_features,hashtext
from official_damage_export import save
from library import plain


PATHS=("extension_damage_weapons.py","extension_damage_features.py","extension_damage_contracts.py","extension_damage_companions.py",
       "extension_damage_spells.py","extension_damage_projects.py","extension_damage_buffs.py","extension_damage_tactics.py",
       "extension_damage_magic.py","extension_damage_gear.py","extension_damage_sources.py","extension_damage_branches.py",
       "extension_damage_conditions.py","extension_damage_late.py","extension_damage_finish.py","extension_damage_diseases.py",
       "extension_damage_maneuvers.py","extension_damage_warlord.py")

@cache
def implementations():
    strings=defaultdict(set)
    for name in PATHS:
        tree=ast.parse((HERE/name).read_text("utf8"))
        for node in ast.walk(tree):
            if isinstance(node,ast.Constant) and isinstance(node.value,str) and 1<len(node.value)<90:strings[node.value].add(name)
    return strings

GENERAL={"Extra Attack","Ability Score Improvement","Epic Boon","Virtue","Weapon Mastery","Fighting Style",
         "Spellcasting","Pact Magic","Apothecary Magic","Cantrips","Fisticuffs","Fighting Style Options",
         "Greater Formula (6th)","Greater Formula (7th)","Greater Formula (8th)","Greater Formula (9th)",
         "Additional Greater Formula (6th)","Additional Greater Formula (7th)","Sidekick Class","Psionics","Using a Discipline",
         "Psionic Disciplines and Talents","Bonus Disciplines","Psionic Discipline","Psionic Discipline Options","Psionic Power",
         "Psionic Reserves","Psionic Restoration","Magical Recovery","Sigil Surge","Ancient Awakening","Peak Physical Condition","Archmagus"}
ALIASES={
    "Crimson Rite":"extension_damage_weapons.native_mods / ordinary_rows","Rite Focus":"extension_damage_contracts.blood / parity_profiles.profile",
    "Sanguine Mastery":"extension_damage_kernel extHemoMaster","Mutagens":"extension_damage_contracts.blood，实际药剂机会 ext_mutagen",
    "Interdiction":"extension_damage_weapons.ordinary_rows，Baleful Interdict限30尺、每回合敷印与焚印",
    "Expert Strike":"extension_damage_sources.physical_weapon，实际命中与伤害加智力","Grave Strike":"extension_damage_kernel extGrave，受敌类及传奇抗性限制",
    "Sword and Sorcery":"extension_damage_features.weapons_with_features / extension_damage_magic.magus",
    "Arcane Vortex":"extension_damage_features.direct（source-effects印刷的6d8范围、力量豁免、长休限制）",
    "Martial Role":"characters.cards / characters.weapon_sheet，攻击者与守护者各用真实底稿",
    "Greater Favored Enemy":"extension_damage_weapons.native_mods / extCreatureChance",
    "Sneak Attack":"extension_damage_weapons.native_mods / extension_damage_tactics.wilderness；按该职业取得途径及资格",
    "Leadership Dice":"extension_damage_tactics.warlord，逐级骰面、池、每回合上限与真实盟友攻击",
    "Rapid Evolution":"18级同一传病法术可给一名患者同时加两种已学症状，病原学派的 Dystrophy／Lesions 见 extension_damage_diseases。",
    "Tamer:Psychic Bond":"extension_damage_companions.companion_turn / extension_damage_buffs.spells_on_pet，实际容器、可用同伴与命令",
}
FUNCTIONAL={
    "Inspiring Help":"队友选将同一骰加在检定、命中或伤害上；援助的价值记团队支援，协力者本人6级附伤已在DPR登记。",
    "Deal with the Devil":"可换隐形、易容或迷踪步的日常选择，进入隐匿、机动与准备广度。",
    "Hound's Best Friend":"保全真实猎犬与命令可及性；猎犬自己的撕咬和反应已逐动作计算。",
    "Meat Shield":"反应改变受击者或承伤，进入防御、保护和解除压力。",
    "Rite of Return":"印记未释放时才取回原位；已经用该术造成的伤害不能再退款。",
    "Heightened Telekinesis":"付四枚灵能骰换短期免专注的心灵遥控及体型放宽，主测控场。",
    "Teleportation":"受益为付费或免槽位移，没有直接伤害包。",
    "Bloody Victory":"在足以归因的击倒之后回收战吼。范围治疗与下一遭遇接力另计。",
    "Enchanter's Shroud":"先攻授予一名盟友短期隐形，按支援与进场评价。",
    "Grand Decree":"免消耗多目标命令，按控制题测试。",
    "Instinctive Flinch":"敌人成功豁免后下一击劣势，进入防御与限制。",
    "Invincible Legion":"给盟友免于倒地，进入保全。",
    "Shroud of Nature":"真实遮蔽后可用反应躲藏，进入隐匿与掩护。",
    "Supernatural Dread":"领袖骰施加恐惧，进入控制与资源竞争。",
    "Warcry":"以一个攻击动作或一击换临时HP，附赠可补一击。本人的单体基线保留原攻击与附赠，额外成果主要是临时HP。",
    "Counter-Mage":"压制目标施法防具及反应防御；普通High AC未附送护盾术，具名魔法防护敌手另作针对性评价。",
    "Gut Shot":"暴击后给减速与攻击劣势，移除占反应方真实攻击次数。",
    "Risky Business":"主动使一次攻击劣势并回收一枚Risk；是同一资源池续航选择，避免额外虚构弹药与攻击。",
    "Sharpshooter's Stance":"卧倒时维持射击、节省起身移动，进入站位与射击可及性。",
    "Brand of Tethering":"妨碍逃逸与跨位面。普通命中已在血术与烙印路线。",
    "Let's Make a Deal":"交易与角色意愿决定，常态伤害题不预设敌人接受不利条款。",
    "Master of Disguise":"渗透、隐匿和欺骗。",
    "Aura of Valour":"豁免与团队防护。",
    "Shadow-Lore":"环境、先知与识破能力；本职暗处攻击条件另核。",
    "Magical Aegis":"守护与实际免槽反制。",
    "Adaptive Genetics":"倒地时保命转化，另扣位；伤害测试不主动让部署死亡再免费倒带。",
    "Elemental Adjustment":"改变伤害类型以对付具体抗免敌人；标准范围骰式不重复追加伤害。",
    "Empowered Healing":"治疗题。","Negation":"防护与解除题。",
    "Pernicious Pathogens":"强化疾病抵抗移除的难度，进入反制与久期。",
    "Precise Application":"免误伤、允许在混战投放。标准范围题已规定敌人数，友军安全属于可投放条件。",
    "Self-Diagnosis":"医疗、恢复与状态处理。",
    "Command the Beast":"支配符合类型的野兽。有合法野兽才有动作，不能平白增加己方一个怪物。",
    "Domineering Control":"豁免、智能上限、眩晕、魅惑、恐惧属控制和交互。",
    "Force of Will":"强制结果与交互。","Hidden in Plain Sight":"隐蔽与身份掩护。",
    "Kindred Biology":"生理、抗免、觅食限制与自愈。","Magnum Opus":"两项高阶选择。Flicker耗3血点与附赠，给优势、机动及AC，与同回合附赠开启可多打一击的Beast相冲；其余属情报与操控。",
    "Mass Manipulation":"群体交互及魅惑。","Protean Rewards":"减伤或非专注气化，非新增攻击动作。",
    "Voice of Authority":"言语、操控和服从情境。",
    "Modular Upgrades I":"休息时实换同伴形态或模块，固定卡同一时点只用当前已配方案。",
    "Feral Senses":"无视特定隐匿和不可见造成的难度，标准可见目标的命中基线已给定。",
}
PASSIVE={"heal","reduce","rescue","ac","armor","armorFormula","resist","immune","saveAdv","saveMod","language","trained","expert","skillDie",
         "skillFloor","skillAdv","skillMod","skillReplace","trainedOrExpert","initiative","speed","move","terrain","hpLevel","reveal","task",
         "reduceAttack","skillDisadv","evasion","temp","ward","counter","redirect","attackDisadv","saveTraining"}
DPR=re.compile(r"""(?:deal(?:s|ing)?|takes?|inflict(?:s)?|roll) (?:.{0,35})(?:extra|additional|\d+d\d+|weapon.s damage|maximum damage)|(?:make|making|made|gain|reroll) (?:.{0,30})(?:additional |one |a |two |three |four )?(?:weapon |melee |ranged |unarmed )?attacks?\b|extra damage|damage rolls?|to 0 hit points|spell slot|cast (?:a|an|the) .{0,40}spell|advantage on .{0,15}attack rolls?|hit .{0,50}critical""",re.I)
def report():
    rows=[];pending=[]
    raw=defaultdict(set)
    with gzip.open(HERE/"source-effects.csv.gz","rt",encoding="utf-8-sig",newline="") as fp:
        for r in csv.DictReader(fp):raw[r["身份"],r["原名"]].add(r["操作"])
    for key,s in subjects().items():
        for level,f in s.features:
            name=f["name"];body=plain(f.get("entries",[]));ops=raw[key,name]
            if name in implementations():
                decision="显式数值或资格实现";where=", ".join(sorted(implementations()[name]))
            elif name in ALIASES or s.cls+":"+name in ALIASES:
                decision="由同源底盘、血统或动作执行";where=ALIASES.get(name,ALIASES.get(s.cls+":"+name))
            elif name in FUNCTIONAL:
                decision="条件、功能或资源续航另计";where=FUNCTIONAL[name]
            elif name in GENERAL or "feature" in name.lower() and ("subclass" in name.lower() or name.lower().endswith(" feature")):
                decision="成长表、已付选择或子职承接";where="extension_damage_sources.py / characters.py"
            elif ops and ops<=PASSIVE:
                decision="以功能试题测算";where=" / ".join(sorted(ops))
            elif not DPR.search(body):
                decision="未发现直接伤害、攻次或施法发动条款";where=""
            else:
                decision="核对具名条款";where=" / ".join(sorted(ops));pending.append((key,level,name,body))
            rows.append((key,s.cls,s.source,level,name,decision,where,s.path.relative_to(ROOT).as_posix(),hashtext(body)))
    save("extension-damage-rule-inventory.csv.gz",("身份","底盘","版本","取得级","原名","筛查","入口或功能机制","原件","原条款SHA256"),rows)
    print(Counter(r[5] for r in rows))
    local=ROOT/"tmp/extension-damage/source-review";local.mkdir(exist_ok=True,parents=True)
    for cls in {s.cls for s in subjects().values()}:
        group=[x for x in pending if subjects()[x[0]].cls==cls]
        (local/(cls+"-unresolved.txt")).write_text("\n".join(f"{k} {lv} {n}\n{t}" for k,lv,n,t in group),"utf8")
    return pending
if __name__=="__main__":
    for cls,n in Counter(subjects()[k].cls for k,_,_,_ in report()).most_common():print(cls,n)
