"""Deduplicate unresolved source clauses by their actual text and document the reason for each carry-forward."""
from collections import Counter,defaultdict
from pathlib import Path
from functools import cache
import gzip,json,re,sys
from library import catalogue,plain,sha,read,write,HERE,TMP
from casting_book import grant_rows,mapped_level

@cache
def core_evidence():
    folder=HERE.parent/'official-subclass-trial'
    if str(folder) not in sys.path:sys.path.insert(0,str(folder))
    from registry import NOTES,RULES
    return ({k:dict(v) for k,v in NOTES.items()},{k:{n for n,op,val,mode,gate in v} for k,v in RULES.items()})

def classification(s,lv,f,text,totals):
    n=f['name'];lo=text.casefold();core,registered=core_evidence()
    effective=s.mapped or s.key
    if s.mapped and effective in core and n in core[effective]:
        return ('场测已有同源领域操作' if n in registered.get(effective,set()) else '沿用同源领域既有判词',core[effective][n])
    if s.mapped and (lv>=99 or n in ('Potent Spellcasting','Divine Strike','Blessed Strikes')):
        return '映射层级排除','神圣奇术按项目3/6/10/14级导入'
    if s.source=='TLotRR' and n in ('Craft or Virtue','Virtue'):
        return '构筑分支仍需差量','现行构筑走能力成长，选择工艺或文化美德会替换本级投资'
    if n in ('Revealed Arcana','Unsealed Arcana') and s.branch and grant_rows(s.key):
        if any(typ==('onceSlot' if n=='Revealed Arcana' else 'free') for _,typ,_ in grant_rows(s.key)):
            return '已由特定宗主的备法及次数处理','7级限次花契位或15级限次免槽'
    if s.cls in ('Treasure Hunter','Scholar','Expert Sidekick') and n=='Expertise':
        return '已由底盘固定专精选项处理','physiology.extra_exp 逐级启用，合法职业选择替代'
    if n=='Sidekick Class':
        return '底盘选择指引','原生生物/本职/对应角色在卡表固定'
    if n.lower() in ('kindred feat','esoteric theories','interdict boons','martial maneuvers'):
        return '需核固定构筑的实际选项','属于合法选择池，不能视作一次获得所有选项'
    if s.cls=='Warden' and s.source=='TLotRR' and n in ('Warded Lands improvement','Shadow-Lore improvement'):
        return '同一底盘渐进选择','增加所护土地或敌种；需由当日选中类别决定'
    if s.cls=='Blood Hunter' and n=='Blood Maledict Improvement':
        return '已由底盘资源表处理','body_pools 的1/2/3/4各休息区间次数'
    if n=='Bonus Cantrip' and grant_rows(s.key):
        return '核对追加法术领取','需确认该戏法进入当时可用法表'
    if re.fullmatch(r'(?:\d+(?:st|nd|rd|th)-level [\w ]+ feature\s+)?(?:at |when you reach |starting at |beginning at )\d+(?:st|nd|rd|th) level, (?:you gain|you receive) (?:a|an|the) (?:new |additional )?feature (?:from|granted by).{3,100}\.',lo):
        return '指向下级规则','实际效果归入被指向的具名能力'
    flavor_patterns=(r'roll (?:on|1d\d+ on) the .{1,50} table to determine (?:how|the appearance|a quirk|your relationship)',
                     r'for inspiration when choosing (?:your|a) (?:appearance|name|outlook|relationship)',
                     r'you can roll on or choose a result.{0,60}to inspire your character')
    if any(re.search(p,lo) for p in flavor_patterns) and not re.search(r'damage|gain proficiency|saving throw|checks? [um]',lo):
        return '当前题库无独立动作','该段生成角色外观、性格或叙述提示'
    if any(q in lo for q in ('finish a week','during downtime','spend a week','spend a month','one month','fellowship phase')):
        return '长线或设定题条件','须在给定日程内有明确周/月准备期或伙伴阶段'
    if any(q in lo for q in ('choose one of the following','choose a number','gain one of the following','two of the following','you learn one','choose a spell')):
        return '需核固定构筑的实际选项','先检查锁定模式、限定数量与替代掉的选项'
    if totals[s.key]==0:return '优先差量：子职自有操作尚空','先核能在基准题中改变一个判断、HP、目标或动作的首项'
    if any(q in lo for q in ('without expending a spell slot','up to five','extra attack','regain all','succeeds instead','vulnerability','saving throw','hit points','concentration','bonus action','reaction','teleport')):
        return '需核动作/资源竞争或场景结果','参照当级本职可用行动、剩余预算、同场目标及原文条件'
    return '尚需逐项确认','不能以无增量替代未判定'

def run():
    subjects=catalogue()[0];indexed={}
    counts={r['身份']:int(r['逐项操作']) for r in read(HERE/'source-effects-counts.csv')}
    for s in subjects.values():
        for raw,f in s.features:indexed[s.key,raw,f['name']]=f
    old=list(read(HERE/'source-effects-audit.csv.gz')); groups=defaultdict(list);zero=defaultdict(list)
    for e in old:
        if e['核对状态']!='需逐项核对或建立操作':continue
        s=subjects[e['身份']];raw=int(e['原始级']);f=indexed[s.key,raw,e['特性']]
        t=plain(f.get('entries',[]));key=sha(re.sub(r'\s+',' ',t).strip().casefold())
        state,note=classification(s,int(e['映射级']),f,t,counts)
        groups[key].append((s.key,s.source,raw,int(e['映射级']),e['特性'],state,note))
        if not s.mapped and counts[s.key]==0:zero[s.key].append([raw,f['name'],t])
    rows=[]
    for ident,entries in groups.items():
        active=' / '.join(k for k,*_ in entries)
        for k,src,raw,lv,n,st,why in entries:
            rows.append((st,ident[:16],src,k,raw,lv,n,len(entries),active,why))
    write('source-effects-pending.csv.gz',['处置','原文组指纹','来源','身份','原始级','映射级','能力','同文身份级次数','同文去重入口','依据或实测条件'],sorted(rows))
    write('source-effects-priority.csv',['处置','身份特性行','同文组数','不同身份数'],((st,sum(q[0]==st for q in rows),len({q[1] for q in rows if q[0]==st}),len({q[3] for q in rows if q[0]==st})) for st in sorted({q[0] for q in rows})))
    TMP.mkdir(parents=True,exist_ok=True)
    (TMP/'source-actions-open-cases.json.gz').write_bytes(gzip.compress(json.dumps(zero,ensure_ascii=False).encode('utf8'),mtime=0))
    print(len(rows),len(groups),len(zero),Counter(q[0] for q in rows),flush=True)
if __name__=='__main__':run()

