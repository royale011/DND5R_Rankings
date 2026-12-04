"""Preserve established ally-advantage policies when a newly priced SCC reaction enters their group."""
from collections import Counter,defaultdict
from contextlib import contextmanager
from copy import copy
from functools import cache
import hashlib
import inspect
import json
import sqlite3
import zlib

from official_damage_barbs_inputs import SCRATCH,key_digest
from official_damage_barbs_run import write
from dpr.resource_matrix.subclasses import party_model

ORIGINAL=party_model._rank_seeds
INIT=party_model.PartyChoices.__init__


def barbs(route):
    return any(e.get('scc') or e.get('sccBurn') for tr in route.turns for e in tr)


def choose(group,target,keeper,receipt):
    picked=ORIGINAL(group,target);ordinary=[v for v in group if not barbs(v.route)]
    if not ordinary or len(ordinary)==len(group):return picked
    retained={id(v) for v in picked};extra=[v for v in ORIGINAL(ordinary,target) if id(v) not in retained]
    if extra:
        receipt.extend((v.route.name,repr(v.route.access),v.route.deploy,key_digest(repr(v.route.turns))) for v in extra)
    return [*picked,*extra] if keeper else picked


@cache
def policy():
    return key_digest(['same paid party-method menu plus the retained non-SCC alternatives',
                       inspect.getsource(ORIGINAL),inspect.getsource(barbs),inspect.getsource(choose),inspect.getsource(INIT)])


def final_rules(initial):return key_digest([initial,policy()])


@contextmanager
def trace(keep):
    record=defaultdict(list);orig_init=party_model.PartyChoices.__init__
    def tracked(self,cls,lv,lane,target,values,sampler,samples,seed,credit,counter=None):
        old=party_model._rank_seeds;record[lane]
        party_model._rank_seeds=lambda group,t:choose(group,t,keep,record[lane])
        try:return orig_init(self,cls,lv,lane,target,values,sampler,samples,seed,credit,counter)
        finally:party_model._rank_seeds=old
    party_model.PartyChoices.__init__=tracked
    try:yield record
    finally:party_model.PartyChoices.__init__=orig_init


@contextmanager
def paired_capture():
    """Evaluate the union once, shadow its old policy, and signal only an actually different response."""
    records={};old_init=party_model.PartyChoices.__init__;old_best=party_model.PartyChoices.best
    def init(self,cls,lv,lane,target,values,sampler,samples,seed,credit,counter=None):
        item=records[lane]={'lost':[],'changed':False};extra=set();before=party_model._rank_seeds
        def rank(group,t):
            size=len(item['lost']);picked=choose(group,t,True,item['lost']);added=len(item['lost'])-size
            if added:extra.update(id(v) for v in picked[-added:])
            return picked
        party_model._rank_seeds=rank
        try:old_init(self,cls,lv,lane,target,values,sampler,samples,seed,credit,counter)
        finally:party_model._rank_seeds=before
        self._scc_shadow=None;self._scc_compare=item
        if extra:
            shadow=copy(self);shadow.tables={};shadow.results={};shadow.mixes={}
            shadow.policies={m:[path for path in choices if id(path[1]) not in extra] for m,choices in self.policies.items()}
            self._scc_shadow=shadow
    def best(self,*args,**kwargs):
        result=old_best(self,*args,**kwargs)
        if self._scc_shadow is not None and not self._scc_compare['changed']:
            if old_best(self._scc_shadow,*args,**kwargs)!=result:self._scc_compare['changed']=True
        return result
    party_model.PartyChoices.__init__=init;party_model.PartyChoices.best=best
    try:yield records
    finally:party_model.PartyChoices.__init__=old_init;party_model.PartyChoices.best=old_best


def path_for(kind,cls,lv):
    d=SCRATCH/('party-policy-'+policy()[:16])/kind;d.mkdir(parents=True,exist_ok=True)
    return d/(key_digest(cls)[:16]+f'-{lv}.sqlite3')


def marker_dir(kind):
    d=SCRATCH/('party-policy-'+policy()[:16])/('complete-'+kind)
    d.mkdir(parents=True,exist_ok=True);return d


