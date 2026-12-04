"""Match actual published adversaries to the threat intensity of a paired field; preserve every printed statistic."""
from functools import cache
from fractions import Fraction
from collections import Counter,defaultdict
import math,re,json,gzip
from library import HERE,ROOT,plain,write,DATA,load
from books import archive
BOOK={
 'middleEarth':('TLotRR',),'wickermoor':('CrookedMoon24',),'obojima':('ObojimaTalesYatamon','ObojimaTallGrass'),
 'drakkenheim':('GuideDrakkenheim','DungeonsDrakkenheim','MonstersOfDrakkenheim'),
 'mythos':('CthulhuTorchlight',),'etharis':('GrimHollowCG24','GrimHollowPG24','GrimHollowLairsEtharis'),
 'northlands':('NorthlandsWorldbook',),'humblewood':('HumblewoodCampaignSetting','HumblewoodTales'),
 'shadow':('BookOfEbonTides',),'hunt':('HelianasGuidetoMonsterHunting',),
 'night':('BoundByBlood',),'arcavios':('SCC',),'eberron':('ERLW','ExploringEberron24'),
 'bilgewater':('LoRDToB',),'ravenloft':('RHW','VRGR'),'exandria':('EGW','TalDoreiCampaignSettingReborn'),
 'krynn':('DSotDQ',),'azeroth':('WoW','ICC')}
REFERENCE=[['Goblin','Bugbear','Ghoul','Cultist','Animated Armor'],['Orog','Hobgoblin','Gargoyle','Thayan Warrior','Shield Guardian'],
 ['Mind Flayer','Fire Giant','Gibbering Mouther','Iron Golem','Behir'],['Lich','Death Knight','Pit Fiend','Horned Devil','Glabrezu']]
def flatten(x):return ' '.join(x) if isinstance(x,list) and all(isinstance(z,str) for z in x) else str(x)
def number_cr(x):
    if isinstance(x,dict):x=x.get('cr')
    try:return float(Fraction(x))
    except (TypeError,ValueError,ZeroDivisionError):return None
