"""Fixed-site and isolated EFA actions on the same paid character and initiative comparison."""
from collections import Counter
from contextlib import contextmanager
from functools import lru_cache
from itertools import product
import argparse,gzip,hashlib,json,math,tempfile
from pathlib import Path
import sys

from .core import ROOT,PUB,NOTES,packed,sha
from .steel import KEY,MANUSCRIPT
from .store import FunctionStore
from strength.storage import atomic_bytes


def updated_cases(c,axis,base,previous):
    from fractions import Fraction
    from mechanics import R,adv,DC,attack_chance
    from panels import help_hit
    out=list(previous)
    if c.cls!='Artificer' or c.lv<3 or getattr(c.spec,'short','')!='Battle Smith':return out
    if axis==1 and c.lv>=9:
        # The stationary rescue and mobility questions name a patient, not a
        # nearby enemy, and do not commit an ally or an item as an attack target.
        # Generic rescue spells, feed/movement routes and all other named grants remain.
        out[0]=base[0]
    if axis==4:
        p=attack_chance(DC[c.t-1],DC[c.t-1]-11)
        # The adjacent target can be reached and Help uses the creature's action
        # plus its owner's command. The far target has no deployed defender.
        close=max(help_hit(c,True).p,adv(p));distant=help_hit(c,False).p
        candidate=Fraction(close+distant,2)
        if candidate>out[0].p:out[0]=R(candidate,'附赠命令钢铁守卫在目标五尺内协助下一击')
    return out


def elementary(c,mod,die,flat,magic):
    from mechanics import hit,dice
    h,crit=hit(c,c.prof+mod)
    return tuple([(0,0,float(1-h))]+[(n,1 if magic else 0,float(p*(h-crit))) for n,p in dice(1,die,flat)]+
                 [(n,2 if magic else 0,float(p*crit)) for n,p in dice(2,die,flat)])


@lru_cache(maxsize=2048)
def defeat(steps,hp,jolt):
    from mechanics import dice
    states={(0,False):1.}
    for group in steps:
        after=Counter()
        for (done,spent),prior in states.items():
            if done>=hp:after[hp,spent]+=prior;continue
            for damage,hit,p in group:
                if jolt and hit and not spent and done+damage<hp:
                    for v,w in dice(jolt*hit,6):after[min(hp,done+damage+v),True]+=prior*p*float(w)
                else:after[min(hp,done+damage),spent]+=prior*p
        states=after
    return math.fsum(q for (n,_),q in states.items() if n==hp)


def strike_chances(c,near,original,hp,printed=None,gear=()):
    from mechanics import weapon_roll
    if c.lv<3:return original
    spell,n,_=weapon_roll(c,near) if not printed else c.ordinary_strike(near)
    ordinary=tuple((v,0,float(p)) for v,p in spell)
    jolt=4 if c.lv>=15 else 2 if c.lv>=9 else 0
    pet=elementary(c,c.stat('int'),8,2+c.stat('int'),True)
    end=(pet,) if near else ()
    if printed:
        w=printed[int(near)]
        magic=w['name']=='Hand Crossbow' and 'Repeating Shot (hand crossbow)' in gear
        weapon=elementary(c,w['hit']-c.prof,w['die'],w['flat'],magic)
    else:
        # This site's ordinary inventory has no magical fallback weapon. The
        # extra attack still belongs to the Attack action, not to a cantrip.
        attackmod=max(c.stat('str'),c.stat('dex')) if near else c.stat('dex')
        weapon=elementary(c,attackmod,8 if near else 6,attackmod,False)
    options=[original,defeat((ordinary,)*n+end,hp,jolt),defeat((weapon,)*max(1,c.attacks)+end,hp,jolt)]
    return max(options)


