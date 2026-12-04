"""Compute only native N and own for expansion sheets, with the official action-price semantics."""
from contextlib import contextmanager
from functools import cache
import hashlib
import inspect
import sqlite3
import json
import zlib

from official_damage_barbs_inputs import SCRATCH,OUT,key_digest,save
from official_damage_barbs_run import write
from official_damage_barbs_publish import load
import official_damage_personal as owner
from extension_damage import WORK,ROOT,code_stamp,ident,packed,SCOPE_ID
from extension_damage_sources import subjects,book_cases,cohort
from extension_damage_engine import portfolios,scopes,character_context,alternatives,source_solver
from extension_damage_kernel import program,Cache,Stream
from extension_damage_compat import flags,licensed
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import LANES,targets
from dpr.resource_matrix.subclasses.measure import lane_keys
from official_apothecary_dpr import relevant,edition as formula_edition,file_for


@cache
def personal_credit():
    # The full expansion solver admits bonus-action prices used by paid-area
    # features. Apply its one audited change to the personal-only evaluator.
    proof=inspect.getsource(owner.credited)
    needle='cost in ("两击","三击")'
    if proof.count(needle)!=1:raise ValueError('个人范围计价规则已变化')
    ns={};exec(compile(proof.replace(needle,'cost in ("两击","三击","附赠")'),'<matching expansion personal AoE prices>','exec'),owner.__dict__,ns)
    return ns['credited']


@contextmanager
def context(sheet):
    old=owner.extend,owner.alternatives,owner.exchange,owner.action_costs,owner.credited
    computed=personal_credit()
    with character_context(sheet):
        owner.extend=engine.extend;owner.alternatives=engine.alternatives;owner.exchange=engine.exchange
        owner.action_costs=engine.action_costs;owner.credited=computed
        try:yield
        finally:owner.extend,owner.alternatives,owner.exchange,owner.action_costs,owner.credited=old


@cache
def revision():
    import official_damage_personal_groups as selection
    return key_digest([code_stamp(),formula_edition(),program()[1],*(inspect.getsource(f) for f in
                       (owner.evaluate,owner.frontier,owner.attach,owner.credited,selection.groups,selection.shape,context.__wrapped__,personal_credit.__wrapped__,full_keys,extracted,project))])


def directory():return SCRATCH/('extension-personal-'+revision()[:16])


def signed(key,lv):return directory()/(key_digest(key)[:18]+f'-{lv}.json.gz')


def open_sampler(cls,lv):
    script,physics=program();stream=Stream(script);canonical=ROOT/'tmp/published-coverage/dpr-jobs/dice-0cd4cb57a7bde991'
    old=[canonical/f'{c}-{lv}.sqlite3' for c in ('Fighter','Ranger','Rogue','Monk','Wizard','Sorcerer','Bard','Cleric','Warlock')]
    store=Cache(WORK/('dice-'+physics[:16])/(ident(cls)[:12]+f'-{lv}.sqlite3'),old,stream)
    return store,stream


@cache
def full_context():return ident(''.join(inspect.getsource(f) for f in (character_context,alternatives,source_solver)))


def full_keys(cls,lv,lane,ps,sig,physics):
    applicable=ps[lane]+(ps[lane.replace('aoe','burst')] if lane.endswith('aoe') else [])
    active=frozenset(k for r in applicable for k in flags(r.turns));versions=licensed(physics,active) if active else ('official-0cd4cb57a7bde991',)
    return [ident(packed([SCOPE_ID,v,full_context(),cls,lv,lane,targets()[lv,lane],engine.SEED,repr(sig[lane])])) for v in versions]


def extracted(v):return [v['N']['attributed'],v['own']['attributed'],v['N']['pct'],v['own']['pct']]


