"""Audit licensed books against actual saved character cards. Only Summer Winds gets a new trial."""
from collections import Counter,defaultdict
from functools import cache
from fractions import Fraction as F
from pathlib import Path
import argparse,csv,gzip,hashlib,io,json,math,re,sys
from library import HERE,ROOT,TMP,DATA,load,catalogue,read,write,plain,sha,rel
from books import archive,optional_shelves,book_spells,assets,scope
from casting_book import grant_rows,branches,legal_list,base_subject
from dpr.resource_matrix.model import spell_data
from character_spells import BOOK_CHOICES
from equipment_books import attune_ok,items_for
from spell_actions import for_spell

WIND='Summer Winds';CROOKED='CrookedMoon24'
RELATED=' [关联出版物]'
DIRECT=('item','baseitem','magicvariant','spell')
PRIMARIES=(
 ('亲印同书2环群疗','CrookedMoon24','spell','Summer Winds','盟友位于同一15尺锥；2环起每环以上加2d6；只另伤敌对不死。'),
 ('同书替代门槛','Magus2024','spell','Give Life','原始类表属于德鲁伊；不能仅因为魔战士出自此书就授予，另查特性。'),
 ('术者以血量换队友急救','ObojimaTallGrass','spell','Gift','30尺、1环、主动作；术者自损1d20死灵，目标只恢复实际所受量。'),
 ('混合伤害与治疗','CrookedMoon24','spell','Crimson Harvest','3环、15尺；必须实际伤到至少一只小型或更大的生物，才可恢复一个可见者。'),
 ('条件复生','SGEHPP','spell','Marrow Transplant','4环、消耗300gp钻石、两目标均须有骨；远程法术命中才有治疗或一分钟内复生。'),
 ('地理限制的全队交通','ObojimaTallGrass','spell','Create Spirit Train Stop','付50gp一次性材料及1分钟，知道永久站编号，另行花1小时路程。'),
 ('有限遮挡内运送多人','ObojimaTalesYatamon','spell','Taxi Service','3环主动作，沿120尺直线接走距线5尺内的自愿中型或更小生物。遇1尺石、土或木，1寸金属，或薄铅板就会停下。'),
 ('敌友换位','HelianasGuidetoMonsterHunting','spell','Switcheroo','3环、90尺、可见大型或更小目标；自愿者可放弃魅力豁免，两端容不下即失败。'),
 ('指定场合的直接伤害','BookOfEbonTides','spell','Life Drain','6环，90尺内15尺范围，核对目标类型、有效伤害及溢出治疗。'),
 ('战局行动','GrimHollowPG24','spell','Blood Rush','附赠施展、只给自己，扣实际生命骰；不能让远处一名倒地者起身。'),
 ('稀有一次性体力与动作','ObojimaTallGrass','item','Island Nectar','稀有，无同调；BA饮下最多恢复100HP，可同次近战一次、放单目标法术或移动三选一。'),
 ('医疗物资','ObojimaTallGrass','item','Essence of the River Spirit','非普通无同调；须有小水池，浸泡10分钟，最多六生物，一小时或用尽后失效。'),
 ('回血与解除有别','ObojimaTallGrass','item','Potion of Holistic Wellness','非普通无同调，一份消耗品，4d8+4并处理除擒抱、倒地、束缚以外的状态。'),
 ('游击与减伤','GriffonsSaddlebag2','item','Monarch Mantle','稀有，需同调。BA飞30尺到本回合结束；另用反应和1充能减半一次实际命中，再瞬移15尺。'),
 ('长线补给','NorthlandsWorldbook','item',"Einherjar's Drinking Horn",'非普通无同调。魔法动作与1充能提供一天营养，花6充能才可降1力竭，另有限制。'),
 ('同一对象的区域控制','24GriffonsSaddlebag1','item','Boreal Pendant','稀有且同调；催眠图纹实际花3充能、DC15，最后一充可能使物件暂时失效。'),
 ('多次可恢复的短距飞行','24GriffonsSaddlebag1','item','Bird of a Feather (Uncommon)','非普通无同调，动作、专注、20尺飞行与200磅载重；受到任意伤害立刻中止，冷却1d4小时。'),
 )

