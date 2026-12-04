"""Decompose the measured gain with the same permitted books, source conditions and setting share on both seats."""
from pathlib import Path
from collections import defaultdict
from functools import lru_cache
from statistics import mean
import argparse,json
from library import HERE,TMP,CORE,catalogue,read,write
from prepare import FIELD,TRIAL,readzip,evidence_identity,paid_baseline,SHARES
from casting_book import base_subject
from book_parents import register,PREFIX
from model_scores import perlevel,harm_cases,bunch,source_dpr,GROUPS
from settings import families,fraction
from dpr.resource_matrix.model import TIER_LEVELS,tier
def calculate(original,shelf,main_label,shelf_label,preview=None,levels=None,*,release=None,extension=None,bridge_file=None):
    folder=release or preview or HERE;prefix='preview-' if preview and not release else ''
    actual=list(read(folder/(prefix+'scores.csv')));tested={r['身份'] for r in actual}
    parent_map,virt=register();ss=catalogue()[0];source=source_dpr(levels=levels,core_only=True,release=release)
    by_level={(r['身份'],int(r['等级']),r['环境']):[float(r[v]) for v in ('混合实测净增pp','诗人实测净增pp')] for r in read(folder/(prefix+'score-level-net.csv.gz'))}
    cards=json.loads((TRIAL.parent/'cards.json').read_text('utf8'))['cards'];tierwise=defaultdict(list);receipts=[]
    for lv in (levels or range(1,21)):
        t=tier(lv);datasets={}
        for root,tag in ((original,main_label),(shelf,shelf_label)):
            batch=root/'batches'/tag;guard=readzip(root/'legacy'/f'level-{lv}.json.gz')
            h=harm_cases(batch,lv,source,expansion=extension);datasets[root]=(batch,guard,h,{})
        @lru_cache(None)
        def get(who,region):
            for root in ((shelf,original) if who.startswith(PREFIX) else (original,shelf)):
                batch,guard,harm,groups=datasets[root];group=batch/region/'day0'/f'level-{lv}.json.gz'
                if who not in guard or not group.is_file():continue
                if region not in groups:groups[region]=bunch(batch,region,lv)
                ds,fields=groups[region]
                if (who,(t-1)*5,0) not in ds[0]:continue
                row=perlevel(who,lv,guard,ds,fields,harm,cards,region,bridge_file,current_peers=release is not None and extension is not None)
                return [sum(v[n] for v in row['parts'].values()) for n in (0,1)]
            raise ValueError(('missing same-shelf comparator',who,lv,region))
        for who,comp in sorted(parent_map.items()):
            if who not in tested:continue
            src=ss[evidence_identity(who)]
            if lv>src.limit:continue
            chassis=base_subject(src.cls).key
            if src.cls in SHARES:chassis=paid_baseline(src.cls)
            usual=by_level[chassis,lv,'标准'];parent=get(comp,'standard')
            p=fraction(src.key,lv);region=families(src.key)[0]
            other=get(comp,region) if p else parent
            for env in ('标准','设定加权'):
                w=p if env=='设定加权' else 0.
                contextual=[x+w*(y-x) for x,y in zip(parent,other)]
                full=by_level[who,lv,env]
                resource=[a-b for a,b in zip(contextual,usual)]
                impact=[a-b for a,b in zip(full,contextual)]
                if any(abs((a-b)-c-d)>1e-8 for a,b,c,d in zip(full,usual,resource,impact)):raise ValueError((who,lv,env))
                row=(*usual,*contextual,*full,*resource,*impact)
                receipts.append((who,comp,lv,t,env,w,*row))
                tierwise[who,comp,t,env].append(row)
    header=['本职混合pp','本职诗人pp','同书同场景本职混合pp','同书同场景本职诗人pp','完整角色混合pp','完整角色诗人pp','开书或场景混合pp','开书或场景诗人pp','只加入子职混合pp','只加入子职诗人pp']
    write((folder/(prefix+'matched-book-levels.csv.gz')).resolve(),['身份','配对本职','等级','Tier','环境','专属机会份额',*header],receipts)
    out=[]
    for (k,p,t,e),rs in sorted(tierwise.items()):
        means=tuple(map(mean,zip(*rs)));out.append((k,p,t,e,len(rs),*means,mean(means[6:8]),mean(means[8:])))
    write((folder/(prefix+'matched-book-tiers.csv')).resolve(),['身份','配对本职','Tier','环境','本阶等级数',*header,'共同书架及场景中央pp','子职本身中央pp'],out)
    print(len(receipts),'paired level records;',len(out),'tiers/environments')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--main',type=Path);p.add_argument('--shelves',type=Path)
    p.add_argument('--main-label',default='complete');p.add_argument('--shelf-label',default='complete')
    p.add_argument('--preview',type=Path);p.add_argument('--levels',nargs='+',type=int)
    p.add_argument('--release',type=Path);p.add_argument('--extension-dpr',type=Path);p.add_argument('--regional-bridge',type=Path);a=p.parse_args()
    if a.levels and not a.preview:p.error('Write selected levels to a preview directory.')
    from parity_score_inputs import expansion_lanes
    current=(HERE/'parity-run.json').is_file()
    if a.main is None:a.main=TMP/'parity/production' if current else TMP/'final-production'
    if a.shelves is None:a.shelves=TMP/'parity/shelves' if current else TMP/'final-shelves'
    if current and a.main.resolve()==(TMP/'parity/production').resolve():
        a.extension_dpr=a.extension_dpr or HERE/'extension-damage-levels.csv.gz'
        a.regional_bridge=a.regional_bridge or HERE/'setting-damage-seat-bridge.csv.gz'
    calculate(a.main,a.shelves,a.main_label,a.shelf_label,a.preview,a.levels,release=a.release,
              extension=expansion_lanes(a.extension_dpr) if a.extension_dpr else None,bridge_file=a.regional_bridge)
