"""Export unweighted task values and preferences from genuine, newly measured actors and comparators."""
from functools import lru_cache
from pathlib import Path
import gzip,json,math,sqlite3
from .core import *
from .store import FunctionStore
from .build import install_preferences

def from_file(path):
    file=Path(path);b=file.read_bytes();return json.loads(gzip.decompress(b) if file.suffix=='.gz' else b)

class Raw:
    def __init__(self,encounters,control):
        self.d=encounters;self.c=control
        if (self.d['identity'],self.d['level'])!=(self.c['identity'],self.c['level']) or not self.d['complete'] or not self.c['complete']:raise ValueError('Only actual readings for the same actor and level can be joined')
        if len(self.d['observations'])!=112:raise ValueError('The five days and all 46 field branches, with both confirmations, must be jointly present')
        self.key=self.d['identity'];self.lv=self.d['level']
        self.ds={k:{} for k in ('study',REF,FIXED,'Bard')};self.fs={k:{} for k in self.ds};self.ct={}
        source=hashlib.sha256(packed([self.d['receipts'],self.c['outcomes']]).encode()).hexdigest()
        for row in self.d['observations']:
            kind,i,b,lock,shell,rep=row['coordinate']
            for role,res in row['seats'].items():
                who={'candidate':'study','reference':REF,'bard':FIXED}[role];v=res['mean']
                if kind=='day':
                    self.ds[who][i,SEATS[shell],rep]={**dict(zip(('success','combat','civil','primary_rate','secondary_rate','both_rate','rests','spent'),v[:8],strict=True)),
                             'source':source,'margin':100*(v[0]-row['seats']['reference']['mean'][0])}
                else:self.fs[who].setdefault((i,b,int(lock)),{'source':source})['ab'[rep]]=v[0]
        subjects=self.c['outcomes'];roles={ 'study':self.key, REF:REF, FIXED:FIXED if FIXED in subjects else 'Bard','Bard':'Bard' if 'Bard' in subjects else FIXED}
        for n,q in roles.items():
            self.ct[n]={**subjects[q],'source':source,'mode':0,'panel_ref':None,'panel_bard':None}
        self.db=sqlite3.connect(':memory:');self.db.row_factory=sqlite3.Row
        self.db.execute('CREATE TABLE preference(term TEXT PRIMARY KEY,channel TEXT,module TEXT,weight REAL,unit TEXT)')
        install_preferences(self.db);self.preferences={r['term']:dict(r) for r in self.db.execute('SELECT * FROM preference')}
        self.titles={}
        for i,c in enumerate(json.loads((NOTES/'tier-adventure-days/cards.json').read_bytes())['cards']):self.titles[f'day.{i}']=c['name']
        for line in (NOTES/'base-class-trial/protocol.md').read_text('utf8').splitlines():
            q=[x.strip() for x in line.strip('|').split('|')] if line.startswith('|') else []
            if len(q)==5 and q[0] in AXES:
                for j,s in enumerate(q[1:]):self.titles[f'control.{AXES.index(q[0])}.{j}']=s
    def close(self):self.db.close()
    def _data(self,co,who,lv,env,mode):
        if lv!=self.lv or env!=self.d['environment'] or mode!=0:raise ValueError('cannot substitute an unmatched physical condition')
        return self.ds[who],self.fs[who],self.ct[who]
    def _label(self,key,t):
        if key in self.titles:return self.titles[key]
        h,*v=key.split('.');return FIELDS[int(v[0])]+f' {int(v[1])+1}' if h=='field' else key
    def terms(self,team='mixed'):
        return FunctionStore._raw.__wrapped__(self,0,'study',self.lv,self.d['environment'],SEATS[team],0)

def raw_terms(encounters,control,team='mixed'):
    a=Raw(from_file(encounters) if isinstance(encounters,(str,Path)) else encounters,from_file(control) if isinstance(control,(str,Path)) else control)
    try:
        out=a.terms(team)
        if len(out)!=109 or abs(sum(v['default_weight'] for v in out.values())-.9)>1e-12:raise ValueError('incomplete paid task budget')
        return out
    finally:a.close()

def project(standard,*,setting=None,local_fraction=0.,paid_chassis=None,official_anchor=None,same_book=None,first_feature_level=None,level=None):
    """Published scoring preserves general shelf access. The exclusive subclass measure uses matched parents separately."""
    if not 0<=local_fraction<=1 or bool(paid_chassis)!=bool(official_anchor) or bool(same_book) and bool(paid_chassis):raise ValueError('unpaired source or mixed estimands')
    if local_fraction and setting is None:raise ValueError('need an actual campaign score for a positive share')
    if any(set(x)!=set(standard) for x in (setting,paid_chassis,official_anchor,same_book) if x is not None):raise ValueError('not the same score terms')
    result={}
    for k,base in standard.items():
        terms=[(1-local_fraction,base)]+([(local_fraction,setting[k])] if local_fraction else [])
        if paid_chassis:terms.extend([(-1.,paid_chassis[k]),(1.,official_anchor[k])])
        if same_book:terms.append((-1.,same_book[k]))
        value=math.fsum(c*t['raw_seat_pp'] for c,t in terms)
        if same_book and level is not None and first_feature_level is not None and level<first_feature_level:value=0.
        result[k]={**base,'raw_seat_pp':value,'components':[{'coefficient':c,'raw_seat_pp':t['raw_seat_pp'],'evidence':t['evidence']} for c,t in terms],
                   'estimand':'subclass_only' if same_book else 'published'}
    return result