def group(s):
    return ('合作' in s.group or s.group=='EGW对照') and not s.mapped

def permissions():
    subjects=catalogue()[0];access=defaultdict(dict)
    for key,s in subjects.items():
        if not group(s):continue
        regular=optional_shelves(s);optional=optional_shelves(s,True)
        for b in regular:access[b][key]='同书'
        for b in optional-regular:
            access[b].setdefault(key,'关联')
    return subjects,access

@cache
def class_grants(key):
    s=catalogue()[0][key]
    return {n for branch in branches(s) for _,kind,n in grant_rows(key,branch)}

@cache
def own_lists(key,linked):
    s=catalogue()[0][key];names=set(legal_list(key,'',linked))
    cl=base_subject(s.cls)
    # If extra spellcasting is from a foreign class but the converter did not
    # register it in spell.classes, core spell_shelf can still be available.
    for n in cl.obj.get('classSpells',[]):
        if isinstance(n,str):names.add(n.split('|')[0].strip().casefold())
    return names|{n.casefold() for n in names if isinstance(n,str)}


def parsefile(path):
    b=path.read_bytes()
    return json.loads(gzip.decompress(b)),hashlib.sha256(b).hexdigest()

def init_seen():
    return {'ready':set(),'flex':set(),'ritual':set(),'rays':set(),'equipped':set(),'levels':set(),'hasSlots':False,'maxRank':0,'pockets':set()}

@cache
def legal_pockets(cls,lv,held,book_rarity,book_att):
    from gear import item,ITEMS,occupied,attunement
    actual=tuple(k for k in held if k in ITEMS)
    used=occupied(actual)+book_att;cap=attunement(cls,lv)
    native=('jug','stones','gloves','soft','wings','ring','refund','pearl','web','sharp','airgem','watergem','firegem','earthgem','censer','brazier','cube','helm') if cls=='Artificer' else ()
    choices={(item(k)['rarity'],cap-used+bool(item(k).get('reqAttune'))) for k in actual if k not in native}
    if book_rarity:choices.add((book_rarity,cap-used+book_att))
    return choices

@cache
def generated_subclass_permissions():
    raw=load(DATA/'generated/gendata-spell-source-lookup.json')
    out=defaultdict(set)
    for book,shelf in raw.items():
        for nm,meta in shelf.items():
            for baseSource,byClass in meta.get('subclass',{}).items():
                for cls,byBook in byClass.items():
                    for source,byName in byBook.items():
                        for short,r in byName.items():
                            out[book,nm].add((cls,source,short))
    return out

def special_owner(r,s):
    mark=(s.cls,s.source,s.obj.get('shortName',''))
    if mark in generated_subclass_permissions().get((r['source'].casefold(),r['name'].casefold()),()):return True
    for entry in r.get('classes',{}).get('fromSubclass',[]):
        c=entry.get('class',{});sub=entry.get('subclass',{})
        if c.get('name')==s.cls and sub.get('source')==s.source and (sub.get('name')==s.name or sub.get('shortName')==s.obj.get('shortName')):return True
    return False

