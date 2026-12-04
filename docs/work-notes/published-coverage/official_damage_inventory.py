"""Index the newly loaded player options and the exact scope of their damage evidence."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from dpr.published_sources import drops
from dpr.resource_matrix.model import spell_data
from official_damage_export import save
OLD={"XPHB","AU","WoW","EFA","FRHoF","TCE","XGE","FTD","PHB"}
RULES={
"Sorrow Knight":("完整六项","绝望打击、可怖面相，逐个实际等级与未选子职战士配对。"),
"Pact Seeker":("取得条件","背景加点限体质、智力、魅力，四种位面契约只选一种。"),
"Bariaur":("条件／控制","攻击动作内至少直线前进十尺后徒手命中才兼取伤害与推撞；没有第二次免费攻击。"),
"Duskling":("功能","休息时固定能力，每次战中切换花附赠；位移、属性检定、临时HP按功能场景。"),
"Pack Fighting":("实际路线","非失能盟友邻敌后的额外伤害，替换本人已有风格。+2还需盟友也持此风格。"),
"Prone Fighting":("条件／防御","本人倒地时改变攻击优势/劣势；无倒地的伤害基准收益为零。"),
"Shifting Combatant":("实际路线","持推动精通武器命中后按体型、站位和每个目标的敏捷豁免结算。"),
"Tactical Combatant":("功能","临时HP与能力检定补骰，不增加命中伤害。"),
"Shadow Trapper":("固定卡与条件配对","战士及圣武士重武的完整成长卡从背景与一般专长出发，计五尺造优、附赠开动。擒抱开始回合的1d4还须真实抓住。"),
"Fey Tormentor":("固定卡与条件配对","按固定背景、专长、诅咒所占附赠与专注测算。降低AC是独立每日附赠，须付真实感知豁免。"),
"Infernal Bulwark":("条件配对","本人先成功豁免后用反应，火伤1d10；护甲与护甲法术另在防御。"),
"Infernal Dragoon":("条件／功能","一次长时魔化武器限非魔法武器，不和原有附魔叠加；另有每日检定与恐慌。"),
"Ysgardian Warrior":("条件／功能","本人刚进入浴血，随后的一次攻击；前提不能由自己的攻击次数代替。"),
"Shadow Weaver":("条件／功能","黑暗术与移动范围占用相应法术位、专注和附赠；看穿黑暗还需独立许可。"),
"Fey Sentinel":("功能","隐形反应要敌人失手，直到本人发动攻击等中止；纠缠与植物滋长计入控制。"),
"Elysium Diplomat":("功能","额外语言／交互与反应撤离。"),
"Fey Pact":("取得条件／功能","语言、自然、法术与社交重掷；进入妖精系后续专长的先决条件。"),
"Infernal Pact":("取得条件／功能","抗性、视力、技能；进入地狱系后续专长的先决条件。"),
"Shadow Pact":("取得条件／功能","微光、视力和实际受疗重掷；进入暗影系后续专长的先决条件。"),
"Upper Planes Pact":("取得条件／功能","宗教、光耀抗性、侦测与上层位面进阶。"),
"Weighted Chain":("实际路线","十尺灵巧重型擦掠；游荡者的力量门槛、偷袭与巨武器大师各自结算。"),
"Bola":("条件／控制","一次投掷攻击、武器伤害基数1、倾覆豁免；下一次远射是否有优势受卧倒方向约束。"),
"Pitchfork":("实际路线","这把简易近战兵器也有十尺触及与推动，允许熟练的游荡者用力量走碰撞路线。"),
"Stormwalker's Cloak":("条件配对","同调、实际受伤、同敌可见且在60尺内，每次花1充与反应。"),
"Alarm Pylon":("功能","选定触发后报警，伤害门槛是输入条件。"),
"Amulet of Retributive Healing":("功能","还给本人的是一次具体治疗量，以充能及缺失HP为界。"),
"Eternal Chalk":("功能","标记路线与信息。"),
"Goggles of Foe-Finding":("条件／功能","同调；远程武器忽略半掩护／四分之三掩护。无掩护的同AC基准没有额外命中。"),
"Silencing Satchel":("功能","魔法动作、充能与对抗豁免，改变施法行动。"),
"Sync Ring":("功能","同调并绑定书本，远程抄记保持非魔法；不能无成本复制卷轴等施法。"),
"Unraveling Cloak":("功能","追踪离开路径及其侦察反制。"),
"Wand of Misdirection":("功能","开误导术花充能；隐形攻击的收益需核对动作、专注及显形。"),
"Climber's Ammunition":("功能","命中表面布绳解决高度，不是命中敌人的第二段伤害。"),
"Salubrious Armor":("功能","实际回复HP后取护甲额外增益，按持续时限复原。"),
}
DIRECT={"Astral Flood","Searing Orb","Sticks to Snakes","Void Star","Jim's Magic Missile","Antagonize",
    "Spirit of Death","Spray of Cards","Frost Fingers","Create Magen","Dark Star","Gravity Fissure","Gravity Sinkhole",
    "Magnify Gravity","Pulse Wave","Ravenous Void","Reality Break","Sapping Sting","Tether Essence","Time Ravage"}
SPELLNOTE={
"Pinky Swear":"破誓者受火焰伤害，不构成对目标的合法常规攻击。",
"Kinetic Jaunt":"停在其他生物所在空间时的力场伤害由施法者承受。",
"Silvery Barbs":"成功检定后的反应重掷；支付法术位的回合不同于其他施法者，另查完整冒险日。",
"Flock of Familiars":"共用动作经济的侦察与传递接触法术；通常魔宠不能攻击，无独立攻击加入DPR。",
"Motivational Speech":"受击后的下一次攻击优势依赖真实受击，临时HP是独立收益。",
"Fortune's Favor":"100 GP珍珠被消耗，持续1小时的单次重掷须预付并受对应战斗选择限制。",
"Gift of Alacrity":"一名获得先攻加值，改变谁能抢在关键目标之前行动，不是一次新伤害。",
"Temporal Shunt":"反应打断他人回合，原行动被排除时另在完整冒险日结算。",
"Immovable Object":"固定物体、承重与作用力，场地和裁定决定实际收益。",
"Air Bubble":"目标的持续呼吸能力。",
"Antagonize":"直接心灵伤害入表。迫使受害者反应攻击另一名敌人还需实际有反应、可触及的第二目标。",
}
def main():
    out=[];d=drops();sps=spell_data()
    for typ in ("subclass","background","race","feat","baseitem","item","magicvariant"):
        for r in d.get(typ,[]):
            name=r["name"];kind,why=RULES[name]
            out.append(("DnDBeyondDrops",typ,name,r.get("page",""),"",kind,why))
    for name,(r,owners) in sorted(sps.items()):
        if r["source"] in OLD:continue
        kind="实际伤害路线" if name in DIRECT else "条件／功能"
        why=SPELLNOTE.get(name,"按有权取得的角色核对印刷伤害、时点与消耗。" if name in DIRECT else "列入合法法表，依照实际效果进入相应功能用例。")
        out.append((r["source"],"spell",name,r.get("page","")," / ".join(sorted(owners)),kind,why))
    save("dpr-source-options.csv",("来源","资源类型","英文身份","页码或发放日期","直接职业表","处理","核查理由"),out)
    print("新法表及Drops非怪物选项",len(out))
if __name__=="__main__":main()

