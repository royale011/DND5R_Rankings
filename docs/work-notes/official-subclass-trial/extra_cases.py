"""有独立触发或特殊结算的中性题；全部份额均来自同一任务的实际分支。"""
from trial import *
from actor import survive_hit

EXTRA={
 0:"favored zealreroll regen nocrit shared-evasion spellresist chosenresist shadow-zero undead-zero hexmiss durable songward defensiveflourish atonementward lastturn majestymiss instinctmiss peaceavatar halfheal",
 1:"preserve maxheal clockheal beaconheal holyheal dawnaura chalice wildheal moonheal holyb glamourguard spirits bondresist interpose layrefresh",
 2:"unsettling tenacious hidden-save hexsave gravitywell illusionbridge goo-duel",
 3:"clockdispel spellthief champion-crit sunbolt ranged-extra",
 4:"banner-save spirits spiritfocus swashbuff initiative-group firstallyhit voice allystrike unsettled motecheck",
 5:"psijump echo-swap freestep etherealstep illusionbridge windteam spiritjump phase-walk bladespeed firstmove skirmish",
 6:"fastritual scribesmind knowledge heroic skill-psychic adv-own lunarphase",
 7:"emissary heroic skill-psychic adv-own lunarphase readany",
 8:"skill-psychic adv-own phase-walk handlock lunarphase",
 9:"selfsupply forgecraft creationmaterials clockheal",
 10:"stoneheal limitedwish dreamwalk waterport self-supply thief-item",
}
EXTRA={i:frozenset(x.split()) for i,x in EXTRA.items()}

def recovery_interval(c,bonus):
    # Six equal gaps and three ordinary low-slot treatments, no over-healing.
    t=c.t-1;gap=(12,35,55,90)[t];k=min(3,sum(c.slots))
    base=0
    if c.base_access("Cure Wounds"):base=sum(p*min(gap,x) for x,p in dice(2,8,c.prime+c.healing_modifier))
    if c.base_access("Healing Word"):base=max(base,sum(p*min(gap,x) for x,p in dice(2,4,c.prime+c.healing_modifier)))
    return min(ONE,(k*base+bonus)/(6*gap))