def compact_snapshots(subjects,access):
    seen=defaultdict(init_seen);family_coverage={};manifest=[];wind=[];selected=defaultdict(set)
    wanted={k for d in access.values() for k in d}
    for s in subjects.values():
        if s.mapped and subjects.get(s.mapped) and group(subjects[s.mapped]):
            wanted.add(s.key)
    for lv in range(1,21):
        observed=set()
        for folder,admit in (('warlord-final',lambda k:k.startswith(('Warlord/','base:Warlord/'))),
                             ('release',lambda k:True),('official',lambda k:k.endswith('/EGW'))):
            file=TMP/folder/f'level-{lv}.json.gz'
            if not file.exists():continue
            if folder=='official' and all((k,False) in observed for k in wanted if k.endswith('/EGW')):continue
            obj,h=parsefile(file);manifest.append((lv,folder,h,len(obj['families'])))
            profiles=obj['profiles']
            for identity,windows in obj['families'].items():
                key=identity.removesuffix(RELATED);pair=identity!=key
                if key not in wanted or not admit(key) or (key,pair) in observed:continue
                observed.add((key,pair));s=subjects[key]
                dest=seen[key,pair];dest['levels'].add(lv)
                ids={i for win in windows for stock in win for indices,w in stock if w>0 for i in indices}
                for i in ids:
                    p=profiles[i];pub=p.get('publication',{})
                    unlocked=p.get('slots',[]);top=max((i for i,x in enumerate(unlocked,1) if x),default=0)
                    if p.get('cls')=='Warlock' and lv>=11:top=max(top,6+sum(lv>=k for k in (13,15,17)))
                    dest['hasSlots']|=top>0;dest['maxRank']=max(dest['maxRank'],top)
                    ready=(*p.get('known',()),*p.get('free',()),*p.get('arcanum',()),*p.get('mastery',()),*pub.get('innateKnown',()),*pub.get('cantrip',()))
                    dest['ready'].update(ready);dest['ritual'].update(p.get('ritual',()))
                    dest['flex'].update((*p.get('flex',()),*p.get('shortBook',()),*p.get('longBook',())))
                    dest['rays'].update((r.get('source'),r.get('name')) for r in pub.get('rays',()))
                    e=pub.get('equipment')
                    if e:dest['equipped'].add((e.get('book'),e['name']))
                    dest['pockets'].update(legal_pockets(s.cls,lv,tuple(p.get('gear',())),e.get('rarity','') if e else '',int(bool(e and e.get('att')))))
                if s.book==CROOKED and (s.cls in ('Cleric','Druid','Paladin','Ranger') or s.mapped) and not pair:
                    for wi,win in enumerate(windows):
                        # Do not equate a flexible shelf entry with a prepared
                        # action. These are separate exposures by named window.
                        count=0;prepared=0;flexed=0;norm=0;wr=0;wf=0
                        for stock,draw in enumerate(win):
                            stock_w=obj['gearWeights'][stock]
                            if isinstance(stock_w,list):stock_w=stock_w[0]/stock_w[1]
                            for indices,w in draw:
                                if not indices or not w:continue
                                for i in indices:
                                    pr=profiles[i];mass=float(w)*stock_w/len(indices);norm+=mass;count+=1
                                    a=WIND in set(pr.get('known',()))|set(pr.get('free',()))
                                    b=WIND in set(pr.get('flex',()))|set(pr.get('shortBook',()))|set(pr.get('longBook',()))
                                    prepared+=a;flexed+=b;wr+=a*mass;wf+=b*mass
                        if norm>0:wind.append((key,lv,wi,count,prepared,flexed,round(wr/norm,8),round(wf/norm,8)))
            del profiles,obj
        family_coverage[lv]=len(observed)
    write('book-extra-card-snapshots.csv',['等级','计算输入','SHA256','输入中身份键'],manifest)
    write('book-extra-summer-prepared.csv',['身份','等级','准备窗口','构筑格数','已固定准备格','换备架可见格','按既有配置及装备权重的准备份额','相应换备架份额'],wind)
    return seen

