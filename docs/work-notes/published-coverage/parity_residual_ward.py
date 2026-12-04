"""Sixteen actual winch duties for the two new defensive operations on the frozen trials."""
import json,subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from library import HERE,TMP,write
from prepare import readzip,writezip
from run_trial import digest
from parity_residual_run import WORK,PARITY
PATHS={'Illrigger/Painkiller/IllriggerRevised':('commandZero','You Die on My Command!',30),
       'Pugilist/Street Saint/Pugilist2024':('saintAura','Aura of Resilience',10)}

def run(a):
    parent=TMP/'parity-joint-controls';dst=WORK/'ward';dst.mkdir(exist_ok=True)
    base=parent/'ward-engine/ward_rolls.mjs'
    s=base.read_text('utf8')
    after='if(m.kind==="radiantresist"&&!h.arrow&&h.dist[j]<=m.reach&&operatorHP>0)resisted=true;'
    assert s.count(after)==1
    s=s.replace(after,after+'\n          if(m.kind==="saintAura"&&h.arrow&&h.dist[j]<=10&&operatorHP>0)resisted=true;')
    after='if(hp[j]<=0&&ward[j]){hp[j]=1;ward[j]=0;}'
    assert s.count(after)==1
    s=s.replace(after,after+'''
        if(hp[j]<=0&&-hp[j]<maximum[j]&&operatorHP>0&&!react){
          for(let e=0;e<2;e++)if(effects[e].kind==="commandZero"&&active[e]===1&&uses[e]>0&&h.dist[j]<=30){
            react=true;uses[e]--;hp[j]=1;break;
          }
        }''')
    exe=dst/'ward_rolls.mjs';exe.write_text(s,'utf8')
    def one(lv):
        f=f'level-{lv}.json.gz';source=next((p for p in (parent/'production/legacy-in'/f,PARITY/'production/legacy-in'/f) if p.exists()),None)
        if not source:return []
        doc=readzip(source);req=doc['req'];out={};evidence=[]
        for key,(kind,name,reach) in PATHS.items():
            ids=doc['families'].get(key)
            if not ids:continue
            extra=dict(kind=kind,name=name,action='bonus' if kind=='saintAura' else 'passive',resource='residual/'+kind,reach=reach,targets=4,uses=1,dice=0,sides=1,flat=0,concentration=False)
            oldmoves=req['moves'];newmoves=[*oldmoves,extra]
            rows=[req['profiles'][int(i)] for i in ids]
            def batch(moves,hh,app,runner):
                pkt={**req,'moves':moves,'profiles':[{**p,'options':[*p['options'],len(moves)-1] if app else p['options']} for p in hh]}
                r=subprocess.run(['node',str(runner)],input=json.dumps(pkt,ensure_ascii=False).encode(),capture_output=True)
                if r.returncode:raise RuntimeError(r.stderr.decode('utf8','replace')[-1500:])
                return json.loads(r.stdout)
            before=batch(oldmoves,rows,False,base);after=batch(newmoves,rows,True,exe)
            rates=list(ids.values())
            def values(answers):return [[sum(v*r[sc][metric][j] for v,r in zip(rates,answers)) for metric,j in (('values',7),('defense',0))] for sc in range(16)]
            b,n=values(before),values(after);out[key]=n
            evidence.extend((lv,key,i,b[i][0],n[i][0],b[i][1],n[i][1],digest(source)) for i in range(16))
        writezip(dst/f,out);return evidence
    with ThreadPoolExecutor(a.jobs) as pool:ev=[r for chunk in pool.map(one,[n for n in a.levels if n>=11]) for r in chunk]
    write('parity-residual-ward.csv',['等级','身份','情境编号','旧守闸与交接','新守闸与交接','旧独立防护','新独立防护','原有输入SHA256'],ev)
    print(len(ev),'controlled winch results',flush=True)