def extras(c,axis,base):
    vals=list(base);t=c.t-1;dc=DC[t];tags={v:n for n,v in c.rule("case")}
    def offer(i,p,tag):
        if p>vals[i].p:vals[i]=R(min(ONE,p),tags.get(tag,tag))
    def physical(ac=None,extra=0,critless=False):
        life=(c.hp+3)//4
        if not critless:return survive_hit(c.t,ac if ac is not None else c.ac,life,((extra,ONE),))
        h=attack_chance(c.ac,(4,7,10,13)[t])
        return 1-h+h*sum(p for x,p in dice(c.t,8,(3,5,7,9)[t]) if x<life+extra)
    def calm_log(tag,mod=0,bonusdie=0,auto=False):
        p=check(dc,c.save_mod("wis"));die=bonusdie
        one=(ONE if auto else sum(check(dc,c.save_mod("wis")+mod+i) for i in range(1,die+1))/die if die else check(dc,c.save_mod("wis")+mod))
        offer(2,one,tag)
    if axis==0:
        if "halfheal" in tags:
            offer(0,(withstand(c,False).p+physical(extra=c.hp//2))/2,"halfheal")
        for name in ("majestymiss","instinctmiss"):
            if name in tags:
                fail=1-check(c.dc,ENEMY[t]);cold=withstand(c,False).p;warm=withstand(c,True).p
                if name=="instinctmiss":
                    candidate=physical()+(1-physical())*fail
                    offer(0,(max(cold,candidate)+max(warm,candidate))/2,name)
                else:offer(0,(cold+warm+(1-warm)*fail)/2,name)
        if "peaceavatar" in tags and c.ready:
            offer(0,(base[0].p+max(base[0].p,survive_hit(c.t,c.ac,(c.hp+3)//4,((0,ONE),),True)))/2,"peaceavatar")
        if "favored" in tags:
            bonus=dice(2,4)
            for a,i in (("wis",2),("con",3)):
                target=dc if i==2 else 10+t//2
                p=check(target,c.save_mod(a));q=sum(w*check(target,c.save_mod(a)+v) for v,w in bonus)
                offer(i,q if i==2 else limited(p,q-p),"favored")
        if "zealreroll" in tags:
            p=check(dc,c.save_mod("wis"));offer(2,p+(1-p)*check(dc,c.save_mod("wis")+2+(c.lv>=9)+(c.lv>=16)),"zealreroll")
        if "nocrit" in tags:offer(0,physical(critless=True),"nocrit")
        if "hexmiss" in tags:
            # Enemies other than the cursed one do not trigger Armor of Hexes.
            if c.ready:offer(0,(withstand(c,False).p+(.5+.5*withstand(c,True).p))/2,"hexmiss")
        if "shared-evasion" in tags:
            hp=(c.hp+3)//4;dmg=(12,20,36,54)[t];p=self_save(c,"dex",dc,"blast").p
            offer(1,p+(1-p)*int(dmg//2<hp),"shared-evasion")
        if "spellresist" in tags:
            hp=(c.hp+3)//4;dmg=(12,20,36,54)[t];p=adv(check(dc,c.save_mod("dex")))
            # Half of the Dex pulses are cast spells, the rest are a mundane effect.
            v=p*int(dmg//4<hp)+(1-p)*int(dmg//2<hp)
            offer(1,(base[1].p+max(base[1].p,v))/2,"spellresist")
        if "undead-zero" in tags:offer(0,ONE,"undead-zero")
        if "songward" in tags and c.ready:
            offer(0,(withstand(c,False).p+physical(c.ac+c.stat("int"),5*c.rank))/2,"songward")
        if "durable" in tags and c.ready:
            offer(0,(withstand(c,False).p+physical(c.ac+2))/2,"durable")
            offer(3,check(10+t//2,c.save_mod("con")+2),"durable")
        if "regen" in tags:offer(0,(withstand(c,False).p+physical(extra=5+c.stat("con")))/2,"regen")
        if "shadow-zero" in tags:
            h=attack_chance(c.ac,(4,7,10,13)[t]);hp=(c.hp+3)//4
            q=1-h
            for num,p in ((1,h-F(1,20)),(2,F(1,20))):
                q+=p*sum(w*(1 if x<hp else check(5+x,c.save_mod("cha"))) for x,w in dice(c.t*num,8,(3,5,7,9)[t]))
            offer(0,q,"shadow-zero")
    if axis==1:
        gap=(12,35,55,90)[t]
        if "preserve" in tags:
            # Replace Divine Spark with Preserve Life on eligible bloodied patients.
            charges=chassis("Cleric")["classTableGroups"][0]["rows"][c.lv-1][0]
            restore=min(2*gap,5*c.lv);offer(3,recovery_interval(c,min(3,charges)*min(restore,gap)),"preserve")
        if "maxheal" in tags and c.base_access("Cure Wounds"):
            k=min(3,sum(c.slots));ch=chassis("Cleric")["classTableGroups"][0]["rows"][c.lv-1][0]
            q=(k*min(gap,16+c.prime+c.healing_modifier)+min(6-k,ch)*min(gap,8*(1+sum(c.lv>=z for z in (7,13,18)))+c.prime))/(6*gap)
            offer(3,q,"maxheal")
        if "clockheal" in tags:
            offer(3,recovery_interval(c,min(2*gap,100)),"clockheal")
        if "chalice" in tags or "wildheal" in tags:
            n=2 if "chalice" in tags and c.lv>=10 else 1
            raw=dice(n,8,c.prime if "chalice" in tags else 0)
            addon=sum(p*min(x,gap) for x,p in raw)*min(3,sum(c.slots))
            offer(3,recovery_interval(c,addon),"chalice" if "chalice" in tags else "wildheal")
        if "beaconheal" in tags:
            price=min(5*c.lv,gap)
            # Two distinct missing recipients in the same minute, one marked.
            offer(3,recovery_interval(c,min(5*c.lv,3*gap)+price//2),"beaconheal")
        if "glamourguard" in tags:
            target=(4,6,12,20)[t];p=sum(2*x>=target for x in range(1,c.bi+1))/F(c.bi)
            offer(1,(p+transfer(c,(35,50,70,90)[t]).p)/2,"glamourguard")
        if "holyb" in tags:
            hitp=hit(c,c.prof+c.prime)[0]
            offer(0,(hitp+1)/2,"holyb")
    if axis==2:
        if any(x in tags for x in ("unsettling","tenacious","hidden-save","hexsave")):
            if any(c.access(n) for n in ("Command","Hold Person","Hypnotic Pattern","Sleep","Banishment")):
                fail=1-check(c.dc,ENEMY[t])
                if "unsettling" in tags or "tenacious" in tags:
                    size=c.bi if "unsettling" in tags else 6
                    q=sum(1-check(c.dc,ENEMY[t]-i) for i in range(1,size+1))/size
                else:q=adv(fail) if c.ready else fail
                runner=avg(stop(c,True),stop(c,True,margin=10)).p;immune=F(1,2) if t>=2 else 0
                offer(0,(runner+q*(1-immune))/2,next(k for k in ("unsettling","tenacious","hidden-save","hexsave") if k in tags))
        if "illusionbridge" in tags:
            # Only the ordinary obstructable corridor and a one-minute barrier fit.
            if c.base_access("Silent Image") or c.base_access("Major Image"):offer(0,(ONE+stop(c,False).p)/2,"illusionbridge")
    if axis==3 and "clockdispel" in tags:
        for i,rank in ((1,(1,3,5,7)[t]),(2,min(9,(1,3,5,7)[t]+2))):
            if rank<=6:offer(i,ONE,"clockdispel")
    if axis==3 and ("champion-crit" in tags or "ranged-extra" in tags):
        mod=c.stat("int") if c.cls=="Artificer" and c.spec.short=="Armorer" else c.stat("dex")
        bonus=mod+c.prof+2*(c.cls=="Fighter")
        def prob(advantage=False):
            h=attack_chance(AC[t],bonus);crit=F(1,20)
            if "champion-crit" in tags:crit=F(3 if c.lv>=15 else 2,20);h=max(h,crit)
            if advantage:h=adv(h);crit=adv(crit)
            result=Z
            for n,p in ((1,h-crit),(2,crit)):
                result+=p*sum(q*(1-check(min(30,max(10,x//2)),ENEMY[t])) for x,q in dice(n,8,mod))
            return result,1-h
        ordinary,special=prob(),prob(c.cls=="Fighter" and c.lv>=13)
        plain,miss=ONE,Z
        for _ in range(c.attacks):
            plain,miss=sum(a*(1-p-m) for a,(p,m) in zip((plain,miss),(ordinary,special))),plain*ordinary[1]+miss*special[1]
        offer(3,1-plain-miss,"champion-crit" if "champion-crit" in tags else "ranged-extra")
    if axis==4:
        if "motecheck" in tags:
            q=sum(check(dc,dc-11+max(a,b)) for a in range(1,c.bi+1) for b in range(1,c.bi+1))/(c.bi*c.bi)
            offer(3,q,"motecheck")
        if any(k in tags for k in ("voice","allystrike")):
            # When the strongly supported task accepts a second weapon hit, a reaction attack can substitute.
            chance2=F(1,2)+(1-F(1,2))*F(1,2)/2
            offer(0,chance2,"voice" if "voice" in tags else "allystrike")
        if "banner-save" in tags:
            p=check(dc,dc-11);offer(1,p+(1-p)*check(dc,dc-11+c.lv),"banner-save")
        if "spiritfocus" in tags:
            offer(3,chance(dc,dc-11,guidance=True,die=c.bi),"spiritfocus")
        if "spirits" in tags and c.ready:
            offer(0,adv(F(1,2)),"spirits")
        if "firstallyhit" in tags:
            h=hit(c,c.prof+c.stat("dex"),1)[0];offer(0,F(1,2)+h/4,"firstallyhit")
        if "swashbuff" in tags:
            q=hit(c,c.prof+c.stat("dex"),1)[0]
            offer(0,F(1,2)+q*(chance(dc,dc-11,die=6)-F(1,2)),"swashbuff")
    if axis==5:
        low=(30,45,60,60)[t];high=(45,60,80,100)[t]
        if "psijump" in tags:
            size=parse_num(c,"psi")
            route=sum(int(c.speed+10*j>=d) for d in (low,high) for j in range(1,size+1))/F(2*size)
            ordinary=fast_distance(c)[0];land=F(int(ordinary>=low)+int(ordinary>=high),2)
            terrain=F(sum(10*j>=30 for j in range(1,size+1)),size)
            offer(0,(max(land,route)+terrain)/2,"psijump")
        if "echo-swap" in tags and c.ready:
            reach=max(fast_distance(c)[0],c.speed-15+30)
            offer(0,(F(int(reach>=low)+int(reach>=high),2)+1)/2,"echo-swap")
        if any(k in tags for k in ("phase-walk","etherealstep","illusionbridge")) and c.ready:
            reach=fast_distance(c)[0]
            offer(0,(F(int(reach>=low)+int(reach>=high),2)+1)/2,next(k for k in ("phase-walk","etherealstep","illusionbridge") if k in tags))
    if axis in (6,7,8):
        if axis==7 and "readany" in tags:offer(3,check(dc,2)/2,"readany")
        key=next((k for k in ("heroic","skill-psychic","adv-own","emissary","lunarphase") if k in tags),None)
        if key:
            sk,attr,goal={6:("Perception","wis",(12,15,17,19)[t]),7:("Persuasion","cha",dc),8:("Stealth","dex",dc)}[axis]
            m=c.mod(sk,attr);floor=10 if c.cls=="Rogue" and c.lv>=7 and c.trained(sk) else 1
            plain=check(goal,m,floor);p=plain
            if key=="skill-psychic" and c.trained(sk):p=sum(check(goal,m+j,floor) for j in range(1,parse_num(c,"psi")+1))/parse_num(c,"psi")
            if key=="adv-own" or key=="heroic" and c.ready:p=adv(plain)
            if key=="heroic" and c.ready and c.cls=="Fighter":
                second=sum(check(goal,m+i,floor) for i in range(1,11))/10
                p=max(p,plain+(1-plain)*second)
            if key=="emissary" and c.ready and axis==7:p=check(goal,m+5,floor)
            if axis==6:offer(0,p,key)
            if axis==7:
                offer(0,p,key)
                if key=="emissary":offer(1,p*p,key)
            if axis==8:
                other=check(dc,0)
                for i,k in ((0,2),(1,4)):offer(i,team_prob([p,other,other,other],k),key)
        if axis==6 and "knowledge" in tags and c.base_access("Scrying") and t in (1,3):offer(1,ONE,"knowledge")
        if axis==7 and "fastritual" in tags and c.cls=="Wizard" and "Comprehend Languages" in wizard_book(c.lv,c.sheet):
            offer(3,check(dc,2)/2,"fastritual")
    if axis==9 and "selfsupply" in tags:
        n=(4,8,12,20)[t];gal=(4,12,20,30)[t]
        p=skill(c,"Survival","wis",dc).p
        offer(0,F(2,n)+F(n-2,n)*p,"selfsupply");offer(1,F(1,gal),"selfsupply")
    if axis==10 and "limitedwish" in tags:
        # Average 1d4 long rests; 2/5 in the renewal cycle. Restricted to action spells L6 or lower.
        if c.lv>=14:
            for i,name in ((0,"Sending"),):
                if SPELL[name]["level"]<=6 and SPELL[name]["time"][0]["unit"]=="action":offer(i,base[i].p+F(2,5)*(1-base[i].p),"limitedwish")
    if axis==10 and "thief-item" in tags and c.lv>=13 and "helm" in c.gear and t>=2:
        from math import comb
        expected=sum(sum(F(comb(j,k))*F(5,6)**k*F(1,6)**(j-k) for k in range(min(2,j)+1)) for j in range(8))
        offer(1,base[1].p+(expected-3)/8/4/(2 if t==2 else 3),"thief-item")
    return tuple(vals)
