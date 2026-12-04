"""将每阶的独立工作、数值边界与原章定位放到同一页。"""
import json
from reference import HERE,SITES,CIVIL,FIELDS
from present import md

def main():
    cfg=json.loads((HERE/"field-settings.json").read_text("utf8"))
    lines=["# 四阶独立岗位题册","","同一岗位各有两种现场，中央各占一半。威胁可以来自怪物的一次攻击，也可以来自一处场地效果。两者在表内分别列出。参考书给出权限、对象或危险的依据，岗位距离、伤员起始血线、局部窗口和分配权重是项目设定。[取样理由](design.md) · [每级两队原值](functional-fields.csv.gz) · [当阶原始达成与替补差额](functional-tiers.csv)",""]
    for t, pair in enumerate(cfg["threats"],1):
        sites=SITES[t-1]
        lines += [f"## T{t}","","本阶的四个地点为"+"、".join(v[3] for v in sites)+"。[逐章和推荐等级](sites.csv)","",
                  "| 现场 | 具名对手／普通攻击 | 命中与伤害 | 对手先攻 | 对应另一个豁免窗口 |","|---|---|---|---:|---|"]
        for i,q in enumerate(pair):
            n,s,f=q["roll"];dice=f"{n}d{s}+{f}" if f else f"{n}d{s}"
            mag=f"{q['saveDice'][0]}d{q['saveDice'][1]}" if q['saveDice'][0] else "状态豁免"
            lines.append(f"| {'AB'[i]} | {q['name']}／{q['attack']} | +{q['hit']}，{dice} {q['attackType']} | {q['init']:+d} | {q['reason']}，DC {q['dc']} {q['attr'].upper()}，{mag} |")
        distances=[(10,25),(15,45),(25,65),(40,90)][t-1];hp=[(11,18),(28,40),(52,70),(85,137)][t-1]
        lines += ["",f"受护者模型的生命上限分别为 {hp[0]}／{hp[1]} HP，起始距离为 {distances[0]}／{distances[1]} 尺。原版本的五轮四人守点另占总评 2%。","",
                  "| 独立岗位 | 现场 A | 现场 B | 计入全评 |","|---|---|---|---:|"]
        combat=[
          ("三轮内维持现场工作，受场地脉冲；有状态而无伤害骰时用具名攻击","从分散位置保住同一工作，面对可拦截的具名攻击"),
          ("两轮内救醒近处伤员，受救者可在自己回合撤离","远处伤员不能起身前需在射程内恢复或由同伴接应"),
          ("先保住两份分别交接的负载","相隔更远的转交，T3 另结算哨兵及蓝宝石"),
          ("至少两名队员赶在同一敌人之前行动","三人都须抢先，允许范围内的先攻增量"),
          ("至少两人通过该场具名豁免","三人全过，分散后核对覆盖与反应"),
          ("指定的一人过本地关键豁免","在三个实际距离中指定一人，核对反应范围"),
          ("本人约在半血，挨两次具名打击并保留主动作","本人约在四成血，承受两次场地威胁；需要主动作自救只交一半"),
          ("阻止移动目标，地面／封路手段可奏效","敌人原地操作，须让其失去行动，T4 另有一次传奇抗力"),
          ("见到施术时反制。T3 另测安保员使用非魔法设备","解除已有法效；T4 现场为九环禁锢与口令的特例"),
          ("帮盟友打中一记攻击","让标定的队员在另一处通过豁免"),
          ("在截止前到位，保留完成自身工作的机会","同时投送小组；水下、跨楼层限制依阶段适用"),
          ("近距分配三名伤员的真实恢复缺口","相距 45 尺的伤员，同一份治疗池逐次扣除")]
        for i,(field,w) in enumerate(FIELDS):
            a,b=combat[i] if i<12 else CIVIL[t-1][i-12]
            lines.append(f"| {field} | {a} | {b} | {100*w:g}% |")
        lines.append("")
    lines+=["## 伤害窗口","","上述岗位另加 32 个伤害窗口，每阶四个地点各取两种暴露。具体到哪个距离、单体持续、爆发或范围、可以支付哪类资源，在[伤害机会表](damage-opportunities.csv)逐行列出。以这些窗口重取一遍正式物理读数后，按任一地点或整本书留出复核。[数值与来源](damage-fields.csv.gz)"]
    md("tasks.md",lines)
if __name__=="__main__":main()
