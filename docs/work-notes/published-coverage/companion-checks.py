"""Finite, source-qualified Tamer, Lorehold and revised Ranger witnesses. No ranks are fitted."""
from collections import Counter,defaultdict
from dataclasses import dataclass
from fractions import Fraction as F
from functools import cache
from pathlib import Path
import csv,gzip,hashlib,io,json,math,re

HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
TAMER=ROOT/"5etools-homebrew/collection/Loot Tavern; Heliana's Guide To Monster Hunting.json"
XMM=ROOT/"5etools-src/data/bestiary/bestiary-xmm.json"
STRIX=ROOT/"5etools-unearthed-arcana/subclass/Unearthed Arcana 2021 - Mages of Strixhaven.json"
RANGER=next((ROOT/'5etools-unearthed-arcana').rglob('*The Ranger, Revised*.json'),None) or next((ROOT/'5etools-unearthed-arcana').rglob('*Ranger Revised*.json'),None)
ROSTER=('Dryad','Pseudodragon','Air Elemental')
SIZE={'Tiny':0,'Small':1,'Medium':2,'Large':3,'Huge':4,'Gargantuan':5,'T':0,'S':1,'M':2,'L':3,'H':4,'G':5}
CR=lambda x:F(str(x).replace('½','1/2').replace('¼','1/4').replace('⅛','1/8'))
def load(f):return json.loads(f.read_text('utf-8-sig'))
def walk(x):
    if isinstance(x,dict):
        yield x
        for v in x.values():yield from walk(v)
    if isinstance(x,list):
        for o in x:yield from walk(o)
