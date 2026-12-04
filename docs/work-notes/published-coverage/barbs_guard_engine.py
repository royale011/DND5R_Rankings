"""Final reaction eligibility plus individual starts on the already measured, immutable joint engines."""
import hashlib,json,os,shutil,tempfile
from pathlib import Path
from functools import lru_cache
from barbs_inputs import WORK
from barbs_named_engine import HERE,sha,finish_snapshot

@lru_cache(16)
def guarded(core):
    files={};prefix='tier-adventure-days/trial/'
    def edit(name,old,new):
        s=files.get(name,(core/name).read_text('utf8'))
        if s.count(old)!=1:raise ValueError((name,old,s.count(old)))
        files[name]=s.replace(old,new)
    a=prefix+'barbs.mjs';s=(core/a).read_text('utf8')
    files[a]="import {sccRollEligible} from '../../published-coverage/barbs_roll_subject.mjs';\n"+s
    edit(a,'  if(!chosen)return face;','''  if(!chosen)return face;
  if(day.w.sccStrict!==false&&!sccRollEligible(e.target,{abstractCreature:e.abstractCreature===true,removed:e.removed,allowedAtZero:e.allowedAtZero})){
    day.w.sccStrictAudit?.('ineligible-creature');return face;
  }''')
    edit(a,"{kind:'save',face:f,success:true,hostile:true,ids:[0]","{kind:'save',face:f,success:true,hostile:true,abstractCreature:true,ids:[0]")
    a='tier-adventure-days/field-trial/jobs.mjs'
    edit(a,"const e={kind:'attack',face:b,ids:solo,success:true","const e={kind:'attack',face:b,ids:solo,abstractCreature:true,success:true")
    a=prefix+'high.mjs';files[a]="import {workshopTick,workshopTurn} from '../../published-coverage/barbs_strict_runtime.mjs';\n"+(core/a).read_text('utf8')
    edit(a,'    encounterTick(d);\n    for(const i of d.choices(body)){','    workshopTick(d,encounterTick);\n    for(const i of d.choices(body)){\n      workshopTurn(d,i);')
    s=files[a];i=s.index('function workshop(d)');j=s.index('function relicChase(d)',i);part=s[i:j];needle='for(const i of d.choices(front)){'
    if part.count(needle)!=1:raise ValueError(a)
    files[a]=s[:i]+part.replace(needle,needle+'\n      workshopTurn(d,i);')+s[j:]
    for n in ('barbs_roll_subject.mjs','barbs_strict_runtime.mjs'):files['published-coverage/'+n]=(HERE/n).read_text('utf8')
    digest=hashlib.sha256((core.name+'|'+sha(core/'engine.json')).encode())
    for k,v in sorted(files.items()):digest.update(k.encode()+v.encode())
    code=digest.hexdigest()[:20];out=WORK/'strict-engines'/code
    if not (out/'strict.json').is_file():
        out.parent.mkdir(parents=True,exist_ok=True);tmp=Path(tempfile.mkdtemp(dir=out.parent))
        shutil.copytree(core,tmp,dirs_exist_ok=True)
        for n,v in files.items():(tmp/n).write_text(v,encoding='utf8')
        manifest={p.relative_to(tmp).as_posix():sha(p) for p in sorted(tmp.rglob('*')) if p.is_file() and p.name not in ('engine.json','strict.json')}
        (tmp/'engine.json').write_text(json.dumps(manifest,sort_keys=True),encoding='utf8')
        (tmp/'strict.json').write_text(json.dumps({'source':core.name,'engine':code,'files':{n:manifest[n] for n in files}},sort_keys=True),encoding='utf8')
        finish_snapshot(tmp,out,'strict.json')
    return out
