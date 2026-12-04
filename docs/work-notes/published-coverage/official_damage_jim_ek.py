"""Eldritch Knight's two actual Attack actions; the Haste action cannot trade two attacks."""
from official_damage_export import save
from dpr.resource_matrix.engine import node
from dpr.resource_matrix.model import attack,dice,targets
from official_damage_jim import cast
def main():
    t=targets()[20,"close_burst"];jobs=[];labels=[]
    for rank,bonus,s,extreme in ((4,11,5,False),(8,18,9,True)):
        for edge in (False,True):
            for name,casts in (("两次完整攻击动作",()),("只换一次二环灼热射线",(("Ray",2),)),
                               ("只换一次二环吉姆",(("Jim",2),)),("起源免费吉姆＋二环灼热射线",(("Jim",1),("Ray",2))),
                               ("起源免费吉姆＋二环吉姆",(("Jim",1),("Jim",2)))):
                hits=8-2*len(casts)
                weapon=dice(1,10,3)+dice(rank-2,8)+(dice(2,8) if extreme else [])
                haft=dice(1,4,3)+dice(rank-2,8)+(dice(2,8) if extreme else [])
                att=attack(weapon,s+6+3*extreme,bonus,weapon="main",edge=edge,count=hits+int(extreme),withinFive=False)
                ba=attack(haft,s+3*extreme,bonus,weapon="main",edge=edge,withinFive=False)
                # All casts occur as explicit two-attack replacements. The free
                # level-1 spell preserves the one slot this turn for the level-2 cast.
                events=[att,*[cast(n,l,rank,20,edge) for n,l in casts],ba]
                choices=[("+3长柄刀（既有控制）" if extreme else "普通长柄刀（既有控制）",events)]
                mastery={**att,"graze":s};mastery_ba={**ba,"graze":s}
                choices.append(("+3长柄刀·擦掠" if extreme else "普通长柄刀·擦掠",[mastery,*events[1:-1],mastery_ba]))
                if extreme:
                    # 2024 DMG explicitly permits a Glaive; the older DMG
                    # limited the weapon to slashing swords. Model the printed
                    # +30 fallback for a creature the DM considers too large.
                    choices.append(("斩首长柄刀·擦掠·过大目标",
                        [dict(mastery,vorpal=True,nat=30),*events[1:-1],dict(mastery_ba,vorpal=True,nat=30)]))
                for gear,line in choices:
                    jobs.append(dict(target=t,turns=[line],boon=True,salt=20*23+2))
                    labels.append((rank,extreme,edge,name,hits,int(extreme),len(casts),
                                   sum(l for i,(n,l) in enumerate(casts) if l!=1),gear))
    values=node(jobs,32768,394221);rows=[]
    for lab,v in zip(labels,values):
        rows.append((*lab[:-1],v[0],v[1],100*v[1]/t["hp"],v[2],0,lab[-1]))
    save("dpr-jim-ek.csv",("预先CME环","加速及神圣武器","全部已有优势","真实路线","本职攻击动作剩余武器击","加速专用动作一击","施法替换数","本轮花费的法术位环级","原始HP","有效HP","CR25削血%","击杀率","泰拉斯奎上两种射线造成的HP","武器"),rows)
if __name__=="__main__":main()

