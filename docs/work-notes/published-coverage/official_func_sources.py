"""Publish spell-source, actual prepared-card and scenario-admission receipts."""
from collections import Counter,defaultdict
import gzip,json,sys
from pathlib import Path
from official_func_controls import HERE,ROOT,source,export
from dpr.resource_matrix.model import spell_data

CACHE=ROOT/"tmp/published-coverage/official"
def mechanisms():
    result={}
    def add(names,kind,why):
        for n in names.split("|"):result[n]=kind,why
    add("Holy Nova","群疗与伤害同动作","自身30尺，每个真实伤者封顶。赎罪上轮名单与当轮屏障分别结算。")
    add("Prayer of Mending","护持","预付主动作；受伤时触发，跳到30尺内另一位，三环至多五次。")
    add("Astral Flood","近距范围、控制","30尺锥；仅失败者承受相应附带效果。中心伤害与分组场测共享入场条件。")
    add("Buzzing Bee|Insidious Rhythm","破坏专注","已预置时再攻击专注者；后者须先失败感知豁免。两者均占专注。")
    add("Conjure Tools","制造","实际取得一道工艺的工具与熟练。三环提高生产工时效率，须有材料和足够持有时间。")
    add("Feign Interest","场合未命中","中央社交要求取得证言、教导或可兑现承诺。伪装专心本身交付不了这些目标。")
    add("Leomund's Lamentable Belaborment","阻断行动","能共语、达智力要求且无魅惑免疫的争辩对象，后续仍逐回合过豁免。")
    add("Pinky Swear","限定交涉","只约束施术者自己的承诺。现场线索与第三方身份核验仍需另行取得。")
    add("Quick Clothier","限定道具","可变化无人穿戴的非魔法衣服。衣服不发放正式身份或密探口令。")
    add("Searing Orb|Spray of Cards","伤害与失明","分别经过印刷射程、命中与范围豁免；失明仍允许放弃视线要求之外的动作。")
    add("Sticks to Snakes","部署与伤害","须有可见的合格木件，持续专注并支付附赠命令。DPR 对应日程单独计入。")
    add("Tortoise Shell","静态护持","须触碰并专注，目标原地工作取+3 AC，主动移动后至下回合开始取+1。")
    add("Void Star","伤害与自疗","攻击与目标下回合末的伤害分开。延迟部分实际造成伤害后才触发自疗。")
    add("Air Bubble","水下工作","一个气泡保护一个实际目标，第三环可保护三名。获取呼吸条件与游泳速度分开。")
    add("Create Spelljamming Helm","经营条件","另需原料、椅子、船及可用航程。中央远运题没有发放整套飞船。")
    add("Distort Value","交易条件","改变对物品价值的观感；具体核验要求的是证物或身份。")
    add("Fast Friends","交涉条件","须近距共语类人、感知失败并专注。自愿证言与清醒授权仍需相应角色。")
    add("Gift of Gab","社交纠错","五尺、反应与版权费用，只改动近六秒说过的话。不能抹去物证或替另一人作证。")
    add("Incite Greed|Jim's Glowing Coin","物料与控制","法术的可见道具、贵重成分、魅惑与实际站位均须成立；没有把吸引注意计为统一权限。")
    add("Jim's Magic Missile|Antagonize|Spirit of Death|Frost Fingers","伤害或部署","DPR 分项检查具体攻击、目标行动或召唤条件。控制题另要求阻止指定动作。")
    add("Motivational Speech","预置护持","通常需要一分钟和听得见的合格队员，5名区域内可在临时生命存续时取得感知豁免优势。")
    add("Linked Glyphs","固定部署","需要两端地点、时间、材料、触发条件。现场临时检查目标不能带来一整张已绘制网络。")
    add("Dark Star|Gravity Fissure|Gravity Sinkhole|Magnify Gravity|Pulse Wave|Ravenous Void|Reality Break|Sapping Sting|Tether Essence|Time Ravage","EGW专属","普通法师公共表没有该资格，核查具体学派和印刷扩表；专注、目标与材料各付一次。")
    add("Fortune's Favor|Gift of Alacrity|Immovable Object|Temporal Shunt|Wristpocket","EGW专属","按学派的真实可选法术和书中已取得的条目审查，当前回合或事前施法、材料与反应都占资源。")
    add("Encode Thoughts","背景与取证","须由获准来源取得戏法；思维丝不自动证明其内容真实或具有签发权限。")
    add("Create Magen","长期部署","创生材料、预置时间、生命上限代价、造物存续均需另付。固定现场未设置免费的既有常备军。")
    add("Flock of Familiars","侦察","一分钟施放、专注一小时、全群同一类型。一英里内分头察看，触碰法术每回合仍只送一次。")
    add("Galder's Speedy Courier","远运条件","同位面实名熟人或持有身体样本，指定收件人决定收取。材料需消耗，车船任务也不会变成运人。")
    add("Galder's Tower","经营条件","有足够的建造与准备时间时取得一座临时塔。指定遗物、工具和跨站时限分别核对。")
    add("Gate Seal|Warp Sense","位面条件","关门须一分钟及耗材；感知需三十尺内的真实传送门并另过DC15识钥。不能凭空创造出口。")
    add("Borrowed Knowledge","技能条件","取得一项原先不熟练的技能，需价值25金币的书。法术不能制造工具熟练或专精。")
    add("Kinetic Jaunt|Vortex Warp","机动或救援","前者只加自身速度且需专注；后者传送另一个生物，落点须可见且有支撑。")
    add("Silvery Barbs","反应","在可见60尺内触发，一名合格者支付反应与一环槽。自己施放槽法术的同一回合也受耗槽上限限制。")
    return result