def whole(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def write(name,cols,rows):
    stream=io.StringIO(newline='');writer=csv.writer(stream,lineterminator='\n');writer.writerow(cols);writer.writerows(rows)
    data=stream.getvalue().encode('utf-8-sig');dest=HERE/name
    if name.endswith('.gz'):data=gzip.compress(data,mtime=0,compresslevel=6)
    if not dest.exists() or dest.read_bytes()!=data:dest.write_bytes(data)
@cache
def materials():
    data=load(TAMER);m={r['name']:r for r in load(XMM)['monster']};f={r['name']:r for r in data['classFeature'] if r['className']=='Tamer'}
    table=next(z['rows'] for z in walk(f['Tamer Companion Summary']) if z.get('type')=='table')
    subclass={r['name']:r for r in data['subclassFeature'] if r['className']=='Tamer' and r['subclassShortName']=='Leader'}
    return m,f,table,subclass

def limits(l):
    row=materials()[2][l-1];assert row[0]==l
    return row[1],SIZE[row[2]],CR(row[3])
def native_pb(cr):return max(2,2+(max(1,int(cr))-1)//4)
def body(l,name,attack_name):
    mm,feats,table,subs=materials();r=mm[name];cr=CR(r['cr']);assert cr<=limits(l)[2] and SIZE[r['size'][0]]<=limits(l)[1]
    typ=r['type'];assert not(isinstance(typ,dict) and (typ.get('swarmSize') or typ.get('type') in ('humanoid','giant'))) and typ not in ('humanoid','giant')
    training,extra_hd=map(int,table[l-1][4+(0 if cr<=F(1,2) else int(cr))].split('/'))
    # These are stable companions with scouting/noncombat training. Every
    # improvement is assigned, with ability scores capped; no unbought damage.
    stats={k:r[k] for k in ('str','dex','con','int','wis','cha')};ups=Counter()
    for _ in range(training):
        which=next(k for k in ('int','str','wis') if stats[k]<20)
        stats[which]+=1;ups[which]+=1
    assert all(stats[k]==r[k] for k in ('dex','cha','con'))
    hd=int(re.search(r'd(\d+)',r['hp']['formula'])[1]);con=(stats['con']-10)//2
    fixed_hd=hd//2+1
    hp=r['hp']['average']+extra_hd*max(0,fixed_hd+con)
    spell=next(t for t in r['action'] if t['name']==attack_name);txt=' '.join(spell['entries'])
    b=int(re.search(r'\{@hit (\d+)',txt)[1]);j=re.search(r'\{@damage (\d+)d(\d+)(?:\s*\+\s*(\d+))?}',txt)
    n,die,flat=(int(j[1]),int(j[2]),int(j[3] or 0)) if j else (0,1,1)
    assert j or re.search(r'\{@h}\s*1 ',txt)
    hit=b-native_pb(cr)+2+(l-1)//4
    damageType={'Vine Lash':'slashing','Thorn Burst':'piercing','Bite':'piercing','Thunderous Slam':'thunder','Faerie Dust':'radiant','Enchanting Bow':'piercing','Needle Sword':'piercing'}[attack_name]
    count=2 if l>=5 and name in ('Pseudodragon','Air Elemental') and 'two' in str(next(v for v in r['action'] if v['name']=='Multiattack')['entries']).lower() else 1
    if name=='Dryad':
        assert 'Spellcasting' in str(next(v for v in r['action'] if v['name']=='Multiattack')['entries']);count=1
    return dict(name=name,level=l,cr=str(cr),size=r['size'][0],training=training,improvements=dict(ups),extraHD=extra_hd,HD=hd,con=con,extraHDFace=fixed_hd,hp=hp,
                meanHP=r['hp']['average']+extra_hd*((hd+1)/2+con),armor=r['ac'][0],nativeBonus=b,hit=hit,n=n,die=die,flat=flat,
                pname=attack_name,type=damageType,attacks=count,nominalVesselGP=int(100*cr),speed=r['speed'])
@cache
def official_owner(l):
    f=ROOT/f'tmp/published-coverage/release/level-{l}.json.gz'
    ds=json.loads(gzip.decompress(f.read_bytes()));k=next(k for k in ds['families'] if k.startswith('base:Tamer/'))
    rows={n for win in ds['families'][k] for stock in win for ids,q in stock for n in ids}
    p=next(ds['profiles'][i] for i in rows if ds['profiles'][i].get('mode')=='作战' and ds['profiles'][i].get('publication'))
    w=p['publication']['weapon'][0];assert p['publication']['chassis']['pet']['name']=='Dryad' and p['atts']==1
    bow=next(r for r in load(ROOT/'5etools-src/data/items-base.json')['baseitem'] if r['name']=='Shortbow' and r['source']=='XPHB')
    assert bow.get('weaponCategory')=='simple' and bow.get('dmg1')=='1d6' and w['dice']==1 and w['die']==6
    return dict(name='主人',level=l,hit=w['hit'],n=w['dice'],die=w['die'],flat=w['flat'],type='piercing',attacks=p['atts'],pname='Shortbow',characterHash=whole(f))
@cache
def dice(n,d):
    seq={0:1}
    for _ in range(n):
        tmp=Counter()
        for old,paths in seq.items():
            for face in range(1,d+1):tmp[old+face]+=paths
        seq=tmp
    return seq
@cache
def attack_distribution(ac,hit,n,faces,flat,edge):
    side=Counter()
    for i in range(1,21):
        for j in range(1,21) if edge else [i]:
            r=max(i,j) if edge else i;side[2 if r==20 else 1 if r!=1 and r+hit>=ac else 0]+=1
    total=sum(side.values());dist=defaultdict(float)
    for k,ways in side.items():
        if k==0:dist[0]+=ways/total;continue
        for value,dpaths in dice(k*n,faces).items():
            dist[value+flat]+=(ways/total)*dpaths/(faces**(k*n))
    assert abs(sum(dist.values())-1)<1e-12
    return tuple(sorted(dist.items()))
def score_attack(states,die,maxhp,count=2):
    updated=defaultdict(float);earned=0.;budget=maxhp*count
    for s,p in states.items():
        room=0 if s==budget else maxhp-(s%maxhp)
        for raw,q in die:
            cut=min(raw,room);updated[s+cut]+=p*q;earned+=p*q*cut
    return updated,earned
def do_scenario(name,l,kind,who,surge=False,no_alpha=False,lost=None):
    mm=materials()[0];foe=mm['Iron Golem'];ac=int(foe['ac'][0]);hp=foe['hp']['average'];assert ac==20 and hp==252
    bodies={n:body(l,n,{'Dryad':'Vine Lash','Pseudodragon':'Bite','Air Elemental':'Thunderous Slam'}[n]) for n in who}
    owner=official_owner(l);allcards={'主人':owner,**bodies}
    assert len(who)==len(set(who)) and len(who)<=limits(l)[0]
    horizon=3 if l==14 else 11;states={0:1.};cumulative=Counter();trace=[];surges=Counter()
    owner_main=Counter();owner_ba=Counter();a_used=0
    for turn in range(1,horizon+1):
        events=[];commands=[];dodge=[];cost=[];active=list(who)
        if lost and turn>=lost[1]:active=[n for n in active if n!=lost[0]]
        if kind=='single':
            if l==20 and turn==1:cost.append('主动作召树精')
            else:cost.append('主动作主人短弓');events.append(('主人',False))
            commands=['Dryad'];cost.append('附赠指挥树精')
        elif kind=='combo':
            assert l==14 and len(who)==2
            if turn==1:cost.append('主动作Combo召第二伙伴，长休一次')
            else:cost.append('主动作主人短弓');events.append(('主人',False))
            cost.append('附赠同时指挥两只');commands=active
        elif turn==1:
            cost.append('主动作群召，长休一次');first='Air Elemental' if 'Air Elemental' in active else 'Dryad'
            if no_alpha:commands=[first];cost.append('附赠只指挥一只')
            else:
                second='Dryad' if first!='Dryad' else 'Pseudodragon'
                commands=[first,second];a_used+=1;cost.append('一次Alpha随召出指挥一只，附赠指挥另一只')
            dodge=[n for n in active if n not in commands]
        elif turn<=10:cost.append('主动作同时指挥现存伙伴');commands=active
        else:cost.append('其余回器皿，仅树精留场；本人不能移动或采取动作／附赠');dodge=['Dryad']
        if not commands and turn<=10:raise AssertionError((name,turn))
        order=[n for n in ('Dryad','Pseudodragon','Air Elemental') if n in commands]
        # Combo targets one visible golem. The level-14 three-round witness
        # cannot drop that golem even with all attacks critical at maximum.
        adv=kind=='combo'
        for target in order:
            events.extend([(target,adv)]*bodies[target]['attacks'])
            # Distinct creatures, one extra action that turn, actual paid short-rest charge.
            schedule=({'Dryad':(2,) if kind=='combo' else (1,),'Pseudodragon':(1,)} if l==14 else
                {'Dryad':(3,6),'Pseudodragon':(4,7),'Air Elemental':(2,5)})
            if l>=18 and surge=='shared' and kind=='horde':schedule={'Air Elemental':(2,5)}
            if surge and turn in schedule.get(target,()):
                surges[target]+=1;assert surges[target]<=(2 if l>=18 else 1)
                cost.append(target+'消耗自己的伙伴额外行动');events.extend([(target,adv)]*bodies[target]['attacks'])
        assert events.count(('主人',False))<=1
        per=Counter();swings=Counter()
        for origin,advantage in events:
            w=allcards[origin];assert w['type'] not in foe.get('resist',[]) and w['type'] not in foe.get('immune',[])
            fd=attack_distribution(ac,w['hit'],w['n'],w['die'],w['flat'],advantage)
            states,added=score_attack(states,fd,hp)
            per[origin]+=added;swings[origin]+=1
        cumulative.update(per)
        expected=sum(probability*applied for applied,probability in states.items())
        assert abs(sum(cumulative.values())-expected)<1e-7 and abs(sum(states.values())-1)<1e-10
        if kind=='combo':assert max(states)<hp
        body_total=sum(v for k,v in per.items() if k!='主人')
        trace.append((name,turn,' / '.join(cost),' / '.join(commands),' / '.join(dodge),swings['主人'],swings['Dryad'],swings['Pseudodragon'],swings['Air Elemental'],per['主人'],per['Dryad'],per['Pseudodragon'],per['Air Elemental'],body_total,expected))
        if '主动作主人短弓' in cost:owner_main['shortbow']+=1
        if any('附赠' in t and '不能' not in t for t in cost):owner_ba['command']+=1
    return (name,l,horizon,kind,' / '.join(who),a_used,sum(surges.values()),owner_main['shortbow'],owner_ba['command'],cumulative['主人'],sum(cumulative[n] for n in who),sum(cumulative.values())),trace

def export():
    mm,features,tb,subs=materials()
    assert '100' not in str(features['Summon the Horde']['entries']) and 'up to three' in str(features['Summon the Horde']['entries'])
    assert all(n in subs for n in ('Companion Surge I','Companion Surge II','Combo',"Leader's Fortitude"))
    def eligible(l,name):
        m=mm[name];return CR(m['cr'])<=limits(l)[2] and SIZE[m['size'][0]]<=limits(l)[1]
    assert eligible(1,'Pseudodragon') and not eligible(4,'Dryad') and eligible(5,'Dryad') and not eligible(15,'Air Elemental') and eligible(16,'Air Elemental')
    assert limits(14)[0]==4 and limits(20)[0]==6
    bodyset=[]
    for lv in (14,20):
        for n in ROSTER:
            if eligible(lv,n):bodyset.append(body(lv,n,{'Dryad':'Vine Lash','Pseudodragon':'Bite','Air Elemental':'Thunderous Slam'}[n]))
    write('companion-checks.bodies.csv',['等级','生物','CR','尺寸','普通攻击','原生加值','驯兽后命中','攻击骰','固定加值','单次动作攻击数','训练次数','已用确定选择','附加生命骰数','HP具体可掷见证','HP掷骰期望','AC','器皿最低价gp'],((m['level'],m['name'],m['cr'],m['size'],m['pname'],m['nativeBonus'],m['hit'],f"{m['n']}d{m['die']}",m['flat'],m['attacks'],m['training'],str(m['improvements']),m['extraHD'],m['hp'],m['meanHP'],m['armor'],m['nominalVesselGP']) for m in bodyset))
    schedules=[
        ('T14已部署树精，三轮单伙伴',14,'single',('Dryad',),False),
        ('T14领袖，已部署树精、一次树精追加行动',14,'single',('Dryad',),True),
        ('T14领袖，实有两只，启动Combo',14,'combo',('Dryad','Pseudodragon'),False),
        ('T14领袖，Combo与各一次追加行动',14,'combo',('Dryad','Pseudodragon'),True),
        ('T20常规仅树精，从未部署起步',20,'single',('Dryad',),False),
        ('T20无第三契约，群召树精与伪龙',20,'horde',('Dryad','Pseudodragon'),False),
        ('T20三份实物群召',20,'horde',ROSTER,False),
        ('T20三份实物群召，首轮不花Alpha',20,'horde',ROSTER,False,True),
        ('T20三份实物群召，气元素第4轮前失去战斗力',20,'horde',ROSTER,False,False,('Air Elemental',4)),
        ('T20领袖单树精，2次追加行动',20,'single',('Dryad',),True),
        ('T20领袖三份实物群召，中央合计2次追加行动',20,'horde',ROSTER,'shared'),
        ('T20领袖三份实物群召，宽读每只2次追加行动',20,'horde',ROSTER,True),
    ]
    totals=[];rounds=[]
    for args in schedules:
        a,b=do_scenario(*args);totals.append(a);rounds.extend(b)
    write('companion-checks.horde.csv',['情形','等级','结算轮数','战术','实际在册','Alpha使用数','按伙伴支付的额外行动总数','主人用短弓的主动作数','用于指挥的BA数','主人有效HP','伙伴有效HP','全程有效HP'],totals)
    write('companion-checks.turns.csv.gz',['情形','轮','主/附赠与消耗','获指令伙伴','默认闪避','主人攻击数','树精攻击数','伪龙攻击数','气元素攻击数','主人有效HP','树精有效HP','伪龙有效HP','气元素有效HP','伙伴当轮有效HP','累计有效HP'],rounds)
    records={'print':ROSTER,'sourceSHA256':{str(p.relative_to(ROOT)):whole(p) for p in (TAMER,XMM,STRIX) if p.is_file()},
        'owner':{str(l):official_owner(l) for l in (14,20)},'target':{'name':'Iron Golem','source':'XMM','ac':20,'maxHP':252,'count':2},'bodies':bodyset}
    if RANGER:records['sourceSHA256'][str(RANGER.relative_to(ROOT))]=whole(RANGER)
    (HERE/'companion-checks.source.json').write_text(json.dumps(records,ensure_ascii=False,sort_keys=True,indent=2)+'\n','utf8')
    print('validated named captures,',len(totals),'scenarios,',len(rounds),'rounds,',len(bodyset),'body cards')
    for r in totals:print(r[0],round(r[-3],4),round(r[-2],4),round(r[-1],4))
if __name__=='__main__':export()