TARGETS=re.compile(r'\b(?:you|the target|a creature|creatures|allies|the drinker|they|each target|it|the wearer|the recipient) (?:also |can )?(?:regain(?:s)?|restore(?:s)?) (?:a number of (?:hit points|hp)|(?:up to )?(?:\d+(?:d\d+)?|hit points? equal to).{0,68}?(?:hit points|hp)\b)|\breturn(?:s)? to life(?: with)?|regains? (?:hit points|hp) equal to',re.I)
DAMAGE=re.compile(r'\b(?:takes?|deal(?:s|ing)?|taking|inflicts?|add) .{0,22}?(?:\d+d\d+|an? extra \d+).{0,40}?\bdamage\b',re.I)
TRAVEL=re.compile(r'\b(?:teleport|fly speed|flying speed|burrow speed|flying movement|walk through|pass through|passwall|water breathing|portal|see through|through solid|across planes|through objects|locate object|locate creature|opens? (?:the |a )?lock|truesight|knock spell|use your senses|at any distance|regardless of distance)\b',re.I)
ACTION=re.compile(r'\b(?:additional|extra) (?:action|attack)|as part of (?:the |that |this |the same |its |your )?(?:bonus |magic )?action|uses? (?:its|their) reaction to|use your reaction to (?:cast|make|reduce|teleport|move)|without (?:using|taking|requiring) (?:a|an|your) (?:bonus )?action|regain (?:one|an?|\d+) expended (?:use|spell slot)|cast.{0,24} without (?:expending|requiring) a spell slot',re.I)

def classified(r):
    t=plain(r.get('entries',[]))
    return tuple(n for n,v in (
        ('治疗或复生',bool(TARGETS.search(t)) or 'HL' in r.get('miscTags',[])),
        ('伤害',bool(DAMAGE.search(t)) or bool(r.get('damageInflict'))),
        ('移动情报或绕障',bool(TRAVEL.search(t))),
        ('新动作或资源机会',bool(ACTION.search(t)))
    ) if v)

def cost_text(r):
    c=r.get('components',{}).get('m')
    if isinstance(c,dict):return f"{c.get('cost',0)/100:g}gp，"+('消耗' if c.get('consume') else '持有')
    return '普通材料' if c else '—'

@cache
def normalized_native_sig(name):
    rec=spell_data().get(name)
    if not rec:return None
    return (rec[0]['source'],rec[0]['level'],plain(rec[0].get('entries',[])).casefold())

@cache
def actual_items_rule(shelf):
    return {n for (typ,n,own,cl),(r,path) in archive()[0].get(shelf,{}).items() if typ in ('item','magicvariant','baseitem')}

def item_gate(book,kind,r,permits,seen,subjects):
    rarity=r.get('rarity','')
    typ=(r.get('type') or '').split('|')[0]
    valid_rarity=rarity in ('common','uncommon','rare','very rare','legendary')
    if not valid_rarity:return False,'非标准魔法稀有度','普通装备、无标准稀有度或神器'
    req=r.get('reqAttune')
    if isinstance(req,str) and any(v in req.casefold() for v in ('alignment','of good','of evil','missing','strength','dexterity','intelligence','wisdom','charisma','orc','elf','dwarf','first age')):
        return False,'身份门槛','属性、阵营、身体或种族等资格未由该表证明'
    if r.get('_copy') and not r.get('entries'):return False,'复制条文','需展开上游复制正文'
    compatible=[k for k,style in permits.items() if attune_ok(r,subjects[k].cls)]
    if not compatible:return False,'身份门槛','当前本书持有人无已证同调入口'
    # A paid acquisition must be possible in an actual equal-rarity pocket:
    # the diagnostic checks a displacement, never free extra gear or the whole shop.
    for k in compatible:
        linked=permits[k]=='关联';d=seen.get((k,linked))
        if not d:continue
        for pocket,free in d['pockets']:
            if pocket==rarity and free>=int(bool(req)):
                if kind=='magicvariant' or typ in ('LA','MA','HA','S','M','R') or r.get('weaponCategory') or r.get('requires'):
                    return False,'训练与实物','有同稀有度配发，所需实物、训练与穿戴要逐卡核'
                return True,'库存可容纳','有同稀有度换出项且同调容纳，须另核部位、来源及购买/制作/消耗'
    return False,'未定位可换配发','未在这些实际角色卡上定位到同稀有度且同调容纳的换出项'

