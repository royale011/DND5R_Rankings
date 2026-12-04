"""Execute one prepared-card controlled panel in an isolated rule regime."""
import argparse
from dataclasses import dataclass,fields,replace
from fractions import Fraction
from functools import cache
import gzip
import json
from pathlib import Path
import sys
import tempfile
from .core import *


def _published(key,lv,related,flags):
    import legacy_checks as deck
    from trial import adjust
    from mechanics import R,check,adv,dice
    from panels import assist_save
    from warlord_pack_cards import choices as source_cards,PackCard
    from warlord_banner_profiles import choices as purchases,apply_raw
    from characters import PublishedCard
    from recon_cards import WINDOWS
    from gear import PRIMARY,weights
    from common import tier
    from mechanics import DC
    from civil_trials import transport_signature,relay

    @dataclass(frozen=True)
    class StandardBearer(PackCard):
        banner_flags:tuple=()
        displaced:tuple=()
        hands_mode:str="ordinary"
        @property
        def gear(self):return super().gear-set(self.displaced)
        @property
        def ac(self):return super().ac-2*int(self.kit=="shield" and self.hands_mode not in ("ordinary","flag-shield"))
        def wake_option(self,distance):
            if "life" in self.banner_flags and distance<=60 and self.lv>=2:return R(1,"生命旗实际支付附赠、一充和一骰救醒")
            return super().wake_option(distance)
        def save_options(self,attr,dc,reason,limited_use):
            out=list(super().save_options(attr,dc,reason,limited_use))
            if reason=="fear" and self.lv>=17:out.append(R(1,"不屈意志本人免疫恐慌"))
            elif reason=="fear" and "dauntless" in self.banner_flags:
                out.append(R(adv(check(dc,self.save_mod(attr))),"持有清醒无畏旗的本人，首次恐慌豁免优势"))
            return out
        def ordinary_strike(self,near):
            if self.hands_mode not in ("flag-shield","two-flags"):
                if self.hands_mode=="flag-weapon" and not near:
                    from mechanics import hit,compress
                    h,c=hit(self,self.prof+self.stat("dex"),-1)
                    m=self.stat("dex")+2*(self.pack_data.get("style")=="Dueling")
                    return compress([(0,1-h)]+[(d,p*(h-c)) for d,p in dice(1,4,m)]+[(d,p*c) for d,p in dice(2,4,m)]),self.attacks,"一手持旗投匕首"
                return super().ordinary_strike(near)
            if not near:return ((0,Fraction(1)),),self.attacks,"两手没有可用远程武器"
            from mechanics import hit
            p,_=hit(self,self.prof+self.stat("str"));return ((0,1-p),(max(0,1+self.stat("str")),p)),self.attacks,"持旗徒手"

    def revised(card,axis,arr):
        if not isinstance(card,StandardBearer):return arr
        flags=card.banner_flags;out=list(arr)
        if "life" in flags and axis==1:
            # Three separately timed arrival windows, with two injured bodies
            # each. Four object charges cannot create a fourth bonus action.
            gap=(12,35,55,90)[card.t-1]
            cap=1+(card.lv>=6)+(card.lv>=11)+(card.lv>=17)
            faces=6+2*(card.lv>=9)+2*(card.lv>=13)+2*(card.lv>=17)
            pool=card.lv+sum(card.presence=="Noble" and card.lv>=gate for gate in (3,9,15))
            hp=[0.,*(float(sum(p*min(gap,v) for v,p in dice(n,faces,10))) for n in range(1,cap+1))]
            from itertools import product
            # No new fight or rest is assumed in the one-hour gaps. A fresh
            # encounter/turn can be supplied explicitly to the event interpreter.
            options=[]
            for spent in product(range(cap+1),repeat=3):
                if sum(spent)>pool:continue
                total=sum(hp[n] for n in spent)
                if "potion" in card.gear and 0 in spent:total+=float(sum(p*min(gap,x) for x,p in dice(2,4,2)))
                options.append(total/(6*gap))
            p=max(options)
            if p>out[3].p:out[3]=R(p,"三次独立附赠为真实伤员举旗，逐次扣领导骰和充能")
        if "dauntless" in flags and axis==4:
            close_plain=assist_save(card,True,False).p;close_fear=assist_save(card,True,True).p
            far_plain=assist_save(card,False,False).p;far_fear=assist_save(card,False,True).p
            dc=DC[card.t-1];baseline=adv(check(dc,dc-11+(card.aura if card.t else 0)))
            val=(close_plain+max(close_fear,baseline)+far_plain+far_fear)/4
            if val>out[1].p:out[1]=R(val,"普通和恐慌、30尺内外分别核对；近处盟友对恐慌优势")
        return out

    matrix=[[0.]*4 for _ in range(11)];panels={};transport=[0.]*4;routes={}
    own=key.startswith("base:Warlord/KT-CLL") or key.startswith("Warlord/") and key.endswith("/KT-CLL")
    supply=source_cards(key,lv,related) if own else deck.counterfactual(key,lv,related)
    for weight,base in supply:
        for window in WINDOWS:
            for stock,p in zip(PRIMARY,weights(tier(lv)),strict=True):
                c=replace(base,window=window,stock=stock)
                cases=[(1.,c)]
                if own and flags:
                    opt=purchases(key,lv,stock,related=related,weapon_kit=c.kit,inventory=c.gear,
                                  excluded={"command","life","dauntless","everlasting"}-set(flags))
                    cases=[(s.weight,StandardBearer(**{f.name:getattr(c,f.name) for f in fields(PackCard)},
                          banner_flags=s.flags,displaced=s.displaced,hands_mode=s.weapon_mode) if s.flags else c) for s in opt]
                for part,card in cases:
                    if card not in panels:
                        m=[]
                        for i,fn in enumerate(deck.PANEL):
                            row=fn(card)
                            if isinstance(card,PublishedCard):row=adjust(card,i,row)
                            row=revised(card,i,row)
                            m.append([float(x.p) for x in row])
                        panels[card]=m
                    mass=float(weight)*float(p)*part/len(WINDOWS)
                    for i,row in enumerate(panels[card]):
                        for j,x in enumerate(row):matrix[i][j]+=mass*x
                    if card not in routes:
                        sig=transport_signature(card);routes[card]=[float(relay(sig,j)) for j in range(4)]
                    for j,x in enumerate(routes[card]):transport[j]+=mass*x
    return matrix,transport


