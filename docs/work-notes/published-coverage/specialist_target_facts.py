"""Read the exact stat blocks used in the two specialists' day and regional scenes."""
import json,re
from library import HERE,TMP,DATA,load,plain
from prepare import readzip
from books import archive

def printed_targets(world,panel):
    blocks=list(world['monsters'].items())
    for k,ws in panel.items():
        if k.split('/')[0] not in ('hunt','drakkenheim'):continue
        for w in ws:
            for v in ('local','generic'):
                m=w[v];blocks.append((m['name'],m))
    books=archive()[0];indices={};facts={};missing=[]
    for key,m in blocks:
        src=m['source'];name=m.get('printed') or key.rsplit('/',1)[-1]
        if src not in indices:
            f=DATA/'bestiary'/('bestiary-'+src.lower()+'.json')
            rs=load(f).get('monster',[]) if f.is_file() else []
            if not rs:rs=[r for (kind,*_),(r,p) in books.get(src,{}).items() if kind=='monster']
            indices[src]={r['name']:r for r in rs}
        b=indices[src].get(name)
        if not b or not isinstance(b.get('str'),int):
            missing.append((key,src,name));continue
        traits=plain(b.get('trait',[])).lower()
        immune=bool(re.search(r'(?:immune (?:to|from)|immunity to) (?:all |any |magical |nonmagical )?disease',traits))
        speed=b.get('speed',{});air=bool(isinstance(speed,dict) and speed.get('fly') and not speed.get('walk',0))
        facts[src+'/'+name]=dict(strMod=(b['str']-10)//2,immune=immune,flightOnly=air)
    return facts,missing

def build():
    world=readzip(TMP/'parity/production/world.json.gz');panel=load(TMP/'setting-damage/panels.json')
    facts,missing=printed_targets(world,panel);output=HERE/'specialist-target-facts.json'
    output.write_text(json.dumps(facts,sort_keys=True,separators=(',',':')),'utf8')
    print(len(facts),'exact printed block facts;',len(set(missing)),'unresolved entries',flush=True)
    return output
