"""Publisher-verified Warlord source objects, with edition-qualified anchors."""
from collections import Counter,defaultdict
from functools import cache
from difflib import SequenceMatcher
from pathlib import Path
import csv,gzip,hashlib,io,json,re
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
KCLL=ROOT/"5etools-homebrew/collection/KibblesTasty; Kibbles' Compendium of Legends and Legacies.json"
OLD=ROOT/"5etools-homebrew/class/KibblesTasty; Warlord.json"
BOOK='KT-CLL'
DDB='https://www.dndbeyond.com/posts/2235-q4-2026-partnered-content-release-schedule'
KRD='https://www.kthomebrew.com/krd'
PDF='https://www.kthomebrew.com/s/Warlord-v15-compressed.pdf'
GMB='https://www.gmbinder.com/share/-LW4agTNJcbwe6kSv4H2'
EXPANDED='https://www.gmbinder.com/share/-M5jFV5mDxXYWp46Mt5s'
DDB_EIGHT=('Chieftain','Commander','Dancer','Dreadlord','Noble','Packleader','Paragon','Tactician')

def read(path):return json.loads(Path(path).read_text('utf-8-sig'))
@cache
def edition(book=BOOK):
    src=KCLL if book==BOOK else OLD
    data=read(src)
    base=next(x for x in data['class'] if x['name']=='Warlord')
    subs={x['shortName']:x for x in data['subclass'] if x.get('className')=='Warlord' and x['source']==book}
    def index(key):return {(x.get('subclassShortName',''),x['level'],x['name']):x for x in data[key] if x.get('className')=='Warlord' and x['source']==book}
    return base,subs,index('classFeature'),index('subclassFeature')

def flatten(x):
    if isinstance(x,str):return x
    if isinstance(x,list):return ' '.join(flatten(v) for v in x)
    if not isinstance(x,dict):return str(x)
    return ' '.join(flatten(x[k]) for k in ('name','entries','entry','items','rows') if k in x)
def text(x):
    def render(m):
        bits=m[2].split('|');kind=m[1].casefold()
        if kind=='quickref':return bits[4] if len(bits)>4 and bits[4] else bits[0]
        if kind in ('classfeature','subclassfeature'):
            cut=5 if kind=='classfeature' else 7
            return bits[cut] if len(bits)>cut and bits[cut] else bits[0]
        if kind in ('spell','condition','action','status','variantrule','creature','item','skill','optfeature'):return bits[2] if len(bits)>2 and bits[2] else bits[0]
        return bits[0]
    return re.sub(r'\{@(\w+) ([^}]+)\}',render,flatten(x)).replace('’',"'")

def die(cell):return cell['toRoll'][0]['faces'] if isinstance(cell,dict) else 0
def die_table(book=BOOK):
    c=edition(book)[0];obj=c['classTableGroups'][0];headers=obj['colLabels']
    n=headers.index('Leadership Dice');faces=headers.index('Leadership Die Size' if book==BOOK else 'Leadership Die')
    return {l:(r[n],die(r[faces])) for l,r in enumerate(obj['rows'],1)}
def norm(name):return re.sub(r'[^a-z0-9]+','',name.casefold())
def identity(short=''):
    return f"Warlord/{edition()[1][short]['name']}/{BOOK}" if short else 'base:Warlord/'+BOOK
def forms():
    c,subs,base,sfeatures=edition()
    return {identity():dict(record=c,features=[(lv,x) for (_,lv,_),x in base.items()],path=KCLL,category='合作出版，作者印刷版原文代测',source=BOOK,printedTop=20),
            **{identity(short):dict(record=r,features=[(lv,x) for (p,lv,_),x in sfeatures.items() if p==short],path=KCLL,category='合作出版，作者印刷版原文代测',source=BOOK,printedTop=20) for short,r in subs.items() if short in DDB_EIGHT}}
def write(name,cols,rows):
    f=io.StringIO(newline='');w=csv.writer(f,lineterminator='\n');w.writerow(cols);w.writerows(rows);data=f.getvalue().encode('utf-8-sig')
    p=HERE/name
    if not p.exists() or data!=p.read_bytes():p.write_bytes(data)
def hashobj(row):return hashlib.sha256(json.dumps(row,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()[:20]
def compare(output=False):
    last=edition('ktw');now=edition();changes=[]
    for k in (2,3):
        a=last[k];b=now[k]
        for (sub,lv,n),feat in b.items():
            if sub in ('Dancer','Dreadlord') or n in ('Ability Score Improvement','Warlord Presence feature'):continue
            ref=(sub,lv,n)
            if ref not in a:
                oldname=next((name for ss,l,name in a if ss==sub and l==lv and norm(name)==norm(n)),None)
                if oldname:ref=(sub,lv,oldname)
            x=text(a.get(ref,{}).get('entries',[]));y=text(feat.get('entries',[]));w1=x.split();w2=y.split()
            sm=SequenceMatcher(None,[s.casefold() for s in w1],[s.casefold() for s in w2],autojunk=False)
            change=[(' '.join(w1[l:r]),' '.join(w2[j:h])) for mode,l,r,j,h in sm.get_opcodes() if mode!='equal']
            changes.append((sub,lv,n,feat.get('page'),sm.ratio(),change,x,y))
    if output:
        for sub,lv,n,p,score,changes,x,y in changes:print(sub,lv,n,p,round(score,2),[(a,b) for a,b in changes if len(a)>14 or len(b)>14][:3])
    return changes

if __name__=='__main__':compare(True)