def run(request):
    sys.path.insert(0,str(PUB));import legacy_checks
    if request["identity"].startswith("base:@shelf/"):
        from book_parents import register
        register()
    from parity_probe_cards import install
    mode=request["mode"];install(mode)
    if request["cohort"]==0:
        from parity_official_probes import measure
        # install(mode) has selected the actual regime. 'current' avoids a
        # second installation of the ordinary on regime in this interpreter.
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            keys=[request["identity"],REF,FIXED]
            measure("current",request["level"],keys,path)
            q=json.loads(gzip.decompress((path/f"current-{request['level']}.json.gz").read_bytes()))
            return {"panel":[[q[k][str(i)] for i in range(11)] for k in keys]}
    key=request["identity"];linked=key.endswith(LINKED)
    result=[_published(k,request["level"],linked if k==key.removesuffix(LINKED) else False,request.get("flags",[]))
            for k in (key.removesuffix(LINKED),REF,"Bard")]
    return {"panel":[r[0] for r in result],"transport":[r[1] for r in result]}


if __name__=="__main__":
    from .panel_process import leave_reassigned_worker
    leave_reassigned_worker()
    args=json.loads(sys.stdin.buffer.read())
    output=run(args)
    print(json.dumps(output,ensure_ascii=False,separators=(",",":")))