def report_coverage(seen,subjects,access):
    sources=archive()[0];rows=[];stats=[];repdata=[];upcasts=[]
    allcategories=('治疗或复生','伤害','移动情报或绕障','新动作或资源机会')
    inferred_owners=defaultdict(set)
    for b,ids in access.items():
        for key,status in ids.items():
            s=subjects[key];linked=status=='关联'
            for n in class_grants(key):inferred_owners[b,n].add(key)
    for b,ids in sorted(access.items()):
        tally=Counter();decisions=defaultdict(set);klass={subjects[k].cls for k in ids}
        fullids={k for k,v in ids.items() if v=='同书'}
        for (typ,n,owner,owner_src),(raw,path) in sorted(sources.get(b,{}).items()):
            if typ not in DIRECT:continue
            r={**raw,**raw.get('inherits',{})};cats=classified(r)
            if not cats:tally['unflagged']+=1
            for c in cats:tally[c]+=1
            tally[typ]+=1
            selected_keys=[];flex_keys=[];damage_keys=[];maybe=[];lexical_conflict=False
            if typ=='spell':
                nat=normalized_native_sig(n)
                lexical_conflict=bool(nat and nat[0]!=b and (nat[1]!=r['level'] or nat[2]!=plain(r.get('entries',[])).casefold()))
                legal=[]
                for k,layer in ids.items():
                    s=subjects[k];linked=layer=='关联';card=seen.get((k,linked))
                    gate=n in book_spells(b,s.cls) or special_owner(r,s) or k in inferred_owners[b,n] or (not lexical_conflict and n.casefold() in own_lists(k,linked))
                    if not gate:continue
                    if card and (r.get('level',0)<=card['maxRank'] and (s.cls not in ('Fighter','Rogue','Monk','Barbarian') or card['hasSlots']) or n in card['ready'] or n in card['ritual']):legal.append(k)
                    elif not card:maybe.append(k)
                    if not card:continue
                    if n in card['ready']:selected_keys.append(k)
                    if n in card['flex'] or n in card['ritual']:flex_keys.append(k)
                    if (b,n) in card['rays']:damage_keys.append(k)
                for lab,vs in (('nativeDirect',legal),('readyDirect',selected_keys),('flexDirect',flex_keys)):
                    if any(ids[k]=='同书' for k in vs):tally[lab]+=1
                if legal:tally['legals']+=1
                if selected_keys:tally['ready']+=1
                elif flex_keys:tally['flexonly']+=1
                elif legal:tally['absent']+=1
                else:tally['unverifiedSpell']+=1
                if damage_keys:
                    tally['ray']+=1
                    higher=str(r.get('entriesHigherLevel',[]))
                    for header,bands,increment in re.findall(r'\{@(?:scaledice|scaledamage) ([^|}]+)\|([^|}]+)\|([^|}]+)',higher):
                        ray=for_spell(n,b)
                        if ray and header!=increment:
                            upcasts.append((b,n,r['level'],header,bands,increment,ray.get('up'),ray.get('faces'),len(damage_keys),' / '.join(sorted(damage_keys))))
                if lexical_conflict:tally['homonym']+=1
                access_str='固定准备/免费或秘奥' if selected_keys else '仅在换备/仪式书架' if flex_keys else '当前职业簿可取得但实卡未见' if legal else '须核借法、特性或原始职业表'
                if lexical_conflict:access_str+='；与官方同名不同正文'
                facts=f"{r.get('level',0)}环 / {r.get('time',[{}])[0].get('unit','')} / {cost_text(r)}"
                allok=legal
            else:
                allok=[]
                for k,layer in ids.items():
                    card=seen.get((k,layer=='关联'))
                    if card and (b,n) in card['equipped']:selected_keys.append(k)
                state,gate,why=item_gate(b,typ,r,ids,seen,subjects);tally[gate]+=1
                if selected_keys:tally['itemEquipped']+=1
                if state:tally['itemPlausible']+=1
                else:tally['itemUnknown']+=1
                access_str='实卡装备栏选中；'+why if selected_keys else why
                facts=f"{r.get('rarity','—')} / {'同调 '+str(r.get('reqAttune')) if r.get('reqAttune') else '无同调'}"
                if not r.get('entries') and not any(r.get(x) for x in ('bonusWeapon','bonusAc','bonusSavingThrow')):tally['bodyAbsent']+=1
            source_layer='同书' if fullids else '全为关联另开'
            rows.append((b,source_layer,typ,n,r.get('page',''),facts,' / '.join(cats),len(allok) if typ=='spell' else '',len(selected_keys),len(flex_keys) if typ=='spell' else '',len(damage_keys) if typ=='spell' else '',access_str,rel(path),sha(raw)))
        stats.append((b,len(fullids),len(ids)-len(fullids),tally['spell'],tally['legals'],tally['ready'],tally['flexonly'],tally['absent'],tally['unverifiedSpell'],tally['ray'],tally['homonym'],sum(tally[k] for k in ('item','baseitem','magicvariant')),tally['itemEquipped'],tally['itemPlausible'],tally['itemUnknown'],tally['bodyAbsent'],*(tally[x] for x in allcategories),tally['unflagged'],tally['nativeDirect'],tally['readyDirect'],tally['flexDirect'],*(tally[x] for x in ('非标准魔法稀有度','身份门槛','训练与实物','未定位可换配发','复制条文'))))
    write('book-extra-assets.csv.gz',['册','许可','类型','名称','页','环级时点材料或稀有度同调','动作线索(可重合)','可取得身份数','固定卡身份数','换备架身份数','有具名伤害候选身份数','核对层级','出处','对象SHA256'],rows)
    write('book-extra-source-coverage.csv',['册','同书身份数','关联身份数','法术','本书有人可取得','固定准备/免费/秘奥可见','只在换备/仪式架','可取得却卡上未见','待核法表或无已证领取','提取过具名伤害候选','与官方同名异文','物品与基础装备变体','实卡选中过','有同稀有度且同调容纳的换出候选','装备资格或实物待核','无独立正文/固定数值','治疗/复生线索','伤害线索','移动情报绕障线索','新动作资源线索','未命中这四类线索','只用默认同书亦可取得','只用默认同书亦有固定准备','只用默认同书亦在换备架','非标准魔法稀有度','身份门槛待核','训练与实物待核','未定位可换配发','复制条文待核'],stats)
    write('book-extra-upcast-tags.csv',['来源','法术','基本环级','scaledice基础骰','环级范围','实际升环参数','当前直接伤害编译器的升环骰数','编译骰面','具名伤害候选身份数','相关身份'],upcasts)
    lookup={(q[0],q[2],q[3]):q for q in rows}
    for category,b,t,n,why in PRIMARIES:
        item=lookup.get((b,t,n))
        if not item:raise ValueError((b,t,n))
        repdata.append((category,b,n,t,item[4],item[5],item[7],item[8],item[9],why,item[-2]))
    write('book-extra-shortlist.csv',['核对方向','册','对象','类型','页','施展价格或稀有度/同调','法术有已证领取的身份数','固定卡身份数','换备架身份数','原文门槛','出处'],repdata)
    return stats