def official_joint(level):
    from official_paid_controls import BASE_CAREERS
    from alarm import signature,passive_signature,initiative,saves
    from mechanics import weapon_roll,ordinary_weapon
    from joint_trials import finish
    out=[[[0.]*3 for _ in range(12)] for _ in range(2)]
    for mass,cards in BASE_CAREERS(KEY,level):
        choices=[]
        for c in cards:
            teams=passive_signature(signature(c),False);dims=[]
            for near in (True,False):
                a,n,_=weapon_roll(c,near);hp=(6,12,20,25)[c.t-1]
                b=ordinary_weapon(c.cls,c.lv,near,c.feat_at)
                prior=max(finish(a,n,hp),finish(b,1,hp) if b else 0)
                dims.append((prior,strike_chances(c,near,prior,hp)))
            choices.append((dims,teams))
        for i,spread,job in product(range(2),(False,True),range(3)):
            ix=(i*2+int(spread))*3+job
            for mode in (0,1):
                pairs=[]
                for hits,signal in choices:
                    support=initiative(signal,spread,True) if job==0 else saves(signal,spread,True,job==2)
                    count=hits[i][mode];pairs.append((count*support,count,support))
                product_score,own,aid=max(pairs)
                for k,v in enumerate((own,aid,product_score)):out[mode][ix][k]+=float(mass*v)
    return out


def official(stage,lv,scc='on',publish=True):
    sys.path.insert(0,str(PUB)) if str(PUB) not in sys.path else None
    import legacy_checks,parity_probe_cards
    parity_probe_cards.install(scc)
    from official_paid_controls import panel
    from parity_official_probes import measure
    from .current_control import file
    import assess
    with FunctionStore(stage) as f:
        _,_,source=f._data(0,KEY,lv,'standard',int(scc=='off'))
    a,b=official_joint(lv)
    oldmore=assess.more
    panels=[]
    with tempfile.TemporaryDirectory() as folder:
        for modified in (False,True):
            if modified:assess.more=lambda c,axis,base:updated_cases(c,axis,base,oldmore(c,axis,base))
            try:
                assess.fixed_panel.cache_clear();panel.cache_clear();measure('current',lv,[KEY],Path(folder))
                panel_values=json.loads(gzip.decompress((Path(folder)/f'current-{lv}.json.gz').read_bytes()))[KEY]
                panels.append([panel_values[str(i)] for i in range(11)])
            finally:assess.more=oldmore
    wrong=[('panel',i,j) for i in range(11) for j in range(4) if abs(panels[0][i][j]-source['panel'][i][j])>2e-8]
    wrong += [('joint',i,j,a[i][j],x[j]) for i,x in enumerate(source['joint']) if isinstance(x,list) for j in range(3) if abs(x[j]-a[i][j])>2e-8]
    ledger={'identity':KEY,'level':lv,'before':panels[0],'after':panels[1], 'transport_before':source['civil'][2:],'transport_after':source['civil'][2:],
            'after_special':{'ward':source['ward'],'alarm':source['alarm'],'joint':b,'seal':source['civil'][:2]},'before_joint':a,'mismatch':wrong,
            'physical_sources':{'program':sha(Path(__file__)),'qualification_input':'same canonical ordinary card and visible standing target at near/far range'},
            'separate_questions':{'ward':'arrow slits and internal radiant waves; no visible creature within 5 feet at an attack origin; original legal ward menu and timing',
                'alarm_and_seal':'no defender grant to long-range party initiative/saves, seal or transportation; exact physical source inherited',
                'rescue':'separate target within 30 feet must be actually present; ordinary rescue and transport remain available',
                'focus':'the standing far-weapon/cantrip test does not admit an invented adjacent defender or a daily charge'}}
    path=file(KEY,lv);path.parent.mkdir(parents=True,exist_ok=True)
    dest=path.with_suffix('.mismatch.gz') if wrong else path
    if publish or wrong:atomic_bytes(dest,gzip.compress(packed(ledger).encode(),mtime=0))
    if wrong:raise ValueError((KEY,lv,wrong[:8]))
    return ledger


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',type=Path);p.add_argument('--levels',nargs='+',type=int,required=True);p.add_argument('--panel',choices=('on','off'));v=p.parse_args()
    for lv in v.levels:
        doc=official(v.stage,lv,v.panel or 'on',v.panel is None)
        if v.panel:print(packed({'panel':doc['after'],'special':doc['after_special'],'transport':doc['transport_after']}),flush=True)
        else:print('controlled EFA',lv,flush=True)
