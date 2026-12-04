"""Named, adversarial EX tests, independent of the six centrally weighted percentages."""
from math import comb
import re
from extension_damage_sources import subjects,cohort
from dpr.resource_matrix.subclasses.deployment_ex import (monster,cr,modifier,has_trait,goristro_two_fights,
                                                        interruption_bound,meteor_clear)
from official_damage_export import save

HEAD=("身份","等级","lane","任务","目标","来源与条件","单场或单回合成功率","两场均成功率","判定","见证")
def tests():
    out=[];src=subjects()
    def note(k,l,lane,task,target,way,p="",p2="",decision="未达条件EX",w=""):
        out.append((k,l,lane,task,target,way,p,p2,decision,w))
    for k,s in src.items():
        if s.name=="High Roller":
            for lv,enemy in ((4,"Frost Giant"),(10,"Marilith"),(16,"Ancient Red Dragon"),(20,"Tarrasque")):
                sample=next(sheet for _,sheet in cohort(k,lv) if sheet.career=="ordinary")
                if not sample.has("Liar's Dice [Maneuver]"):continue
                m=monster(enemy);ac=m["ac"][0];ac=ac["ac"] if isinstance(ac,dict) else ac
                fits=sample.printed_weapons[False];hit=max(.05,min(.95,(21+fits["hit"]-ac)/20))
                count=1 if fits.get("loading") else sample.person.attacks
                p=1-(1-hit)**count
                note(k,lv,"ranged_burst","实际命中后用Risk申报满血敌人的HP",enemy,
                    f"60尺，{fits['name']}，命中+{fits['hit']}，{count}次机会。预先承诺不质疑时命中即可用声明值。",p,
                    decision="指定桌裁下达线" if p>=.5 else "指定桌裁下未达线",
                    w="GM可免费要求公开；该判定没有同级资源门槛，因此独立展示桌裁敏感度。")
                note(k,lv,"ranged_burst","同一声明被当场查验",enemy,"说谎被揭穿后，取得的实际伤害折半，不能兑现声明的任意数字。",0,
                    w="反制不耗动作、法术位或同等级资源。")
        if s.cls=="Monster Hunter" and s.limit==20:
            m=monster("Tarrasque");lr=next(int(re.search(r"(\d+)/Day",t["name"]).group(1)) for t in m["trait"] if t["name"].startswith("Legendary Resistance"))
            # Generously allow six independent eligible attacks and three d20s
            # on every one. This overstates this corpus's ranged build even
            # before the CON save and the genuine chance of bypassing AC 25.
            crit=1-(17/20)**3;bound=sum(comb(6,i)*crit**i*(1-crit)**(6-i) for i in range(lr+1,7))
            note(k,20,"ranged_burst","二十级Grave Strike反复逼传奇抗性","Tarrasque（XMM，697 HP／AC25）",
                 f"豁免DC最高30，体质+{modifier(m,'con')}，真实传奇抗性{lr}次。宽给六击且每击取三个d20的即死概率上界。",bound,
                 w="即使把每次合格暴击后的体质豁免都按失败处理，该上界仍不足50%。")
        if s.cls=="Illrigger" and s.limit==20:
            note(k,20,"ranged_burst","Master of Hell首个行动击倒满血超预算敌人","Tarrasque（697 HP）",
                "即时两种伤害合计10d10，未追加其他人物的整回合。最高100 HP。",0)
            note(k,20,"ranged_aoe","一枚Hellstorm清除同级三目标","3 × Githyanki Dracomancer（XMM）",
                "150尺、50尺半径，各敌同一10d10伤害骰，再各自豁免。单目标最高100 HP。",0)
        if s.cls=="Psion" and s.limit==20:
            note(k,20,"ranged_burst","Power Word Kill从满血发动","Tarrasque（697 HP）",
                 "当前HP超过100时只有12d12，极值144。",0)
        if s.cls=="Apothecary" and s.limit>=17:
            planned={p.person.mode:p for _,p in cohort(k,17) if p.career=="ordinary"}
            if not any("True Polymorph" in p.formulas for p in planned.values()):continue
            enemy="Ancient Green Dragon"
            for advantage,ward in ((False,None),(True,None),(True,"bludgeoning")):
                one,both,raw,cap=goristro_two_fights(enemy,advantage,ward)
                if advantage and ward:both=max(0,both-interruption_bound())
                note(k,17,"close_sustained","已存巨牛魔形态连续两场均在三轮击倒满血高难目标",enemy,
                     "压制生涯17级单一九环配方。每轮三击。"+("队友既有预见术。" if advantage else "")+("战前圣居钝击易伤。" if ward else ""),
                     one,both,"限定地形与目标打法" if both>=.5 else "未达条件EX",
                     "预存形态能覆盖两场；对手选择躲闪会改变成败。")
            one,both,raw,cap=goristro_two_fights(enemy,True,"bludgeoning",dodge=True)
            note(k,17,"close_sustained","同一资源与怪物改为躲闪","Ancient Green Dragon",
                 "保留预见、圣居和相同三轮攻击，允许绿龙采取躲闪。",one,both)
    save("extension-damage-named-tests.csv",HEAD,out);return out
if __name__=="__main__":
    rows=tests();print("具名试题",len(rows),flush=True)