def inventory():
    # characters imports public common/gear through the same paths as the real generator.
    import characters
    subjects,permits=permissions()
    seen=compact_snapshots(subjects,permits)
    stats=report_coverage(seen,subjects,permits)
    print('books:',len(stats),'spells:',sum(s[3] for s in stats),'items:',sum(s[11] for s in stats),'families:',len(seen),flush=True)

def adoption():
    from characters import cards
    from character_spells import spell_shelf
    subjects=catalogue()[0];out=[];tier_rows=defaultdict(list)
    for key,s in subjects.items():
        if s.book!=CROOKED or s.mapped and s.mapped not in subjects:continue
        for l in range(1,s.limit+1):
            mass=free=fixed=legal=buy=eligible_buy=0.
            for w,c in cards(key,l,False):
                mass+=w
                chosen,always,granted,expanded,known_book,can,once=c.sheet_data
                prepared=WIND in set(chosen)|always|granted|can|once
                automatic=WIND in always|granted
                if s.mapped:
                    could=WIND in known_book and c.rank>=2
                elif s.cls=='Bard':
                    could=l>=10 and c.rank>=2 and any(WIND in book_spells(b,ch) for b in optional_shelves(s) for ch in ('Cleric','Druid','Wizard'))
                else:
                    could=c.rank>=2 and WIND in spell_shelf(key,c.mode,False)
                could|=prepared
                if prepared:fixed+=w
                if automatic:free+=w
                if could:legal+=w
                if could and not automatic and c.invest:eligible_buy+=w
                if prepared and not automatic:buy+=w
            if abs(mass-1)>1e-6:raise AssertionError((key,l,mass))
            t=1 if l<=4 else 2 if l<=10 else 3 if l<=16 else 4
            f=tuple(min(1,max(0,round(q,10))) for q in (legal,free,eligible_buy,buy,fixed,legal-fixed))
            out.append((key,l,t,*f,round(buy/(legal-free),10) if legal-free>.000001 else ''))
            tier_rows[key,t].append(f)
    header=['身份','级','阶','普通准备可合法取得','不占额外准备的常备份额','需要一格且选择同书投资的份额','实际挤入一格的份额','最终已准备份额','有资格但本模型未选择份额','需付格合资格者实际采用率']
    write('book-extra-summer-adoption-levels.csv',header,out)
    aggregate=[]
    for (key,t),rs in tier_rows.items():
        avg=[round(sum(row[j] for row in rs)/len(rs),10) for j in range(6)]
        cond=round(avg[3]/(avg[0]-avg[1]),9) if avg[0]-avg[1]>.000001 else ''
        aggregate.append((key,t,len(rs),*avg,cond))
    write('book-extra-summer-adoption-tiers.csv',['身份','阶','观察等级数',*header[3:]],aggregate)
    stamps=[(n,hashlib.sha256((HERE/n).read_bytes()).hexdigest()) for n in ('character_spells.py','characters.py','casting_book.py','books.py','book_extra_candidates.py','book-extra-wind.mjs','book-extra-wind-trial.mjs')]
    write('book-extra-model-inputs.csv',['文件','SHA256'],stamps)
    print('adoption character levels',len(out),flush=True)