def mark_complete(doc,kind,db=None):
    who=doc.get('who',doc.get('identity'));lv=doc['level'];ids=set(doc['values'])
    cls=doc.get('cls','Apothecary');dbkind='expanded' if kind.startswith('formula-') else kind
    own=db is None;db=connection(dbkind,cls,lv) if own else db
    try:
        found={};keys=list(ids)
        for i in range(0,len(keys),400):
            group=keys[i:i+400];marks=','.join('?' for _ in group)
            for h,lost,e,changed in db.execute(f'SELECT h,lost,evidence,after IS NOT NULL FROM decisions WHERE h IN ({marks})',group):found[h]=(lost,e,changed)
    finally:
        if own:db.close()
    if found.keys()!=ids:return False
    target=marker_dir(kind)/(key_digest(who)[:18]+f'-{lv}.json.gz')
    if not target.is_file():write(target,dict(who=who,level=lv,kind=kind,policy=policy(),rows=len(found),
           mixed_with_displaced_seeds=sum(bool(v[0]) for v in found.values()),physical_changes=sum(v[2] for v in found.values()),
           proof=key_digest(sorted(found.items()))))
    return True


def connection(kind,cls,lv):
    db=sqlite3.connect(path_for(kind,cls,lv),timeout=90)
    db.execute('CREATE TABLE IF NOT EXISTS decisions(h TEXT PRIMARY KEY, lost INTEGER NOT NULL,evidence TEXT NOT NULL,after BLOB) WITHOUT ROWID')
    db.execute('CREATE TABLE IF NOT EXISTS retained(h TEXT PRIMARY KEY, witness BLOB NOT NULL) WITHOUT ROWID')
    return db


