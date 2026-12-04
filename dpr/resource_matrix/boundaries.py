"""Named-monster pressure tests, separate from an availability-weighted rank."""
from .model import attack,dice,read
from .engine import node


def checks(samples=160000):
    m={x["name"]:x for x in read("bestiary/bestiary-xmm.json")["monster"] if x["source"]=="XMM"}
    dragon=m["Tarrasque"];target=dict(hp=dragon["hp"]["average"],ac=dragon["ac"][0],count=1,saves={})
    out=[]
    for giant,foresight,holy,haste,cme in ((False,False,False,False,False),(False,True,True,True,True),
                                            (True,True,True,True,True),(True,False,True,True,True)):
        mod=7 if giant else 5
        core=attack(dice(3 if giant else 1,10,3)+(dice(6,8) if cme else [])+(dice(2,8) if holy else []),
                    mod+3+6,6+mod+3,edge=foresight,studied=True,nat=30,vorpal=True,tattoo=True,
                    count=8+int(haste))
        vals=node([dict(target=target,turns=[[core]],boon=True,salt=71,head=False)],samples,184412)[0]
        out.append(["战士20／斩首长柄与血怒刺青","泰拉斯奎 XMM","高难CR25以上的CR30",str(giant),str(foresight),str(holy),str(haste),str(cme),
                    8+int(haste),*vals,"只计攻击动作、如潮和可用的加速动作；主动放弃附赠柄击。斩首忽略挥砍抗性，CME选寒冷。体型免斩首，以固定30结算。"])
    # On a real, Medium, single-headed enemy, a natural 20 can kill it.
    # The alternative profile shows what the +30 fallback does to that same HP.
    arch=m["Archmage"]; target=dict(hp=arch["hp"]["average"],ac=arch["ac"][0],count=1,saves={})
    e=attack(dice(1,10,3),5+3+4,5+3+4,vorpal=True,nat=30,count=6)
    for head in (False,True):
        out.append(["战士11／斩首长柄","大法师 XMM","斩首机制对照",False,False,False,False,False,6,
                    *node([dict(target=target,turns=[[e]],boon=False,salt=72,head=head)],samples,184412)[0],
                    "无传抗，单头中型人形。"+("允许自然20斩首。" if head else "对同面板仅结算30点备用效果。")])
    # Exact pooled damage for the outdoor scroll. Natural 20 does not
    # automatically succeed on a saving throw. Magic Resistance, if applicable,
    # is a second save. A slain group requires ALL members to fail/suffer enough.
    pmf=[1.]
    for _ in range(30):
        nxt=[0.]*(len(pmf)+10)
        for i,p in enumerate(pmf):
            for j in range(1,11):nxt[i+j]+=p/10
        pmf=nxt
    for tier,lv,name in ((1,4,"Frost Giant"),(2,10,"Marilith"),(3,16,"Ancient Red Dragon"),(4,20,"Tarrasque")):
        enemy=m[name];hp=enemy["hp"]["average"]
        save_mod=int(enemy.get("save",{}).get("dex",(enemy["dex"]-10)//2))
        traits=" ".join(t["name"] for t in enemy.get("trait",[]))
        fail=max(0,min(1,(19-save_mod)/20))
        if "Magic Resistance" in traits:fail*=fail
        if "Legendary Resistance" in traits:fail=0
        raw=effective=kill=0.
        for dmg,p in enumerate(pmf):
            for dealt,pr in ((dmg,fail),(dmg//2,1-fail)):
                raw+=p*pr*dealt;effective+=p*pr*min(hp,dealt);kill+=p*pr*(dealt>=hp)
        out.append([f"任意职业{lv}／彗星卷轴",name+" XMM",f"T{tier} 单体超预算",False,False,False,False,False,1,
                    raw,effective,kill,0.,"精确计算。户外战场，目标在爆区边缘，队伍在外。按数据卡处理魔法抗性与可用传抗；消耗一张专属冒险卷轴。"])
    return out