def project(key,lv,*,force=False,only=None):
    ref=signed(key,lv)
    if ref.exists() and not force:return '先前已齐',0,0
    s=subjects()[key];cls=s.cls;_,phys=program();folder=directory();folder.mkdir(parents=True,exist_ok=True)
    existing=WORK/('decisions-'+full_context()[:16])/(ident(cls)[:12]+f'-{lv}.sqlite3')
    full=sqlite3.connect(existing.as_uri()+'?mode=ro',uri=True,timeout=90) if existing.is_file() and not force else None
    db=sqlite3.connect(folder/(ident(cls)[:12]+f'-{lv}-terms.sqlite3'),timeout=90)
    db.execute('CREATE TABLE IF NOT EXISTS parts(h TEXT PRIMARY KEY,v TEXT NOT NULL) WITHOUT ROWID')
    store,stream=open_sampler(cls,lv);records=[];pieces=0;from_full=0;known={}
    amendment=None
    if relevant(cls,lv):
        d=load(file_for(key,lv,'baseline'));amendment={c:(w,h,source,extracted(d['values'][h])) for c,w,h,source in d['parts']}
    try:
        for book in book_cases(s):
            for w,sheet in cohort(key,lv,book):
                if only and (book,sheet.label)!=only:continue
                if 'Silvery Barbs' in sheet.known:raise ValueError(('已经存在真实本人银光，个人机会须另外付费',key,lv,sheet.label))
                ps=portfolios(sheet);world=scopes(sheet);sig=lane_keys(ps,world)
                known[str(book)+'|'+sheet.label]=key_digest(sorted(sheet.known))
                with context(sheet):
                    for l in LANES:
                        ids=full_keys(cls,lv,l,ps,sig,phys);h=key_digest([revision(),l,ids[0]])
                        if amendment and not book and l=='ranged_sustained' and sheet.label in amendment:
                            ww,new,source,v=amendment[sheet.label];assert ww==w and source==sheet.source_digest
                            records.append([book,sheet.label,w,l,new,sheet.source_digest,*v]);continue
                        cached=None if force else db.execute('SELECT v FROM parts WHERE h=?',(h,)).fetchone()
                        if cached:v=json.loads(cached[0])
                        else:
                            v=None
                            if full is not None:
                                for code in ids:
                                    saved=full.execute('SELECT v FROM result WHERE k=?',(bytes.fromhex(code),)).fetchone()
                                    if saved:v=extracted(json.loads(zlib.decompress(saved[0])));from_full+=1;break
                            if v is None:
                                v=owner.evaluate(cls,lv,l,ps,world,store,reduced=not l.endswith('aoe'));pieces+=1
                            if not force:
                                with db:db.execute('INSERT OR IGNORE INTO parts VALUES (?,?)',(h,json.dumps(v)))
                        records.append([book,sheet.label,w,l,h,sheet.source_digest,*v])
        result=dict(who=key,level=lv,cls=cls,rules=revision(),dice=phys,parts=records,checked_known=known)
        if force:return result
        write(ref,result)
        return key,lv,len(records),from_full,pieces
    finally:
        if full:full.close()
        db.close();store.close();stream.close()


def controls():
    from extension_damage import revision as base_folder
    from extension_damage_publish import accepted_folders
    from official_apothecary_dpr import amend
    roster=subjects();folders=accepted_folders(base_folder());results=[]
    cases=[k for k,s in roster.items() if s.base]
    cases+=sorted(k for k,s in roster.items() if s.name in ('Splicer','Piss and Vinegar','Sweet Science','Order of the Mutant','Spellslinger','Spirit Path of the Stalker'))
    for key in cases:
        s=roster[key]
        for ceiling in (2,s.limit):
            chosen=None
            for lv in range(ceiling,0,-1):
                name=ident(key)[:16]+f'-{lv}-subject.json.gz'
                path=next((f/name for f,pred,_ in folders if (not pred or pred(s.cls,key,lv)) and (f/name).is_file()),None)
                if path:
                    data=amend(load(path),'baseline')
                    if data is not None:chosen=lv,data;break
            if not chosen:raise ValueError(('没有相同完整环境作校准',key,ceiling))
            lv,data=chosen;cards=sorted({(b,label) for _,b,label,w,l,h,d in data['records']})
            sel=cards[-1] if ceiling>2 else cards[0]
            actual=project(key,lv,force=True,only=sel)
            expected={l:extracted(data['values'][h]) for _,book,label,w,l,h,d in data['records'] if (book,label)==sel}
            for book,label,w,l,h,source,*num in actual['parts']:
                if num!=expected[l]:raise ValueError(('完整与独立个人原数不能逐位复现',key,lv,sel,l,expected[l],num))
                results.append((key,s.cls,lv,book,label,l,*num,key_digest(expected[l]),key_digest(num),revision()))
        print('已核独立个人',key,flush=True)
    save(OUT/'extension-damage-personal-controls.csv.gz',('身份','本职','等级','书架代码','固定配置','lane','N可归因%','own可归因%','N有效%','own有效%',
         '原完整物理SHA256','独立个人SHA256','个人求解规则'),results)
    return len(results)


def approved():
    from official_damage_barbs_inputs import rows
    file=OUT/'extension-damage-personal-controls.csv.gz'
    if not file.is_file():return False
    observed=set();good=set();ref=revision()
    for r in rows(file):
        if r['个人求解规则']!=ref or r['原完整物理SHA256']!=r['独立个人SHA256']:return False
        observed.add(r['本职']);good.add(r['lane'])
    return observed=={s.cls for s in subjects().values()} and good==set(LANES)


def extra_cells():
    if not approved():return 0
    from extension_damage import revision as base_folder
    from extension_damage_publish import accepted_folders
    folders=[({f.name for f in p.glob('*-subject.json.gz')},rule) for p,rule,_ in accepted_folders(base_folder())]
    files={p.name for p in directory().glob('*.json.gz')};count=0
    for key,s in subjects().items():
        for lv in range(1,s.limit+1):
            if key_digest(key)[:18]+f'-{lv}.json.gz' not in files:continue
            f=ident(key)[:16]+f'-{lv}-subject.json.gz'
            full=any(f in names and (not good or good(s.cls,key,lv)) for names,good in folders)
            if relevant(s.cls,lv):full=full and file_for(key,lv,'baseline').is_file()
            if not full:count+=6*len(book_cases(s))
    return count


if __name__=='__main__':print('完整／独立个人逐位一致分项',controls(),flush=True)
