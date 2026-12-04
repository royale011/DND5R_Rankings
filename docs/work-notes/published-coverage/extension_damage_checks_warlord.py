"""Price the 316 Tactical Combatant replacement against an actually granted allied attack."""
from math import fsum
from extension_damage_sources import subjects,cohort
from dpr.resource_matrix.model import targets
from official_damage_export import save

def outcomes(ac,plus,flat,die=8):
    # Take the exact dice pair. If the unaided attack also connects, this
    # feature receives only any genuine critical-hit increment.
    normal=extra=0.
    for first in range(1,21):
        a=first==20 or first!=1 and first+plus>=ac
        dmg=(((die+1)/2)*(1+int(first==20))+flat) if a else 0.
        normal+=dmg/20
        for second in range(1,21):
            best=max(first,second);hit=best==20 or best!=1 and best+plus>=ac
            aided=(die+1)/2*(1+int(best==20))+flat if hit else 0.
            extra+=(aided-dmg)/400
    return normal,extra

def controls():
    rows=[];data=subjects()
    for level in range(4,21):
        for lane in ("close_sustained","close_burst"):
            t=targets()[level,lane]
            mod=3+int(level>=4)+int(level>=8);pb=2+(level-1)//4;ac=t["ac"];lo=int(ac)
            x=outcomes(lo,pb+mod,mod);y=outcomes(lo+1,pb+mod,mod)
            attack,gain=[(1-ac+lo)*a+(ac-lo)*b for a,b in zip(x,y)]
            # All two first attacks would have been made without Help. Future
            # turns cannot go into owner-turn burst without an independent
            # printed reaction-granting action in that window.
            rows.append((level,lane,ac,pb+mod,attack,gain,2*gain,2*gain-attack))
    save("extension-damage-warlord-help.csv",("等级","lane","基准AC","盟友命中加值","实给一次一击期望HP","助一人净增HP",
        "助两人净增HP","两次优势净增减去Battlefield Presence单击HP"),rows)
    print("两名普通盟友的最大净额",max(rows,key=lambda r:r[-1]),flush=True)
if __name__=="__main__":controls()
