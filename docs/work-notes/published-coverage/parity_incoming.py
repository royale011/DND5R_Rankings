"""Resolve a printed hit as melee/ranged; distance-constrained effects keep their geometry."""
import argparse,json,re,os,subprocess,shutil,hashlib
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from library import HERE,TMP,DATA,load,write,plain
from prepare import readzip
from books import archive
from parity_residual_run import ENTRY,patch,CONTROLS
from parity_residual_final import FINAL,getrows,digest,dump,runargs
BASE=FINAL/'incoming';KEY='Illrigger/Sanguine Knight/IllriggerRevised'
def printed_attacks(world):
    actors={}
    for key,m in world['monsters'].items():
        src=m['source'];name=m.get('printed') or key.rsplit('/',1)[-1];action=m['attack']
        actors.setdefault(src,{})[key]=(name,action)
    facts={};rows=[];books=archive()[0]
    for src,names in actors.items():
        f=DATA/'bestiary'/('bestiary-'+src.lower()+'.json')
        values=load(f)['monster'] if f.is_file() else [r for (kind,*_),(r,p) in books.get(src,{}).items() if kind=='monster']
        original={r['name']:r for r in values}
        for key,(name,action) in names.items():
            m=original.get(name,{});a=next((v for v in m.get('action',[]) if v.get('name','').casefold()==action.casefold()),None)
            if not a:continue
            entries=str(a.get('entries',[]));tags=re.findall(r'\{@atk(?:r)?\s+([^}]+)\}',entries.lower())
            words={s.strip() for t in tags for s in t.split(',')}
            melee=any(v in ('m','mw','ms') for v in words) or 'melee attack roll' in entries.lower() or 'melee weapon attack' in entries.lower()
            ranged=any(v in ('r','rw','rs') for v in words) or 'ranged attack roll' in entries.lower() or 'ranged weapon attack' in entries.lower()
            which='both' if melee and ranged else 'melee' if melee else 'ranged' if ranged else 'untyped'
            reach=re.search(r'reach\s+(\d+)\s+(?:ft|feet)',entries,re.I);dist=int(reach[1]) if reach else 5
            if which in ('melee','ranged','both'):facts['/'.join((src,name,action))]=[which,dist]
            rows.append((key,src,name,action,which,dist if melee else '',hashlib.sha256(entries.encode()).hexdigest()))
    return facts,rows

def build():
    facts,rows=printed_attacks(readzip(TMP/'parity/production/world.json.gz'))
    write('parity-incoming-printed-attacks.csv',['场内怪物','版本','印刷怪物','实际选用的攻击','印刷攻击类型','近战触及尺数','行动原文SHA256'],rows)
    rt=BASE/'engine';shutil.copytree(FINAL/'engine',rt,dirs_exist_ok=True);dst=rt/'published-coverage/parity-incoming.json';dump(dst,facts)
    mod=rt/'published-coverage/incoming-mode.mjs'
    mod.write_text("""import fs from 'node:fs';
const attacks=JSON.parse(fs.readFileSync(new URL('./parity-incoming.json',import.meta.url),'utf8'));
export function meleeHit(d,e,i){
 const m=e.m,record=attacks[[m.source,m.printed||m.name.split('/').at(-1),m.attack].join('/')];
 if(!record)return false;
 if(record[0]==='melee')return true;
 if(record[0]==='ranged')return false;
 const x=d.residualPositions?.[i]??e.board?.pos?.[i],enemyX=e.windowX??e.board?.x;
 return Number.isFinite(x)&&Number.isFinite(enemyX)&&Math.abs(x-enemyX)<=record[1];
}
""",'utf8')
    entry=rt/'tier-adventure-days/trial/combat.mjs'
    patch(entry,"import * as moveRules from ","import {meleeHit} from '../../published-coverage/incoming-mode.mjs';\nimport * as moveRules from ")
    patch(entry,"!/bow|bolt|beam|ray|javelin|ranged/i.test(m.attack||'')&&(m.windowReach??day.combatReach??5)<=15,true,t0);",
          "meleeHit(day,attacker,i),true,t0);")
    code={q.relative_to(rt).as_posix():digest(q) for q in rt.rglob('*') if q.is_file()};dump(BASE/'engine.json',code)
    version=hashlib.sha256(json.dumps(code,sort_keys=True).encode()).hexdigest()[:18];print(version,len(facts),flush=True)
    return version

