"""Distinguish printed access, the selected elective, and paid cross-list alternatives."""
from collections import defaultdict
from library import HERE, catalogue, read, write
from character_spells import spell_shelf
from characters import mode_parts
from casting_book import slots, grant_rows
from barbs_profiles import SPELL

THIRD={"Fighter/Eldritch Knight/XPHB","Rogue/Arcane Trickster/XPHB","Monk/Warrior of the Mystic Arts/AU"}
ORDER="Magus/Arcane Order/Magus2024"


def run():
    subjects=catalogue()[0]
    scored={r["身份"] for r in read(HERE/"scores.csv")}
    actual=defaultdict(list)
    for r in read(HERE/"barbs-access.csv.gz"):
        actual[r["身份"],int(r["等级"])].append(r)
    out=[]
    for k in sorted(scored):
        original=k.removesuffix(" [关联出版物]");related=original!=k
        s=subjects[original]
        for lv in range(1,s.limit+1):
            native=[];extra=[];rites=[]
            for mode in mode_parts(s,lv):
                if not any(slots(original,lv,mode)):continue
                if s.cls in {"Bard","Sorcerer","Wizard"} or original in THIRD and lv>=3 or SPELL in spell_shelf(original,mode,related):
                    native.append(mode or "基本")
            if original==ORDER and lv>=7:extra.append("Occult Savant，占两项之一")
            for gl,typ,n in grant_rows(original):
                if n==SPELL and gl<=lv:extra.append(f"{typ}（{gl}级）")
            if k.startswith("Artificer/Maverick/") and lv>=3:
                extra.append("Breakthrough Spells；先选含本术的突破法表、再支付准备名额")
            if s.source=="UA2021MagesOfStrixhaven" and "Silverquill" in s.name:
                rites.append("银毫UA的同名子职反应另计")
            if s.cls=="Blood Hunter" and s.branch:
                rites.append("渎魂宗主继承魔契师表")
            a=actual[k,lv];lo=min((float(r["已备下界"]) for r in a),default=0.)
            hi=max((float(r["已备上界"]) for r in a),default=0.)
            gifts=max((float(r["免费上界"]) for r in a),default=0.)
            if hi and not native and not extra:raise ValueError(("已备但没有登记合法来源",k,lv))
            offer="法术学徒（法师）或斯翠海文学徒需支付真实背景/起源选择" if "Sidekick" not in s.cls else "按协力者实际模板，不发放通用背景"
            if any(any(slots(original,lv,m)) for m in mode_parts(s,lv)):
                offer+=" / 银毫学生可把银光加入本职法表 / 附法法杖须用施法者同调位、持用手和真实充能"
            if lv>=4:offer+=" / 若有可用4级通用位，可选择妖精触碰"
            if lv>=19 and any(any(slots(original,lv,m)) for m in mode_parts(s,lv)):
                offer+=" / 满足法术施放特性时可测学派宗师招牌奥秘"
                offer+=(" / 选附魔常式可付19级恩惠" if native else " / 另有银毫学生背景扩表才可能满足附魔常式的本职法表条件")
            out.append((k,s.cls,s.name,s.source,s.group,lv," / ".join(sorted(set(native))),
                        " / ".join(sorted(set(extra))),lo,hi,gifts,offer," / ".join(rites)))
    write("barbs-eligibility.csv.gz",["身份","本职","名称","来源","范围","等级","普通法表与法系","其他具名资格","原卡准备份额下界",
             "原卡准备份额上界","原卡免槽份额上界","另付选择的资格条件","区分"],out)
    print("实查",len(scored),"身份",len(out),"级；法表资格或具名选择",sum(bool(r[6] or r[7]) for r in out))


if __name__=="__main__":run()