def compact(r):
    if r.get('_copy') or r.get('isNamedCreature') or r.get('isNpc') or r.get('isNPC'):return None
    if 'hp' not in r or not isinstance(r['hp'].get('average'),int) or not r.get('ac'):return None
    cr=number_cr(r.get('cr'));ac=r['ac'][0]
    if isinstance(ac,dict):ac=ac.get('ac')
    if cr is None or not isinstance(ac,(int,float)) or not ac or r['hp']['average']<=0:return None
    ty=r.get('type');ty=ty.get('type') if isinstance(ty,dict) else ty
    if not ty or 'G' in r.get('alignment',[]):return None
    # Humanoid opponents require an adversarial printed archetype or a keyed foe;
    # ordinary local informants and named allies do not fill those encounters.
    if ty=='humanoid' and not ('E' in r.get('alignment',[]) or re.search(r'goblin|orc|raider|bandit|brigand|outlaw|reaver|cultist|ambusher|thug|troll|thayan',r['name'],re.I)):return None
    actions=[];multi=''
    for a in r.get('action',[]):
        t=flatten(a.get('entries',[]))
        if 'multiattack' in a.get('name','').lower():multi=plain(a.get('entries',[])).lower();continue
        hit=re.search(r'\{@hit ([+-]?\d+)\}',t)
        if not hit:continue
        q=t.split('{@h}',1)[-1].split(' or ')[0]
        dice=[[int(n),int(d),int((flat or '0').replace(' ',''))] for n,d,flat in re.findall(r'\{@damage (\d+)d(\d+)(\s*[+-]\s*\d+)?\}',q)]
        if not dice:continue
        if 'plus' not in q.lower():dice=dice[:1]
        actions.append((a['name'],int(hit[1]),dice[:2],q))
    if not actions:return None
    attack,mod,ds,txt=max(actions,key=lambda z:sum(n*(d+1)/2+f for n,d,f in z[2]))
    swings=1
    if multi:
        for n,k in (('two',2),('three',3),('four',4)):
            if re.search(r'\b'+n+r' (?:\w+ ){0,2}attacks?',multi) and not re.search(r'one (?:with|bite|claw)',multi):swings=k;break
    damage_types='fire cold necrotic radiant psychic thunder poison force lightning acid slashing bludgeoning piercing'.split()
    first_type=re.search(r'\b('+'|'.join(damage_types)+r')\s+damage',txt,re.I)
    spell_type=first_type[1].lower() if first_type else 'bludgeoning'
    stats='str dex con int wis cha'.split()
    def types(k):
        base=[x for x in r.get(k,[]) if isinstance(x,str)]
        if any(isinstance(x,dict) and 'nonmagical' in str(x).lower() for x in r.get(k,[])):base.append('mundane')
        return base
    lr=re.search(r'Legendary Resistance \((\d+)',str(r.get('trait',[])))
    try:saves=[int(r.get('save',{}).get(a,(r.get(a,10)-10)//2)) for a in stats]
    except (TypeError,ValueError):return None
    ini=r.get('initiative',{});ini=ini if isinstance(ini,dict) else {}
    init=(r.get('dex',10)-10)//2+int(ini.get('proficiency',0))*max(2,2+(int(cr)-1)//4)+int(ini.get('bonus',0))
    return dict(name='@'+r['source']+'/'+r['name'],source=r['source'],printed=r['name'],hp=r['hp']['average'],ac=ac,cr=cr,type=ty,init=init,
                initEdge=ini.get('advantageMode',''),save=saves,lr=int(lr[1]) if lr else 0,
                mr='Magic Resistance' in str(r.get('trait',[])),immune=types('immune'),resist=types('resist'),condition=types('conditionImmune'),
                attack=attack,hit=mod,dice=ds,swings=swings,printedType=spell_type)
@cache
def threat_data(frozen=False):
    from reference_fixtures import load_fixed
    return printed_threats(load_fixed('world.json.gz')['monsters'])

def printed_threats(standard):
    books=archive()[0];monsters={};byenv={};record=[]
    for env,sources in BOOK.items():
        pool={}
        for src in sources:
            for (kind,n,_,_),(r,p) in books.get(src,{}).items():
                if kind!='monster':continue
                m=compact(r)
                if m:pool[m['name']]=m
        envrows=[]
        for t,names in enumerate(REFERENCE,1):
            if env=='middleEarth' and t>2:envrows.append([]);continue
            used=Counter();selected=[]
            for j,n in enumerate(names):
                ref=standard[n];cr=ref['cr'];hp=ref['hp']
                def penalty(m):
                    return abs(math.log((m['cr']+.25)/(cr+.25)))*1.5+abs(math.log(m['hp']/hp))+.30*used[m['name']]
                fit=[m for m in pool.values() if .48<=(m['cr']+.5)/(cr+.5)<=1.85 and .45<=m['hp']/hp<=2.]
                preferred=min(fit,key=lambda m:(penalty(m),m['name'])) if fit else None
                if preferred:
                    person=preferred['name'];monsters[person]=preferred;used[person]+=1;x=preferred
                else:person=n;x=ref
                selected.append(person);record.append((env,t,'ABCDE'[j],n,person,x['source'],x['cr'],x['hp'],x['ac'],x['hit'],x['attack'],x['swings'],'原出版数据块' if preferred else '缺匹配强度，用已校准同档压力'))
            envrows.append(selected)
        byenv[env]=envrows
    return monsters,byenv,record
def attach(world):
    mons,sites,rows=printed_threats(world['monsters']);world['monsters'].update(mons);world['settingThreats']=sites;return world
def export():
    m,s,rs=threat_data();write('setting-threats.csv',['环境','Tier','日','原强度对照','实际对手','出版源','CR','生命','AC','命中','普通攻击','普通攻击数','性质'],rs);print(len(m),'printed statblocks for',len(rs),'field slots')
if __name__=='__main__':export()
