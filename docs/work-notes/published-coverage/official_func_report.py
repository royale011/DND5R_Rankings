"""Summarize source- and roster-matched changes after the official batch."""
from collections import Counter
from statistics import mean
from official_func_summary import HERE,SORROW,rows

def run():
    scores={(r["身份"],int(r["Tier"])):r for r in rows(HERE/"official-functional.csv")}
    diff={(r["身份"],int(r["Tier"])):r for r in rows(HERE/"official-functional-changes.csv")}
    nova={(r["身份"],int(r["Tier"])):r for r in rows(HERE/"nova-impact.csv")}
    total_path=HERE/"official-totals.csv"
    full={(r["身份"],int(r["Tier"])):r for r in rows(total_path)} if total_path.exists() else {}
    impact=HERE/"nova-grade-impact.csv"
    single={(r["身份"],int(r["Tier"])):r for r in rows(impact)} if impact.exists() else {}
    def number(k,t,key):
        return mean(float(scores[k,t][key+shell+"贡献pp"]) for shell in ("混合","诗人"))
    def subtotal(k,t):return mean(float(scores[k,t]["九成"+shell+"净增pp"]) for shell in ("混合","诗人"))
    def grade(k,t):
        if not full:return ""
        r=full[k,t];return r["档位"]+" ("+r["综合定档分"]+")"
    lines=["# 官方职业的功能变化与来源核验","","本批核算 13 个本职、135 个现行第一方子职和 3 个 EGW 对照子职，覆盖 604 个职业阶段。旧天界宗主的记录已接到新版，哀恸骑士首次成为独立身份。表中的席位净增以百分点计，两支队伍各占一半。五个冒险日占全评 50%，17 项岗位占 22%，其余独立功能题占 18%。十个伤害百分点按各级六项分别接入。四阶均沿用原换算系数。[各身份九成净增](official-functional.csv) · [与旧版同口径对照](official-functional-changes.csv) · [验证清单](official-functional-validation.json)","","## 牧师和神圣新星","",
    "「新星净贡献」来自同配置撤去该法术并把预先占用的普通备法还给放逐术，然后重新选择策略。除五日与岗位外，还计入四人守闸及三批伤员的独立面板。采用率是本席在完整确认冒险日中实际至少施放一次的比例，含始终没有合法施法机会的样本。整批较旧变化还包含戒律特性、其他法术和组队参照变化。[逐项反事实](nova-impact.csv) · [法术与赎罪判例](official_function_notes.md)","",
    "| 身份 | Tier | 本批九成席位净增 pp | 较旧同口径 pp | 五日实际采用 | 新星九成净贡献 pp |"+(" 有新星 → 关闭后的完整档 |" if single else " 本批综合分档 |" if full else ""),
    "|---|---:|---:|---:|---:|---:|"+("---|" if full or single else "")]
    for k,shown in (("Cleric","牧师"),("Cleric/Discipline Domain/WoW","戒律"),("Cleric/Life Domain/XPHB","生命"),("Cleric/Grave Domain/RHW","坟墓")):
        for t in range(1,5):
            a=diff[k,t];b=nova[k,t]
            pair=single.get((k,t),{})
            finish=(f" {pair['有新星档']} ({pair['有新星分']}) → {pair['关闭新星档']} ({pair['关闭新星还原备法分']}) |" if pair else f" {grade(k,t)} |" if full else "")
            lines.append(f"| {shown} | T{t} | {subtotal(k,t):.3f} | {float(a['两队平均差pp']):+.3f} | {float(b['五日曾施法百分比']):.2f}% | {float(b['功能九成均效pp']):+.3f} |"+finish)
    if single:
        nchanged=sum(v["单独新星是否改变字母"]=="True" for v in single.values())
        lines+=["",f"连同吟游诗人，五个身份共有 {len(single)} 个阶段对照。撤去新星后有 {nchanged} 项跨档。各分数均已重新核对高档资格及同级十三个本职的可替代性。[五席与两种备法的完整分档](nova-grade-impact.csv) · [逐级伤害配对](nova-physical-pairs.csv.gz)"]
    lines+=["","## 哀恸骑士","","按阶段比较同批的战士底盘与哀恸骑士，每次武器命中之后才支付哀伤骰。情绪读取只在能交付所需情报时生效。十级以后，失能路线仍须同时具备命中与失败豁免，十八级的反应免伤以如潮已发动为前提。[本地中文原文](<../../../DND5e_chm/其他/beyond drops/26.10/战士-哀恸骑士.htm>)","","| Tier | 战士九成净增 | 哀恸骑士九成净增 | 五日差 | 岗位差 | 控制题差 |"+(" 哀恸骑士完整分档 |" if full else ""),"|---:|---:|---:|---:|---:|---:|"+("---|" if full else "")]
    for t in range(1,5):
        delta=[number(SORROW,t,n)-number("Fighter",t,n) for n in ("五日","十七岗位","控制题")]
        lines.append(f"| T{t} | {subtotal('Fighter',t):.3f} | {subtotal(SORROW,t):.3f} | "+" | ".join(f"{x:+.3f}" for x in delta)+" |"+(f" {grade(SORROW,t)} |" if full else ""))
    lines+=["","## 荒洲两校","","模型逐级记录学派实际学入与放弃的法术。强制位移、先攻与跳过本次行动分别计入相应任务。下表保留同时失去的备法和受到的物料、射程及反应限制。[学派选法账](official-dunamancy-book.csv)","","| 学派 | T1 九成净增 | T2 九成净增 | T3 九成净增 | T4 九成净增 |","|---|---:|---:|---:|---:|"]
    for k,shown in (("Wizard/Chronurgy Magic/EGW","时间"),("Wizard/Graviturgy Magic/EGW","重力")):
        lines.append("| "+shown+" | "+" | ".join(f"{subtotal(k,t):.3f} ({float(diff[k,t]['两队平均差pp']):+.3f})" for t in range(1,5))+" |")
    lines+=["","括号为较同一学派旧版九成席位净增的变化。不同试题中的同一种资源各自从固定卡与实际库存付费。[五日逐级实测](official-days.csv.gz) · [17 项岗位的两批结果](official-fields.csv.gz) · [控制题贡献](official-control-contributions.csv.gz)"]
    lines += ["", "十一项受控能力另列本席、普通替补与固定诗人的实际完成率。每阶内各等级等权，四道题依次占 40%、25%、20%、15%。这三列保留 0 至 1 的原始比例，便于把本席能力与替补席带来的净增分别读出。[三席逐项达成率](official-controlled-features.csv.gz) · [十七项实际岗位](official-roles.csv.gz)"]
    fee={(r["身份"],int(r["Tier"])):r for r in rows(HERE/"official-paid-sensitivity.csv")}
    lines+=["","## 战术斗士与妖精契约","",
            "下表给出批准的中心先验相对零份额，在九成功能部分带来的全评净增 pp。每个子职都用真正付过四级位或背景的端点，两支队里的固定参照照常出场。半量、双量与原始两套卡可按身份核查。[费用、技能与装备对照](official-drops-feat-notes.md) · [四种先验](official-paid-sensitivity.csv) · [真实岗位端点](official-paid-field-endpoints.csv.gz)","",
            "| 本职 | 适格份额 | T1 | T2 | T3 | T4 |","|---|---:|---:|---:|---:|---:|"]
    for k,cn,pct in (("Fighter","战士","1/8"),("Rogue","游荡者","1/10"),("Ranger","游侠","1/16"),("Bard","诗人","1/16")):
        lines.append(f"| {cn} | {pct} | "+" | ".join(f"{float(fee[k,t]['中心较零差pp']):+.3f}" for t in range(1,5))+" |")
    if full:
        incumbent=[r for r in full.values() if r["原档位"]];changes=sum(r["原档位"]!=r["档位"] for r in incumbent)
        lines+=["",f"完成伤害合并后，{len(incumbent)} 个可和旧版同身份直接对照的阶段中，{changes} 个改变字母。哀恸骑士的四个首次评分单列。[完整定档](official-totals.csv)"]
    (HERE/"official-functional-outcomes.md").write_text("\n".join(lines)+"\n","utf-8")
if __name__=="__main__":run()
