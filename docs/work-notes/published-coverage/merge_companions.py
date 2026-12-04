"""Insert matched companion replays, keeping the initial complete run and its receipts intact."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path
from library import CORE, HERE, read, write
from prepare import readzip, writezip
from run_trial import digest

CONTROLS = {'Ref', *CORE}

def grouped(rows):
    result = {}
    for row in rows:
        key = row['key'] if isinstance(row, dict) else row[0]
        result.setdefault(key, []).append(row)
    return result

def observed(rows):
    return [{k: v for k, v in r.items() if k != 'inherit'} if isinstance(r, dict) else r for r in rows]

def receipt_for(path):
    receipt=json.loads(path.with_name(path.name.replace('.json.gz','.receipt.json')).read_text('utf8'))
    if digest(path)!=receipt['result']:raise ValueError(('invalid batch checksum',path))
    return receipt

def verify_fixed_inputs(parent):
    left,right=parent/'production',parent/'shelves'
    for filename in ('world.json.gz','targets.json'):
        if digest(left/filename)!=digest(right/filename):raise ValueError(('incompatible control worlds',filename))
    def ordered(doc):
        ids={i for k in CONTROLS for w in doc['families'][k] for s in w for pack,_ in s for i in pack}
        encode=lambda v:json.dumps(v,ensure_ascii=False,separators=(',',':')).encode()
        keys={i:hashlib.sha256(encode(doc['profiles'][i])).hexdigest() for i in ids}
        draws={k:[[[[[keys[i] for i in pack],wgt] for pack,wgt in s] for s in win] for win in doc['families'][k]]
               for k in ('Ref',*CORE)}
        return hashlib.sha256(encode([doc['gearWeights'],draws])).hexdigest()
    rows=[]
    for lv in range(1,21):
        a,b=(ordered(readzip(p/f'level-{lv}.json.gz')) for p in (left,right))
        if a!=b:raise ValueError(('incompatible control population',lv))
        rows.append((lv,a,b))
    write('ordinary-control-inputs.csv',['等级','主样本十四对照人物与装备顺序SHA256','同书样本十四对照人物与装备顺序SHA256'],rows)

def scope_same(a,b,location):
    for k in ('n','screen','seed','seeds','training','condition','lv'):
        if a.get(k)!=b.get(k):raise ValueError(('different sampling design',location,k))

def scan(root,base_label,replay_label,all_controls=False):
    batches=root/'batches';baseline=batches/base_label;replay=batches/replay_label;again=set();reasons=[]
    source=root.parent/'production/batches/fixed-controls' if all_controls else replay
    files=baseline if all_controls else replay
    for original in sorted(files.glob('*/*/level-*.json.gz')):
        rel=original.relative_to(files);old=baseline/rel;p=source/rel
        if not old.is_file():raise ValueError(('incomplete baseline for scan',old))
        receipt_for(p)
        a,b=readzip(old),readzip(p);field=next(k for k in ('rows','data','all') if k in a)
        scope_same(a,b,rel)
        early,later=grouped(a[field]),grouped(b[field])
        bad=sorted(k for k in CONTROLS if observed(early[k])!=observed(later[k]))
        if bad:
            lv=int(p.name.split('-')[1].split('.')[0])
            again.add((rel.parts[0],rel.parts[1][:-1],lv));reasons.append((rel.as_posix(),' / '.join(bad)))
    (root/'companion-rematches.json').write_text(json.dumps(sorted(again),ensure_ascii=False),'utf8')
    write('companion-control-differences-'+root.name+'.csv',['场景批次','有实值变化的固定对照'],reasons)
    print(root.name,len(again),'complete group rematches required;',len(reasons),'seed batches')

def merge(root, base_label, replay_label, output_label, levels=None):
    batches = root / 'batches'
    old, new, dest = (batches / l for l in (base_label, replay_label, output_label))
    if len({p.resolve() for p in (old, new, dest)}) != 3:
        raise ValueError('Each batch must have its own directory')
    keys = {r['身份'] for r in read(HERE/'identities.csv') if r['本职'] == 'Tamer' or
            'Mage of Lorehold' in r['身份'] or '/Beast Conclave/' in r['身份']}
    if root.name == 'shelves':
        keys = {k for k in keys if k.startswith('base:')}
    if len(keys) != (1 if root.name == 'shelves' else 9):
        raise ValueError(('unexpected companion cohort', keys))
    previous = {}
    if base_label == 'release' or (old/'receipt.csv').is_file():
        receipt=old/'receipt.csv' if (old/'receipt.csv').is_file() else HERE/'release-batches.csv'
        previous = {Path(r['场景批次']).as_posix(): r['合成指纹'] for r in read(receipt)}
    paths = {p.relative_to(old) for p in old.glob('*/*/level-*.json.gz')}
    corrected = {p.relative_to(new) for p in new.glob('*/*/level-*.json.gz')}
    if levels:
        names={f'level-{lv}.json.gz' for lv in levels}
        paths={p for p in paths if p.name in names};corrected={p for p in corrected if p.name in names}
    for lv in (levels or range(1, 21)):
        for job in ('day0', 'day1', 'field0', 'harm0', 'harm1'):
            if Path('standard', job, f'level-{lv}.json.gz') not in corrected:
                raise ValueError(('unmeasured companion group', root.name, job, lv))
    if not corrected <= paths:
        raise ValueError(('new region without a full base batch', corrected - paths))
    ledger = []
    common_root=root.parent/'production/batches/fixed-controls'
    if not levels:
        certified=list(read(HERE/'ordinary-control-inputs.csv'))
        if len(certified)!=20 or any(r['主样本十四对照人物与装备顺序SHA256']!=r['同书样本十四对照人物与装备顺序SHA256'] for r in certified):raise ValueError('reference populations differ')
    for rel in sorted(paths):
        p, q, f = (src / rel for src in (old, new, dest))
        original = digest(p)
        if previous:
            expected = previous[rel.as_posix()]
        else:
            receipt = p.with_name(p.name.replace('.json.gz','.receipt.json'))
            expected = json.loads(receipt.read_text('utf8'))['result']
        if original != expected:
            raise ValueError(('original receipt', p, expected))
        f.parent.mkdir(parents=True, exist_ok=True)
        a=readzip(p);field=next(k for k in ('rows','data','all') if k in a);base=grouped(a[field])
        common=common_root/rel;good=None
        if not levels or common.exists():
            control_receipt=receipt_for(common);c=readzip(common);scope_same(a,c,rel)
            good=grouped(c[field])
            if set(good)!=CONTROLS:raise ValueError(('invalid shared control panel',common))
            full=batches/'companion-refit'/rel
            if full.exists():
                checked=receipt_for(full);full_data=readzip(full);scope_same(a,full_data,rel)
                members=grouped(full_data[field]);job=checked['job']
                if set(members)!=set(base) or set(job['keys'])!=set(base) or job['engine']!=control_receipt['job']['engine']:
                    raise ValueError(('incomplete full control replay',root.name,rel))
                if job['input']!=digest(root/p.name) or job['world']!=digest(root/'world.json.gz'):
                    raise ValueError(('full replay used a different population',root.name,rel))
                if any(observed(members[k])!=observed(good[k]) for k in CONTROLS):raise ValueError(('full group still differs from fixed controls',root.name,rel))
                changed=sum(observed(base[k])!=observed(members[k]) for k in members)
                shutil.copyfile(full,f)
                ledger.append((rel.as_posix(),original,'','',checked['result'],len(CONTROLS),len(members),changed,checked['result']))
                continue
            bad=sorted(k for k in CONTROLS if observed(base[k])!=observed(good[k]))
            if bad:raise ValueError(('requires full group replay',root.name,rel,bad))
        if rel not in corrected:
            missing=set(base) & keys
            if missing:raise ValueError(('missing setting replay',root.name,rel,missing))
            if not f.exists() or digest(f) != original:
                shutil.copyfile(p, f)
            ledger.append((rel.as_posix(),original,'','','',len(CONTROLS) if good else 0,0,0,original))
            continue
        receipt = json.loads(q.with_name(q.name.replace('.json.gz','.receipt.json')).read_text('utf8'))
        if digest(q) != receipt['result']:
            raise ValueError(('replay receipt',q))
        b=readzip(q);scope_same(a,b,rel);patch=grouped(b[field])
        if set(patch) != set(receipt['job']['keys']):
            raise ValueError(('incomplete replay',q))
        if set(patch) - (keys | CONTROLS) or set(patch) - set(base):
            raise ValueError(('unexpected replay keys',q,set(patch) - set(base)))
        affected = set(base) & keys
        if set(patch) & keys != affected:
            raise ValueError(('missing companion identity',rel,affected-set(patch)))
        for k in CONTROLS:
            if k not in base or k not in patch or observed(base[k]) != observed(patch[k]):
                raise ValueError(('ordinary reference changed',root.name,rel,k))
        lv=receipt['job']['tierLevel'];second_hash=''
        costed={k for k in affected if k.startswith(('Tamer/','base:Tamer/'))}
        if costed and lv>=2 and replay_label=='commanded-release':
            branch=batches/'companion-book'/rel
            signed=json.loads(branch.with_name(branch.name.replace('.json.gz','.receipt.json')).read_text('utf8'))
            second_hash=digest(branch)
            if signed['result']!=second_hash:raise ValueError(('vessel receipt',rel))
            for fkey in ('input','world','tierLevel','task','setting','n','screen','seed'):
                if signed['job'][fkey]!=receipt['job'][fkey]:raise ValueError(('vessel sampling mismatch',fkey,rel))
            more=grouped(readzip(branch)[field])
            if set(more)!=CONTROLS|costed:raise ValueError(('unexpected vessel controls',rel))
            if any(observed(more[k])!=observed(patch[k]) for k in CONTROLS):raise ValueError(('vessel reference changed',rel))
            for k in costed:patch[k]=more[k]
        changed = sum(observed(base[k]) != observed(patch[k]) for k in affected)
        for k in affected:
            base[k] = patch[k]
        a[field] = [r for k in sorted(base) for r in base[k]]
        writezip(f, a)
        ledger.append((rel.as_posix(),original,receipt['result'],second_hash,'',len(CONTROLS),len(affected),changed,digest(f)))
    write((dest/'companion-receipt.csv').resolve() if levels else 'companion-batches-'+root.name+'.csv',
          ['场景批次','完整批SHA256','随从批SHA256','器皿与双伙伴批SHA256','全组重新确认SHA256','相等对照身份数','补测身份数','实际数值变动身份数','最终SHA256'],ledger)
    print(root.name, len(paths),'groups;',len(corrected),'replayed;',sum(r[7] for r in ledger),'changed subject-groups')
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--input',type=Path,required=True)
    parser.add_argument('--base',required=True)
    parser.add_argument('--replay',default='commanded-release')
    parser.add_argument('--output',default='complete')
    parser.add_argument('--levels',nargs='+',type=int)
    parser.add_argument('--check-controls',action='store_true')
    parser.add_argument('--all-controls',action='store_true')
    args=parser.parse_args()
    if args.levels and args.output=='complete':parser.error('Use a separate output directory for selected levels.')
    if args.check_controls:
        if args.all_controls:verify_fixed_inputs(args.input.parent)
        scan(args.input,args.base,args.replay,args.all_controls)
    else:merge(args.input,args.base,args.replay,args.output,args.levels)
