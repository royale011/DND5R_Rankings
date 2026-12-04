"""Compare complete weighted families, replay changed subjects, and splice only validated results with identical controls."""
from pathlib import Path
from functools import cache
import argparse,json,hashlib
from library import HERE,TMP,CORE,catalogue,read,stable,write,SUCCESSORS
from prepare import readzip,writezip
from run_trial import digest
VERIFIED_CONTROLS={'Ref',*CORE}
def data_name(lv):return f'level-{lv}.json.gz'
def signatures(doc):
    hashes=[]
    for p in doc['profiles']:
        # This bibliography-only repair retains the same printed UA feature.
        if p.get('publication',{}).get('source')=='UAWarlockAndWizard':
            p={**p,'publication':{**p['publication'],'source':'UAWizardRevisited'}}
        hashes.append(hashlib.sha256(stable(p).encode()).hexdigest())
    return {key:hashlib.sha256(stable([[[[sorted(hashes[i] for i in ids),round(w,14)] for ids,w in draws] for draws in stock] for stock in wins]).encode()).hexdigest()
            for key,wins in doc['families'].items()}
def deltas(origin,current):
    from source_actions_delta import RULES as FIRST
    from source_actions_delta2 import RULES as SECOND
    from source_actions_delta3 import RULES as THIRD
    RULES=set(FIRST)|set(SECOND)|set(THIRD)
    ss=catalogue()[0];selection={};stats=[]
    for lv in range(1,21):
        old=signatures(readzip(origin/data_name(lv)));new=signatures(readzip(current/data_name(lv)))
        dif=set(new)-set(old); reasons={k:'新增身份或书目对照' for k in dif}
        from late_book_cases import reasons as permission_changes
        revised=permission_changes(lv)
        for k in set(new)&set(old):
            s=ss.get(k.removesuffix(' [关联出版物]'))
            if not s or k in VERIFIED_CONTROLS:continue
            src=s.mapped or s.key
            if old[k]!=new[k]:reasons[k]='人物表、准备、装备或含条件操作改变';dif.add(k)
            elif s.key in revised:reasons[k]=revised[s.key];dif.add(k)
            elif src in RULES and lv>=3:reasons[k]='修正具名动作的执行语义';dif.add(k)
            elif s.cls not in CORE:
                reasons[k]='核对该底盘的近远距离选择、同伴、原生动作与实际资源池';dif.add(k)
            elif s.book in ('ValdaPlayerPack','ValdaPlayerPack2') and lv>=4:
                reasons[k]='重核生命骰兑换与专长占位';dif.add(k)
        selection[str(lv)]=sorted(dif)
        stats.extend((k,lv,v) for k,v in reasons.items())
    (current/'selection.json').write_text(json.dumps(selection,ensure_ascii=False,indent=2),'utf8')
    write('replayed-inputs.csv','身份 等级 改算依据'.split(),stats)
    print('subject-levels',sum(map(len,selection.values())),flush=True)
def combined(origin,current,label='main',delta='delta',dest='release',levels=None):
    specification=json.loads((current/'selection.json').read_text('utf8'));audit=[]
    old=origin/'batches'/label;new=current/'batches'/delta;out=current/'batches'/dest
    complete=current/'batches'/'refit';again=set()
    for p in sorted(old.glob('*/*/level-*.json.gz')):
        lv=int(p.name.split('-')[1].split('.')[0])
        if levels is not None and lv not in levels:continue
        if len(p.relative_to(old).parts)!=3:continue
        anchor=p.with_name(p.name.replace('.json.gz','.receipt.json'))
        if not anchor.is_file() or digest(p)!=json.loads(anchor.read_text('utf8'))['result']:raise ValueError(('old receipt',p))
        relative=p.relative_to(old)
        path=complete/relative if (complete/relative).is_file() else new/relative;a=readzip(p)
        slot='data' if 'data' in a else 'all' if 'all' in a else 'rows'
        def identity(r):return r['key'] if isinstance(r,dict) else r[0]
        def group(rows):
            out={}
            for i in rows:out.setdefault(identity(i),[]).append(i)
            return out
        initial={k:v for k,v in group(a[slot]).items() if k.removesuffix(' [关联出版物]') not in SUCCESSORS}
        changed=set(specification[str(lv)])&initial.keys()
        used=0
        if path.exists():
            check=path.with_name(path.name.replace('.json.gz','.receipt.json'))
            if not check.exists() or digest(path)!=json.loads(check.read_text('utf8'))['result']:raise ValueError(('new receipt',path))
            b=readzip(path)
            for k in ('n','screen','seed','seeds','training','condition'):
                if k in a and a[k]!=b.get(k):raise ValueError(('sampling mismatch',k,p))
            replacements=group(b[slot])
            full=not (set(initial)-set(replacements))
            unequal=False
            for k in VERIFIED_CONTROLS&initial.keys()&replacements.keys():
                standard=lambda r:[{i:v for i,v in z.items() if i!='inherit'} if isinstance(z,dict) else z for z in r]
                if standard(initial[k])!=standard(replacements[k]):unequal=True
            if unequal and not full:
                again.add((relative.parts[0],relative.parts[1][:-1],lv));continue
            missing=changed-replacements.keys()
            if missing:raise ValueError(('unreplayed subjects',p,missing))
            for k,v in replacements.items():
                if full or k not in VERIFIED_CONTROLS:initial[k]=v;used+=1
        elif changed:raise ValueError(('missing changed batch',path,changed))
        a[slot]=[row for k in sorted(initial) for row in initial[k]]
        final=out/p.relative_to(old);writezip(final,a)
        audit.append((str(final.relative_to(out)),digest(p),digest(path) if path.exists() else '',used,len(initial),digest(final)))
    for path in new.glob('*/*/level-*.json.gz'):
        if levels is not None and int(path.name.split('-')[1].split('.')[0]) not in levels:continue
        rel=path.relative_to(new);destination=out/rel
        if (old/rel).is_file():continue
        checked=path.with_name(path.name.replace('.json.gz','.receipt.json'))
        if not checked.exists() or digest(path)!=json.loads(checked.read_text('utf8'))['result']:raise ValueError(path)
        writezip(destination,readzip(path));audit.append((str(rel),'',digest(path),'新环境',0,digest(destination)))
    receipt=(out/'receipt.csv').resolve() if levels is not None else 'release-batches.csv'
    write(receipt,'场景批次 原批指纹 差量批指纹 有效替换身份 参与身份数 合成指纹'.split(),audit)
    pending=(out if levels is not None else current)/'full-rematches.json'
    pending.write_text(json.dumps(sorted(again),ensure_ascii=False),'utf8')
    if again:raise ValueError((len(again),'有普通对照改变，需要用全组重测；范围已写入 full-rematches.json'))
def cli():
    ap=argparse.ArgumentParser();ap.add_argument('step',choices=('diff','merge'));ap.add_argument('--old',type=Path,default=TMP/'frozen')
    ap.add_argument('--new',type=Path,default=TMP/'release');ap.add_argument('--levels',nargs='+',type=int);a=ap.parse_args()
    if a.step=='diff':deltas(a.old,a.new)
    else:combined(a.old,a.new,dest='tier-check' if a.levels else 'release',levels=a.levels)
if __name__=='__main__':cli()