def verify_outputs():
    stats=list(read(HERE/'book-extra-source-coverage.csv'))
    assert all(int(r['法术'])==sum(int(r[k]) for k in ('固定准备/免费/秘奥可见','只在换备/仪式架','可取得却卡上未见','待核法表或无已证领取')) for r in stats)
    assert all(int(r['物品与基础装备变体'])==sum(int(r[k]) for k in ('有同稀有度且同调容纳的换出候选','装备资格或实物待核')) for r in stats)
    rows=list(read(HERE/'book-extra-summer-adoption-levels.csv'))
    for r in rows:
        legal=float(r['普通准备可合法取得']);always=float(r['不占额外准备的常备份额']);actual=float(r['最终已准备份额'])
        assert 0<=always<=actual+1e-9 and actual<=legal+1e-9<=1+1e-8
        assert abs(actual+float(r['有资格但本模型未选择份额'])-legal)<1e-8
    trials=list(read(HERE/'book-extra-wind-field-levels.csv'))
    assert len(trials)==len(rows)*2*2
    assert all(int(r['样本'])==1024 and all(0<=float(r[k])<=1+1e-8 for k in ('原准备不启用','原准备可施展','换备但不施展','换备且可施展','原卡实放比例','换备卡实放比例')) for r in trials)
    stamps=list(read(HERE/'book-extra-card-snapshots.csv'))
    for r in stamps:
        p=TMP/r['计算输入']/f"level-{r['等级']}.json.gz"
        assert hashlib.sha256(p.read_bytes()).hexdigest()==r['SHA256'],p
    assert len(list(read(HERE/'book-extra-wind-checks.csv')))==32
    print('source arithmetic, adopted shares, both paired seeds and input hashes verified',flush=True)

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--adoption-only',action='store_true');a.add_argument('--verify',action='store_true');args=a.parse_args()
    if args.verify:verify_outputs()
    else:
        if not args.adoption_only:inventory()
        adoption()

