"""Direct and coupled checks of SCC prices, target counts, extra die and effect on the next attack."""
from official_damage_barbs_inputs import HERE,OUT,save
from official_damage_barbs_kernel import program,Stream
from official_damage_barbs_actions import annotate
from dpr.resource_matrix.model import Access,Route,attack,save as saved,dice,targets
from dpr.resource_matrix.engine import SEED

def check():
    stream=Stream(program()[0]);tot=[]
    try:
        t=dict(targets()[5,"ranged_aoe"],hp=1000,ac=19,saves={k:4 for k in ("str","dex","con","int","wis","cha")})
        skill=saved([],15,"dex",half=False,flat=100);scc={"mask":1,"stock":[1,0,0]}
        never=saved([],-30,"int",half=False)
        side=attack([],100,8,crit=21)
        samples=[[[skill]],[[dict(skill,scc=scc)]],[[dict(skill,targets=3,scc=scc)]],
                 [[dict(skill,targets=3,scc={"mask":5,"stock":[1,0,1]})]],
                 [[dict(never,scc=scc),side]],[[never,side]],
                 [[dict(skill,scc=scc,teamAutoFailMask=1),side]]]
        raw=[v[1] for v in stream([dict(target=t,turns=seq,salt=102) for seq in samples],131072,SEED)]
        expected=(50.,75.,193.75,218.75,75.,50.,150.)
        if max(abs(a-b) for a,b in zip(raw,expected))>1.:raise ValueError(("银光实际触发概率不合",raw))
        for title,got,want in zip(("普通豁免","一次反应","三人共用一个反应","本人队友各付一次","未逆转仍赠下一攻击优势","没有优势的同一击","自动失败不送优势"),raw,expected):
            tot.append((title,want,got,"131072次；60尺内可见"))
        one=Route("火球术（3环）",[[dict(skill,castSpell="Fireball")]],Access(1),150,loadout="施法")
        assert annotate("Wizard",5,"ranged_aoe",one,1,True,False) is None
        assert annotate("Wizard",5,"ranged_aoe",one,1,False,True)
        can=one.variant(name="Acid Splash",turns=[[dict(skill,castSpell="Acid Splash",cantrip=True)]])
        assert annotate("Wizard",5,"ranged_aoe",can,1,True,False)
        off=one.variant(name="真实目标回合",turns=[[dict(skill,castSpell="Fireball"),dict(skill,targetEnd=True)]])
        actual=annotate("Wizard",5,"ranged_aoe",off,1,True,False)
        assert "scc" not in actual.turns[0][0] and actual.turns[0][1]["scc"]["mask"]==1
        tot.append(("同一回合已付位、队友付位、戏法、敌方另回合","逐种行动资格","全符","独立人及反应，修订后的到达范围不超过60尺"))
        from dpr.resource_matrix.model import auto
        killed=stream([dict(target={**t,"hp":100},turns=[[auto([],100,target=0),dict(skill,targets=3,scc=scc)]],salt=7232)],131072,SEED)[0][1]
        if abs(killed-237.5)>1:raise ValueError(("已倒地者偷走后续反应",killed))
        tot.append(("一敌已经归零，仅余两名可触发",237.5,killed,"131072次；逐个核对实际余血"))
    finally:stream.close()
    save(OUT/"official-barbs-dpr-rules.csv",("条件","精确期望／断言","实投／实测","窗口"),tot)
    print("SCC受控物理",len(tot),flush=True)
if __name__=="__main__":check()
