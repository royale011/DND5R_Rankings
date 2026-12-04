"""Audit every source feature and expose level-qualified operations without granting rival options."""
from collections import Counter,defaultdict
from functools import cache
import json
from library import catalogue,plain,write,sha,rel
from casting_book import grant_rows,mapped_level
from mechanisms import mechanism_rows
from source_actions_parse import CORE_RULED_NAMES

SCALE_KEYS={"scales":"amount","usesScales":"uses","refreshScales":"refresh"}


def level_effects(key,level,mode='',choices=None):
    """Return active actions. If a fixed choice is missing, omit the mutually exclusive benefit.

    Use choice_options() to request both fixed-build sheets or a single changeable choice
    at the printed rest time. Conditional branches in the returned rows require a matching
    board state. Every resource event can be charged only once per activation.
    """
    s=catalogue()[0][key]
    if level<1 or level>s.limit:
        raise ValueError(f'{key}: only levels 1–{s.limit} are printed')
    choices=choices or {}
    result=[]
    for r in mechanism_rows(key,mode):
        if not r['level']<=level<=r.get('untilLevel',s.limit):
            continue
        if r.get('choiceGroup') and ('choice' not in r or choices.get(r['choiceGroup'])!=r['choice']):
            continue
        out=dict(r)
        for field,to in SCALE_KEYS.items():
            if field not in out:continue
            true_field=to
            if field=='scales':
                true_field=out.get('numericScale') or next((name for name in ('amount','count','value','sizeMax','extraProjectiles','range','uses','capacity') if name in out),to)
            for gate,new in sorted(out.pop(field).items(),key=lambda x:int(x[0])):
                if int(gate)<=level:out[true_field]=new
        result.append(out)
    return tuple(result)


@cache
def choice_options(key,level,mode=''):
    pools=defaultdict(list)
    for r in mechanism_rows(key,mode):
        if r['level']>level or not r.get('choiceGroup'):continue
        if r.get('choice') and r['choice'] not in pools[r['choiceGroup']]:
            pools[r['choiceGroup']].append(r['choice'])
    return {k:tuple(v) for k,v in pools.items()}


def wrapper(s,n,f):
    if n in CORE_RULED_NAMES or n.startswith('Ability Score Improvement'):
        return '底盘/施法/ASIs另有入口'
    if n.replace(' (UA)','').casefold()==s.name.replace(' (UA)','').casefold() or n.lower().endswith((' feature',' features')):
        return '检索标题/进阶指针'
    if n in ('The Onus of Lycanthropy','Paladin Oaths','Divine Oath','Otherworldly Patron','Blood Hunter Order'):
        return '背景或选择入口'
    if all(isinstance(x,dict) and x.get('type','').startswith('ref') for x in f.get('entries',[])):
        return '指向实际特性的引用'
    return ''


def export():
    ss=catalogue()[0];audit=[];rows=[];totals=[]
    for s in ss.values():
        modes=('attacker','defender') if s.cls=='Warrior Sidekick' else ('灵能支援','灵能作战') if s.cls=='Mystic' else ('','14先') if s.source=='UA2021MagesOfStrixhaven' and s.cls in ('Bard','Sorcerer') else ('',)
        effects=[]
        for mode in modes:
            for r in mechanism_rows(s.key,mode):
                if not 1<=r['level']<=s.limit:continue
                effects.append(r)
                rows.append((s.key,mode,r['level'],r['name'],r['kind'],r.get('clause','hand'),r.get('condition',''),r.get('choiceGroup',''),r.get('resource',''),r.get('action','passive'),json.dumps(r,ensure_ascii=False,sort_keys=True,separators=(',',':'))))
        tall=Counter()
        for raw,f in s.features:
            n=f['name'];lv=mapped_level(s,raw,n)
            if lv>s.limit:continue
            match=[r for r in effects if r.get('feature',r['name'])==n]
            status=wrapper(s,n,f)
            if match:
                status='逐条规则' if any(not r.get('originText') for r in match) else '已析出明确操作，余句见源文'
            elif 'spell' in n.casefold() and ('table' in str(f.get('entries',[])) or 'Spells' in n) and grant_rows(s.key):
                status='命名法表另有入口'
            elif s.group in ('官方','EGW对照') and s.source!='DnDBeyondDrops':
                status=status or '核对既有官方专属规则'
            elif s.mapped and ('proficien' in n.casefold() or n in ('Divine Strike','Potent Spellcasting','Blessed Strikes')):
                status='项目兼容条款排除'
            else:
                status=status or '需逐项核对或建立操作'
            tall[status]+=1
            audit.append((s.key,s.source,raw,lv,n,status,len(match),','.join(sorted({r['kind'] for r in match})),rel(s.path),sha(f)))
        totals.append((s.key,s.source,s.limit,len(s.features),len(effects),sum(r.get('condition')=='source' for r in effects),tall.get('需逐项核对或建立操作',0)))
    write('source-effects.csv.gz',['身份','配置','生效级','原名','操作','证据','条件','固定选择组','消耗','动作','操作及限制'],rows)
    write('source-effects-audit.csv.gz',['身份','来源','原始级','映射级','特性','核对状态','操作行数','操作类型','源文件','规则对象指纹'],audit)
    write('source-effects-counts.csv',['身份','来源','出版上限','原文特性','逐项操作','保守源文条件','仍需核对的特性'],totals)
    print('subjects',len(ss),'ledger',len(audit),'effects',len(rows),'states',Counter(x[5] for x in audit))


if __name__=='__main__':
    export()

