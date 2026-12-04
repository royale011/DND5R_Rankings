"""Rebuild selected cases in empty, audited work directories, then compare from a different process."""
import argparse,gzip,hashlib,json,subprocess,sys
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from pathlib import Path
from .core import ROOT,sha,packed
from .source_check import compare
from .cold_terms import raw_terms
from strength.storage import atomic_bytes,write_json
from .harvest_patch import HARVEST
from .heliana import CUISINE
PROOFS=ROOT/'docs/work-notes/function-source-rebuild'
CASES=(('ordinary-encounters','Artificer',3,'all','on','standard'),
       ('ordinary-controls','Artificer',3,'controls','on','standard'),
       ('harvest-encounters',HARVEST,5,'all','on','standard'),
       ('harvest-controls',HARVEST,5,'controls','on','standard'),
       ('harvest-off',HARVEST,5,'all','off','standard'),
       ('chef-encounters',CUISINE,9,'all','on','standard'),
       ('chef-controls',CUISINE,9,'controls','on','standard'),
       ('warlord','base:Warlord/KT-CLL',10,'day.5+field.8.0','on','standard'),
       ('middle-earth','Captain/Chieftain/TLotRR',6,'day.5+field.7.0','on','middleEarth'),
       ('hunting','Tamer/Splicer/HelianasGuidetoMonsterHunting',7,'day.6+field.7.0','on','hunt'))

def run(w,expected,output,*,overlay=None,threads=2):
    from .store import FunctionStore,connection
    from .source_programs import compile_program,MODEL,digest
    w=Path(w);out=Path(output);out.mkdir(parents=True,exist_ok=True)
    def one(case):
        ident,key,level,q,m,env=case;d=w/ident
        subprocess.run([sys.executable,'-B','-X','utf8','-m','strength.function.source_check','measure',str(d),key,str(level),q,'--mode',m,'--environment',env],cwd=ROOT,check=True)
        result=compare(expected,d,overlay=overlay)
        if not result['complete']:raise ValueError(('cold calculation differs from the genuine comparator',ident,result['mismatches'][:2]))
        return result
    with ThreadPoolExecutor(max_workers=threads) as p:records=list(p.map(one,CASES))
    index={};program_share={}
    for tag,*_ in CASES:
        q=json.loads((w/tag/'reads.json').read_bytes())['opened_inputs']
        for n,s in q.items():
            if Path(n).parts[0] in ('tmp','data','homebrews') or Path(n).suffix in ('.sqlite3','.zip'):raise ValueError(('unqualified cold physical input',n))
            if n in index and s!=index[n]:raise ValueError(('the source file changed during cold checks',n,index[n],s))
            index[n]=s
        program_share[tag]=sorted(q)
    source_file=out/'opened-source-files.json.gz';atomic_bytes(source_file,gzip.compress(packed({'sha256':dict(sorted(index.items())),'per_case':program_share}).encode(),compresslevel=9,mtime=0))
    qterms=[]
    with FunctionStore(expected) as f:
        if overlay:
            f.current.close();f.current=connection(Path(overlay)/'function-current.sqlite3');f.harvest_current=True;f.paid_grants_current=True
        for a,b,i,l in (('ordinary-encounters','ordinary-controls','Artificer',3),('harvest-encounters','harvest-controls',HARVEST,5),('chef-encounters','chef-controls',CUISINE,9)):
            for team_ix,team in enumerate(('mixed','bard')):
                fresh=raw_terms(w/a/'observed.json.gz',w/b/'observed.json.gz',team)
                old=f._raw(f._cohort(i,l),i,l,'standard',team_ix,2)
                err=max(abs(fresh[n]['raw_seat_pp']-z['raw_seat_pp']) for n,z in old.items())
                if err>2e-9 or set(old)!=set(fresh):raise ValueError(('preference and physical outcome were incompatible',i,team,err))
                qterms.append(dict(identity=i,level=l,team=team,count=len(old),max_pp_error=err,physical_pp=sum(x['default_weight']*x['raw_seat_pp'] for x in fresh.values())))
    code=json.loads(MODEL.read_bytes())['editions'];images={}
    for label,m in code.items():
        files=compile_program(label)
        if any(digest(files[n])!=record['target_sha256'] for n,record in m['modules'].items()):raise ValueError(('typed scenario code changed',label))
        images[label]={'count':len(files),'signature':digest(packed(sorted((k,digest(v)) for k,v in files.items())).encode())}
    res={'complete':True,'scope':'Independent selected source-only calculations; never extrapolate these into fresh runs for the complete class roster.',
         'parent':Path(expected).name,'func_numeric_sha256':sha((Path(overlay) if overlay else Path(expected))/'function-current.sqlite3'),
         'cases':records,'raw_values':sum(r['independent_values'] for r in records),'max_abs_diff':max(r['max_abs_diff'] for r in records),
         'term_comparisons':qterms,'source_files':len(index),'source_manifest_sha256':sha(source_file),'source_programs':images,'code_recipe_sha256':sha(MODEL)}
    write_json(out/'verification.json',res);return res
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('work',type=Path);p.add_argument('expected',type=Path);p.add_argument('--output',type=Path,default=PROOFS);p.add_argument('--overlay',type=Path);p.add_argument('--threads',type=int,default=2)
    a=p.parse_args();r=run(a.work,a.expected,a.output,overlay=a.overlay,threads=a.threads);print(json.dumps({k:r[k] for k in ('complete','raw_values','max_abs_diff','source_files','source_manifest_sha256')},ensure_ascii=False))