def run(jobs):
    rt=BASE/'engine';src=TMP/'parity-residual/production';allkeys=set(CONTROLS)|{KEY}
    def work(z):
        lv,k=z;directory=BASE/'joined/production/batches/full/standard'/k;directory.mkdir(exist_ok=True,parents=True)
        f=f'level-{lv}.json.gz';out=directory/f;evt=out.with_name(f'level-{lv}.events.json')
        stamp=[digest(BASE/'engine.json'),digest(src/f),digest(src/'world.json.gz'),runargs(k,lv,'standard'),sorted(allkeys)]
        cert=out.with_name(f'level-{lv}.receipt.json')
        if cert.exists() and out.exists() and json.loads(cert.read_text('utf8'))=={'spec':stamp,'result':digest(out)}:return
        cmd=['node',str(rt/ENTRY['day']),*runargs(k,lv,'standard'),'keys='+'|'.join(sorted(allkeys)),'run='+os.path.relpath(directory,src)]
        p=subprocess.run(cmd,capture_output=True,env={**os.environ,'DND5R_TRIAL_CACHE':str(src),'DND5R_BARBS':'on','DND5R_RESIDUAL_EVENTS':str(evt)})
        if p.returncode:raise RuntimeError((lv,k,p.stderr.decode('utf8','replace')[-1200:]))
        dump(cert,{'spec':stamp,'result':digest(out)})
    with ThreadPoolExecutor(jobs) as pool:list(pool.map(work,[(lv,k) for lv in range(11,21) for k in ('day0','day1')]))

def publish():
    table=json.loads((FINAL/'affected.json').read_text('utf8'));records=[];ret=[];changed=Counter()
    for r in table['tasks']:
        if r['key']==KEY and r['kind'] in ('day0','day1') and r['env']=='standard' and r['lv']>=11:
            lv=r['lv'];tag=r['kind'];f=f'level-{lv}.json.gz';out=BASE/'joined/production/batches/full/standard'/tag/f
            old=TMP/'parity-residual/joined/production/batches/full/standard'/tag/f
            base=getrows(readzip(old),tag)[1];after=getrows(readzip(out),tag)[1]
            for k,row in after.items():
                if k[0] in CONTROLS:assert row==base[k]
                elif k[0]==KEY:changed[lv,tag]+=row!=base[k]
            e=json.loads(out.with_name(f'level-{lv}.events.json').read_text('utf8'))
            counts=sum(v for n,v in e.items() if n.startswith('confirm|') and n.endswith('|Bloodstroke'))
            ret.append((lv,tag,changed[lv,tag],counts,digest(old),digest(out)))
            r={**r,'file':out.relative_to(TMP).as_posix()}
        records.append(r)
    code=json.loads((BASE/'engine.json').read_text('utf8'));version=hashlib.sha256(json.dumps(code,sort_keys=True).encode()).hexdigest()[:18]
    table.update(engine=version,inherited='b37d9ca8add3a12c42',tasks=records)
    dump(FINAL/'affected.json',table)
    write('parity-incoming-bloodstroke-changes.csv',['等级','确认','发生变化的队伍日程','确认中真实反击次数','前版SHA256','最终SHA256'],ret)
    print(version,digest(FINAL/'affected.json'),sum(r[2] for r in ret),sum(r[3] for r in ret),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=('build','run','publish'));p.add_argument('--jobs',type=int,default=3)
    arg=p.parse_args();build() if arg.action=='build' else run(arg.jobs) if arg.action=='run' else publish()