def insert(db,h,lost,before,after):
    if after is not None:
        for view,k in (('N','attributed'),('own','attributed'),('N','pct'),('own','pct')):
            if before[view][k]!=after[view][k]:raise ValueError(('增益候选改变了没有外援的个人原数',h,view,k))
        if float(after['base'])<float(before['base'])-2e-10:raise ValueError(('多一项同费合法队友选择反而降低DPR',h,before['base'],after['base']))
    data=zlib.compress(json.dumps(after,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode(),3) if after is not None and after!=before else None
    votes=(len(lost),key_digest(sorted(set(tuple(r) for r in lost))),data)
    prior=db.execute('SELECT lost,evidence,after FROM decisions WHERE h=?',(h,)).fetchone()
    if prior and prior!=votes:raise ValueError(('同一物理菜单的队友保留凭证冲突',h))
    if not prior:
        with db:db.execute('INSERT INTO decisions VALUES (?,?,?,?)',(h,*votes))
    if lost:
        witnesses=zlib.compress(json.dumps(sorted(set(tuple(r) for r in lost)),ensure_ascii=False,separators=(',',':')).encode(),3)
        with db:db.execute('INSERT OR IGNORE INTO retained VALUES (?,?)',(h,witnesses))


@contextmanager
def live(module):
    """Obtain a proof alongside every genuinely new fixed-card calculation, before its receipt is written."""
    import official_damage_barbs_actions as actions
    name=module.__name__;kind={'official_damage_barbs_full':'official','official_damage_barbs_extension':'expanded'}.get(name)
    if kind is None:yield;return
    old_pricer=actions.priced_solver;old_write=module.write;buffer={}
    def priced(original):
        actual=old_pricer(original)
        def solve(*args,**kwargs):
            with paired_capture() as receipt:result=actual(*args,**kwargs)
            need=[l for l,v in receipt.items() if v['changed']];new={}
            if need:
                # A later reporter can still reconstruct the unamended input
                # byte-for-byte. Cold dice from the first pass are now cached.
                plain=actual(*args,**{**kwargs,'lanes':need})[2]
                for l in need:new[l]=result[2][l];result[2][l]=plain[l]
            for l,v in result[2].items():
                if l not in receipt:raise ValueError(('完整队伍求解缺少保留凭证',l))
                buffer[id(v)]=(v,receipt[l]['lost'],new.get(l))
            return result
        return solve
    def write(path,doc):
        cls,lv=doc['cls'],doc['level'];db=connection(kind,cls,lv)
        try:
            for h,v in doc['values'].items():
                witness=buffer.pop(id(v),None)
                if witness is not None:insert(db,h,witness[1],v,witness[2])
        finally:db.close()
        result=old_write(path,doc)
        if kind=='expanded':
            from official_apothecary_dpr import amend
            check=amend(doc,'scc')
        else:check=doc
        if check is not None:mark_complete(check,kind)
        return result
    actions.priced_solver=priced;module.write=write
    try:yield
    finally:actions.priced_solver=old_pricer;module.write=old_write


def observed(kind,cls,lv,hashes):
    file=path_for(kind,cls,lv)
    if not file.is_file():return {}
    db=sqlite3.connect(file.as_uri()+'?mode=ro',uri=True,timeout=90)
    try:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='decisions'").fetchone():return {}
        found={};keys=list(hashes)
        for i in range(0,len(keys),400):
            group=keys[i:i+400];marks=','.join('?' for _ in group)
            for h,lost,s,blob in db.execute(f'SELECT h,lost,evidence,after FROM decisions WHERE h IN ({marks})',group):
                found[h]=(lost,s,json.loads(zlib.decompress(blob)) if blob else None)
        return found
    finally:db.close()


def apply(doc,kind,complete):
    previous=doc['values'];known=observed(kind,doc['cls'],doc['level'],previous)
    if complete and set(known)!=set(previous):raise ValueError(('队友原有候选仍有待核',doc['who'],doc['level'],len(known),len(previous)))
    mapping={h:(key_digest([h,policy()]) if h in known else h) for h in previous}
    values={mapping[h]:(known[h][2] if h in known and known[h][2] is not None else v) for h,v in previous.items()}
    records=[[*row[:-1],mapping[row[-1]]] for row in doc['records']]
    return {**doc,'records':records,'values':values,'partyPolicy':{mapping[h]:(a,b) for h,(a,b,_) in known.items()}}


def complete(kind):
    names={p.name for p in marker_dir(kind).glob('*.json.gz')}
    if kind=='official':
        from official_damage_barbs_inputs import original
        needed={key_digest('EldritchKnight' if k.startswith('Fighter/Eldritch Knight/') else k)[:18]+f'-{lv}.json.gz' for k,lv,l in original()}
    else:
        from extension_damage_sources import subjects
        special=kind.startswith('formula-')
        needed={key_digest(k)[:18]+f'-{lv}.json.gz' for k,s in subjects().items() if not special or s.cls=='Apothecary'
                for lv in ((19,20) if special else range(1,s.limit+1))}
    return names>=needed


def publish_evidence(kind,path):
    from official_damage_barbs_inputs import save
    if not complete(kind):raise ValueError(('队友原有选项证据尚缺',kind))
    directory=SCRATCH/('party-policy-'+policy()[:16])/kind;counts=Counter()
    def entries():
        for f in sorted(directory.glob('*.sqlite3')):
            db=sqlite3.connect(f.as_uri()+'?mode=ro',uri=True,timeout=60)
            try:
                witness_table=db.execute("SELECT 1 FROM sqlite_master WHERE name='retained'").fetchone()
                query=('SELECT d.h,d.lost,d.evidence,d.after IS NOT NULL,r.witness FROM decisions d LEFT JOIN retained r USING(h)'
                       if witness_table else 'SELECT h,lost,evidence,after IS NOT NULL,NULL FROM decisions')
                for h,lost,e,changed,packed in db.execute(query):
                    counts['checked']+=1;counts['displaced']+=bool(lost);counts['changed']+=changed
                    names=zlib.decompress(packed).decode() if packed else ''
                    yield f.stem,h,key_digest([h,policy()]),lost,changed,e,names,policy()
            finally:db.close()
    save(path,('底盘与等级索引','原完整物理选择SHA256','保留后物理选择SHA256','原造优候选曾被挤出数','保留后结果发生变化','保留候选SHA256','具名候选／取得条件／部署／动作SHA256','队伍保留规则'),entries())
    return dict(counts)