def run():
    notes=mechanisms();spells=spell_data()
    selected=sorted({n for n,(r,_) in spells.items() if r["source"] not in source.PREVIOUS_SOURCES}|{"Holy Nova","Prayer of Mending"})
    assert set(selected)==set(notes),(set(selected)-set(notes),set(notes)-set(selected))
    bit={n:1<<i for i,n in enumerate(selected)}
    def mask(seq):
        value=0
        for s in seq:value|=bit.get(s,0)
        return value
    counts=defaultdict(Counter);first=defaultdict(dict)
    for l in range(1,21):
        raw=json.loads(gzip.decompress((CACHE/f"level-{l}.json.gz").read_bytes()))
        parts=[raw];over=set();meta=CACHE/"dunamancy.json"
        if meta.exists():
            detail=json.loads(meta.read_text("utf-8"));new=CACHE/"schools"/detail["revision"]/f"level-{l}.json.gz"
            if new.exists():
                extra=json.loads(gzip.decompress(new.read_bytes()));parts.append(extra);over=set(detail["keys"])
        for ix,data in enumerate(parts):
          masks=[(mask(p["known"]),mask((*p["flex"],*p["shortBook"],*p["longBook"]))) for p in data["profiles"]]
          for k,windows in data["families"].items():
            if k=="Ref" or (k in over)!=(ix==1):continue
            ids={i for stocks in windows for choices in stocks for alts,w in choices if w>0 for i in alts}
            active=arrange=0
            for i in ids:
                a,b=masks[i];active|=a;arrange|=b
            for n,b in bit.items():
                for code,v in (("常备",active),("换备",arrange)):
                    if v&b:
                        counts[n][code]+=1
                        own=k.split("/")[0];first[n].setdefault(own,l)
    evidence=[]
    for n in selected:
        r,owners=spells[n];tag,why=notes[n]
        evidence.append([r["source"],n,r["level"]," / ".join(sorted(owners)),tag,why,counts[n]["常备"],counts[n]["换备"],
                         " / ".join(f"{k} L{v}" for k,v in sorted(first[n].items()))])
    export("official-spell-scope.csv","来源 法术 环级 原生法表 岗位或专门条件 规则与机会成本 至少一张常备卡的身份等级数 至少一张可换备卡的身份等级数 实际入卡的本职与最早等级".split(),evidence)
if __name__=="__main__":run()
