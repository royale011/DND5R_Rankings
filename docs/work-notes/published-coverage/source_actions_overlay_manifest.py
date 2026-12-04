"""Freeze exactly the three source overlays and distinguish rule coverage from field results."""
from collections import Counter,defaultdict
from pathlib import Path
import csv,gzip,hashlib,io,json,re,subprocess,sys
from library import HERE,ROOT,read,write

INPUT_FILES=('source_actions_delta.py','source_actions_delta.mjs','source_actions_delta2.py','source_actions_delta2.mjs','source_actions_delta3.py','source_actions_delta3.mjs','source-effects-target-sizes.json')
PROOFS=('source-effects-delta.csv','source-effects-delta2.csv','source-effects-delta3.csv','source-effects-delta-controls.csv','source-effects-delta2-controls.csv','source-effects-delta3-controls.csv','source-effects-controls.csv','source-effects-pending.csv.gz','source-effects-priority.csv','source-effects-valda-shared.csv','source-effects-valda-differences.csv','source-effects-valda-editions.csv')
MANIFEST='source-effects-freeze-3.json'
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def raw_rows(f):
    with open(HERE/f,encoding='utf-8-sig',newline='') as s:return list(csv.reader(s))[1:]
def keygroup(v):return ' '.join(v.split()).casefold()
def main():
    prior=json.loads((HERE/'source-effects-freeze.json').read_text('utf8'))
    assert all(h(HERE/n)==v for n,v in prior['source_rules_sha256'].items())
    frozen=set();effects=defaultdict(list);tests=defaultdict(list);waves=[]
    rows=list(read(HERE/'source-effects-counts.csv'))
    zero={e['身份'] for e in rows if int(e['逐项操作'])==0 and int(e['仍需核对的特性'])>0}
    assert len(zero)==65
    for wav,(f,c) in enumerate(zip(PROOFS[:3],PROOFS[3:6]),1):
        keys=set()
        for r in raw_rows(f):
            if wav==1:k,src,level,n,kind,conditions=r
            else:k,level,n,kind,conditions=r
            effects[k].append((wav,int(level),n,kind));keys.add(k)
        trial=raw_rows(c)
        for r in trial:tests[r[0]].append((wav,r))
        waves.append({'id':wav,'subjects':len(keys),'pairs':len({(r,n) for r in keys for w,l,n,kd in effects[r] if w==wav}),'tests':len(trial),'subjects_with_isolated_witness':len({r[0] for r in trial})})
        frozen.update(keys)
    known_missing=zero-frozen
    controls={"Druid/Circle of the Beast (UA)/UADruid","Druid/Circle of the Stream (UA)/UADruid","Sorcerer/Royal Blood (UA)/UADND2014Legacy"}
    assert known_missing==controls,known_missing
    old=list(read(HERE/'source-effects-pending.csv.gz'))
    satisfied={(k,n) for k,rs in effects.items() for w,lv,n,kd in rs}
    nmatch=sum((r['身份'],r['能力']) in satisfied for r in old)
    counters=Counter()
    tri=[]
    for r in old:
        key=r['身份'];name=r['能力'];marker=(key,name)
        if marker in satisfied:
            label='后续源规则已入表'
            if any(name in test for _,row in tests[key] for test in row):
                label='源规则与具名独立测试均可定位'
        else:label=r['处置']
        tri.append((key,r['映射级'],name,r['原文组指纹'],r['处置'],label))
        counters[label]+=1
    write('source-effects-followup.csv.gz',['身份','有效取得级','具名特性','去重原文','冻结时状态','第三批结束状态'],tri)
    ledger=[]
    for k in sorted(zero|frozen):
        rs=effects[k];wins=tests[k];cls=('原始资格待标引，本地对照' if k in controls else '领域→神圣奇术映射' if k.startswith('Wizard/Theurgy/') else '有署名本职子职')
        ledger.append((k,cls,'/'.join(map(str,sorted({r[0] for r in rs}))) or '—',min((r[1] for r in rs),default='—'),len(rs),len(wins),len({r[2] for r in rs}),' / '.join(sorted({r[3] for r in rs}))))
    write('source-effects-affected.csv',['身份','归属','差量包','最早影响等级','具名操作','独立控制行数','具名特性数','操作类型'],ledger)
    legal=[k for k in frozen if not k.startswith('Wizard/Theurgy/')]
    manifest={'base_manifest':h(HERE/'source-effects-freeze.json'),'base_identities':prior['identities'],'base_features':prior['feature_rows'],'base_operational_rows':prior['named_effect_rows'],'source_modules':{n:h(HERE/n) for n in INPUT_FILES},'evidence':{n:h(HERE/n) for n in [*PROOFS,'source-effects-affected.csv','source-effects-followup.csv.gz']},'waves':waves,'distinct_affected':len(frozen),'previously_empty_published':len(set(legal)&zero),'unattributed_controls_remaining':sorted(known_missing),'initial_unresolved_cases':len(old),'initial_distinct_text_groups':len({r['原文组指纹'] for r in old}),'now_declaratively_registered_from_that_queue':nmatch,'followup_status':dict(counters),'scope':'593 frozen identity snapshot; separately published source and field snapshots may have other sizes','overall_scores':False}
    (HERE/MANIFEST).write_text(json.dumps(manifest,ensure_ascii=False,sort_keys=True,indent=2)+'\n','utf8')
    print(json.dumps({k:manifest[k] for k in ('waves','distinct_affected','previously_empty_published','initial_unresolved_cases','now_declaratively_registered_from_that_queue')},ensure_ascii=False))
def verify():
    source=json.loads((HERE/MANIFEST).read_text('utf8'))
    assert source['base_manifest']==h(HERE/'source-effects-freeze.json')
    for kind in ('source_modules','evidence'):
        for name,stamp in source[kind].items():
            if h(HERE/name)!=stamp:raise ValueError((kind,name))
    print('third overlay frozen')
if __name__=='__main__':
    if '--check' in sys.argv:verify()
    else:main()

