"""Release complete personal figures independently from the staff, allies and extreme equipment."""
import argparse
from collections import Counter,defaultdict
from decimal import Decimal
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
import time
import sys

from official_damage_atomic import replace
from official_damage_barbs_inputs import OUT,HERE,SCRATCH,original,entry,key_digest,rows,save
from official_damage_barbs_publish import load
from dpr.resource_matrix.model import LANES,CN,tier


def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def manifest(path,data):
    with NamedTemporaryFile(dir=path.parent,mode='w',delete=False,encoding='utf8') as f:
        tmp=Path(f.name);f.write(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    replace(tmp,path)


def official():
    from official_damage_barbs_run import stamp
    from official_damage_barbs_kernel import program
    meta=OUT/'official-barbs-dpr-personal-metadata.json';source=OUT/'official-barbs-dpr-personal-ready.csv.gz'
    terms=OUT/'official-barbs-dpr-personal-terms.csv.gz';keys=set(original())
    if len(keys)!=18360 or len({i for i,_,_ in keys})!=153:raise ValueError('官方个人应含151个被评身份与2个对照')
    if not meta.is_file():return None
    cert=json.loads(meta.read_text('utf8'));given=sha(source);terms_sha=sha(terms)
    if (cert['sha256'],cert['rules'],cert['dice'])!=(given,stamp(),program()[1]):return None
    paid=defaultdict(list)
    for r in rows(terms):
        weight=float(r['配置份额']);p=float(r['银光实备份额']);v=[]
        for attr in ('N归因%','own归因%','N有效%','own有效%'):
            a=float(r['原'+attr]);b=float(r['实备'+attr]);v.append(weight*(a if a==b else math.fsum(((1-p)*a,p*b))))
        paid[r['身份'],int(r['等级']),r['lane']].append((r['DPR配置'],weight,*v))
    seen=set();costed=zero=0
    for r in rows(source):
        key=r['身份'],int(r['等级']),r['lane'];who,lv,l=key
        if key in seen or key not in keys:raise ValueError(('个人范围或重复',key))
        seen.add(key);share=entry(who,lv)[0]
        if not share:
            values=[original()[key][x] for x in ('N可归因%','own可归因%','N有效%','own有效%')];zero+=1
        else:
            group=paid.get(key,[])
            if not group or len({x[0] for x in group})!=len(group) or abs(math.fsum(x[1] for x in group)-1)>1e-12:raise ValueError(('原配置未能返算',key))
            values=[str(math.fsum(x[j] for x in group)) for j in range(2,6)];costed+=1
        if any(Decimal(str(v))!=Decimal(r[col]) for v,col in zip(values,('N可归因%','own可归因%','N有效%','own有效%'))):
            raise ValueError(('本人端点未逐位复原',key,values))
    if sha(source)!=given or sha(terms)!=terms_sha:return None
    if len(seen)!=cert['rows']:raise ValueError('个人行数与生成方凭证不符')
    info={'complete':seen==keys,'rows':len(seen),'expected':len(keys),'file':source.name,'filename':source.name,'sha256':given,
          'rules':cert['rules'],'dice':cert['dice'],'referenceIdentities':2,'officialIdentities':151,'no_self_SCC_cells':zero,
          'paid_cells_rebuilt_from_cards':costed,'whole_grid_checked':seen==keys,'terms':terms.name,'terms_sha256':terms_sha}
    manifest(OUT/'official-damage-personal-run.json',info)
    return info


def extended():
    if os.name!='nt':return _extended()
    import ctypes
    from ctypes import wintypes as w
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.CreateMutexW.argtypes=(w.LPVOID,w.BOOL,w.LPCWSTR);kernel.CreateMutexW.restype=w.HANDLE
    kernel.WaitForSingleObject.argtypes=(w.HANDLE,w.DWORD);kernel.WaitForSingleObject.restype=w.DWORD
    kernel.ReleaseMutex.argtypes=(w.HANDLE,);kernel.CloseHandle.argtypes=(w.HANDLE,)
    handle=kernel.CreateMutexW(None,False,'Local\\DND5R-Expansion-Personal-DPR-Publication')
    if not handle:raise ctypes.WinError(ctypes.get_last_error())
    try:
        if kernel.WaitForSingleObject(handle,0xffffffff) not in (0,128):raise ctypes.WinError(ctypes.get_last_error())
        try:return _extended()
        finally:kernel.ReleaseMutex(handle)
    finally:kernel.CloseHandle(handle)


def _extended():
    from extension_damage import code_stamp, revision, ident
    from extension_damage_sources import subjects,book_cases,SHELF_NAMES
    from extension_damage_kernel import program
    from extension_damage_publish import accepted_folders,book_key
    from official_apothecary_dpr import amend,edition
    from official_damage_barbs_extension import combined
    from official_extension_personal import approved,directory as projected_dir,revision as projected_revision
    ss=subjects();cells=[];actual=set();expected=set();provenance=Counter();shelves=Counter()
    for who,s in ss.items():
        expected.update((who,SHELF_NAMES[b],lv,l) for b in book_cases(s) for lv in range(1,s.limit+1) for l in LANES)
    if len(expected)!=14640 or len(ss)!=116:raise ValueError('扩展原书、关联和单换版本总网格不符')
    eligibility=HERE/'extension-damage-barbs-seats.csv';fee=sha(eligibility)
    rules=key_digest([code_stamp(),edition(),fee,'native N and own; no staff and no teammate'])
    frozen=OUT/'extension-damage-personal-run.json'
    if frozen.is_file():
        locked=json.loads(frozen.read_text('utf8'))
        if locked.get('complete') and locked.get('rows')==14640 and locked.get('rules')==rules and sha(OUT/locked['file'])==locked['sha256']:return locked
    folders=accepted_folders(revision());handled=set();dice=program()[1];paid_cards={};common_terms=0
    independent=approved();proj={p.name:p for p in projected_dir().glob('*.json.gz')} if independent else {}
    def publish_groups(who,lv,by,explanation):
        s=ss[who]
        if by.keys()!={(b,l) for b in book_cases(s) for l in LANES}:raise ValueError(('书架或分项漏列',who,lv))
        for (b,l),parts in by.items():
            parts.sort(key=lambda r:r[0]);weights=[p[1] for p in parts]
            if len({p[0] for p in parts})!=len(parts) or abs(math.fsum(weights)-1)>1e-12:raise ValueError(('固定卡份额',who,lv,l))
            values=[math.fsum(p[1]*p[j] for p in parts) for j in range(3,7)];k=who,SHELF_NAMES[b],lv,l
            if k in actual or k not in expected or any(not math.isfinite(v) or v< -1e-8 or v>100+1e-8 for v in values):raise ValueError(k)
            actual.add(k);shelves[b]+=1;proof=key_digest([(p[0],p[1],p[2],*p[3:]) for p in parts]);provenance[explanation]+=1
            cells.append((who,SHELF_NAMES[b],book_key(who,b),s.cls,lv,tier(lv),CN[l],l,*values,len(parts),proof,rules,dice))
    def personal_terms(d):
        if d['rules']!=projected_revision() or d['dice']!=dice:raise ValueError(('独立个人修订或物理不合',d['who'],d['level']))
        by=defaultdict(list)
        for b,label,w,l,h,src,*nums in d['parts']:by[b,l].append((label,w,h,*nums))
        return by
    for folder,good,explanation in folders:
        for file in folder.glob('*-subject.json.gz'):
            data=load(file);who,lv=data['identity'],data['level'];s=ss[who]
            if (who,lv) in handled or good and not good(s.cls,who,lv):continue
            if data['revision'][:16]!=folder.name[5:] or s.cls!=data['cls'] or not 1<=lv<=s.limit:raise ValueError(file)
            data=amend(data,'baseline')
            if data is None:continue
            handled.add((who,lv));by=defaultdict(list)
            for sheet,choice in data['choices'].items():
                if 'Silvery Barbs' in choice['prepared']:raise ValueError(('扩展固定卡已准备本人银光',who,lv,sheet))
                paid_cards[who,lv,sheet]=key_digest(sorted(choice['prepared']))
            for key,b,label,w,l,h,source in data['records']:
                if key!=who:raise ValueError(('扩展身份错位',who,key))
                v=data['values'][h]
                by[b,l].append((label,w,h,v['N']['attributed'],v['own']['attributed'],v['N']['pct'],v['own']['pct']))
            matching=proj.pop(key_digest(who)[:18]+f'-{lv}.json.gz',None)
            if matching:
                other=personal_terms(load(matching))
                for group,items in by.items():
                    fix=lambda raw:{l:(w,*vals) for l,w,h,*vals in raw}
                    if fix(items)!=fix(other[group]):raise ValueError(('原固定卡与个人抽样未逐位重合',who,lv,group))
                    common_terms+=len(items)
            publish_groups(who,lv,by,explanation)
    for path in proj.values():
        d=load(path);who,lv=d['who'],d['level'];s=ss[who]
        if (who,lv) in handled or s.cls!=d['cls'] or not 1<=lv<=s.limit:raise ValueError(path)
        handled.add((who,lv))
        for sheet,known_sha in d['checked_known'].items():paid_cards[who,lv,sheet]=known_sha
        publish_groups(who,lv,personal_terms(d),'完整候选按N/own允许的费用和相同部署逐项复算')
    done=actual==expected
    if done and dict(shelves)!={0:12480,1:2040,2:120}:raise ValueError(('书架构成',shelves))
    cells.sort(key=lambda r:(r[0],r[1],r[4],LANES.index(r[7])))
    name='extension-damage-personal-'+('' if done else 'ready-')+'levels.csv.gz'
    head=('身份','书架','计算身份','本职','等级','Tier','分项','lane','N可归因%','own可归因%','N有效%','own有效%','固定配置数','本人选卡及物理SHA256','规则指纹','投骰指纹')
    save(OUT/name,head,cells)
    info={'complete':done,'rows':len(cells),'expected':len(expected),'file':name,'filename':name,'sha256':sha(OUT/name),'rules':rules,'dice':dice,
          'optional_formula_rules':edition(),'base_rules':code_stamp(),'same_personal_resources_with_extension_SCC_dice':combined()[1],
          'structural_SCC_eligibility_file':eligibility.name,'eligibility_sha256':fee,'expectedClasses':23,'eligibleIdentities':116,
          'fixed_builds_checked_for_SCC':len(paid_cards),'fixed_menu_sha256':key_digest(sorted((*k,v) for k,v in paid_cards.items())),
          'native_SCC_paid_or_free':0,'raw_full_physical_and_projection_compared_terms':common_terms,
          'personal_solver_if_used':projected_revision() if independent else None,
          'original_rows':shelves[0],'related_rows':shelves[1],'selective_rows':shelves[2],'scoped_reuse_cells':dict(provenance),'whole_grid_checked':done}
    manifest(OUT/('extension-damage-personal-'+('' if done else 'ready-')+'run.json'),info)
    return info


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--watch',action='store_true');a=p.parse_args()
    source_files=('official_damage_personal_release.py','official_extension_personal.py','official_apothecary_dpr.py')
    stamp=lambda:hashlib.sha256(b'\0'.join((HERE/n).read_bytes() for n in source_files)).hexdigest();initial=stamp()
    final=set();counts={};last_source={}
    while True:
        if a.watch and stamp()!=initial:os.execv(sys.executable,[sys.executable,*sys.orig_argv[1:]])
        # A checkpoint is only a wake-up signal. Each signing pass reads the
        # unrounded fixed figures and verifies the actual identity grid.
        from official_damage_barbs_progress import snapshot
        from extension_damage_audit_progress import snapshot as ext_status
        from official_extension_personal import extra_cells
        ps=snapshot()[2];es=ext_status()['counts']['reached']+extra_cells()
        for label,n,need,method in (('official',ps,18360,official),('extension',es,14640,extended)):
            if label in final:continue
            if last_source.get(label)==n:continue
            if not a.watch or n-counts.get(label,0)>=180 or n==need:
                if label=='official':
                    path=OUT/'official-barbs-dpr-personal-metadata.json'
                    if not path.is_file() or json.loads(path.read_text('utf8'))['rows']<n:
                        from official_damage_barbs_publish import personal
                        personal()
                info=method()
                if info:
                    counts[label]=info['rows']
                    if info['rows']>=n:last_source[label]=n
                    print(label,info['rows'],'/',need,info['complete'],info['sha256'],flush=True)
                    if info['complete']:final.add(label)
        if not a.watch or len(final)==2:break
        time.sleep(120)
