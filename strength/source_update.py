"""Compare two admitted resource catalogues before replaying the affected rules."""
from __future__ import annotations
from collections import defaultdict,deque
from contextlib import closing
from pathlib import Path
import argparse
import json
import sqlite3

from .changes import Scenario
from .storage import checksum,write_json


def _different_tables(a,b,select):
    with closing(sqlite3.connect(':memory:',uri=True)) as db:
        for label,file in (('old',a),('new',b)):
            db.execute('ATTACH DATABASE ? AS '+label,(file.resolve().as_uri()+'?mode=ro',))
        for left,right in (('old','new'),('new','old')):
            yield from db.execute(select.format(schema=left)+' EXCEPT '+select.format(schema=right))


def _shards(a,b):
    names='resource-manifest.json'
    if not (a/names).is_file() and not (b/names).is_file():return [],{},[]
    if not all((p/names).is_file() for p in (a,b)):raise ValueError('Both catalogues need domain manifests to compare their character menus')
    old=json.loads((a/names).read_bytes())['files'];new=json.loads((b/names).read_bytes())['files']
    affected=defaultdict(set);inputs={};extra=[]
    for name in sorted(set(old)|set(new)):
        if name=='resource-index.sqlite3' or old.get(name)==new.get(name):continue
        if Path(name).name!=name:raise ValueError(('invalid shard location',name))
        if name=='resource-choice-overlay.sqlite3':
            for folder,manifest in ((a,old),(b,new)):
                if name not in manifest:continue
                with closing(sqlite3.connect((folder/name).resolve().as_uri()+'?mode=ro',uri=True)) as db:
                    for k,s,lv in db.execute('SELECT DISTINCT identity,variant,level FROM profile'):affected[k,s].add(lv)
            continue
        if name not in old or name not in new:
            extra.append(name);continue
        if name.startswith('resource-profiles-'):
            query=('SELECT p.identity,p.variant,p.level,p.profile,p.state_hash,i.window,i.stock,i.candidate,i.member,m.literal '
                   'FROM {schema}.profile p JOIN {schema}.incidence i ON i.n=p.n JOIN {schema}.local_mass m ON i.mass=m.n')
            for identity,shelf,lv,*_ in _different_tables(a/name,b/name,query):affected[identity,shelf].add(lv)
        elif name.startswith('resource-rules-'):
            for table,fields in (('coordinate','resource_id,axis,layer,owner,numerator,denominator,unit,pointer,basis'),
                                 ('formula','resource_id,axis,owner,expression,inputs,unit,pointer')):
                for rid,*_ in _different_tables(a/name,b/name,'SELECT '+fields+' FROM {schema}.'+table):
                    inputs.setdefault(rid,set()).add(table)
        elif name=='resource-interventions.sqlite3':
            for rid,*_ in _different_tables(a/name,b/name,'SELECT id,metadata FROM {schema}.option_rule'):
                inputs.setdefault(rid,set()).add('option rule')
            for rid,*_ in _different_tables(a/name,b/name,'SELECT * FROM {schema}.filter_grant'):
                inputs.setdefault(rid,set()).add('granted option filter')
            for table in ('option_pool','role_budget'):
                query='SELECT * FROM {schema}.'+table
                for v in _different_tables(a/name,b/name,query):
                    affected[v[0],'all permitted shelves'].add(v[2] if table=='option_pool' else v[1])
            for tier,*_ in _different_tables(a/name,b/name,'SELECT * FROM {schema}.stock'):
                extra.append(f'magic item availability T{tier}')
        else:extra.append(name)
    return ([{'identity':k,'shelf':s,'levels':sorted(v)} for (k,s),v in sorted(affected.items())],inputs,sorted(set(extra)))


def compare(previous, current):
    previous,current=Path(previous).resolve(),Path(current).resolve()
    def database(folder):return (folder/'resource-index.sqlite3').as_uri()+'?mode=ro'
    result={'previous_catalog':checksum(previous/'resource-index.sqlite3'),'current_catalog':checksum(current/'resource-index.sqlite3'),
            'resources':{},'dependent_resources':[],'career_scope':{},'direct_grants':{},'changed_inputs':[]}
    profiles,operands,other=_shards(previous,current)
    result.update(changed_character_menus=profiles,changed_shared_inputs=other)
    if result['previous_catalog']==result['current_catalog'] and not operands:return result
    with closing(sqlite3.connect(':memory:',uri=True)) as db:
        for label,folder in (('old',previous),('new',current)):db.execute('ATTACH DATABASE ? AS '+label,(database(folder),))
        def delta(table,columns):
            for a,b in (('old','new'),('new','old')):
                sql=f'SELECT {columns} FROM {a}.{table} EXCEPT SELECT {columns} FROM {b}.{table}'
                for row in db.execute(sql):yield a,row
        changes=defaultdict(set,operands);grants=defaultdict(set);scope=defaultdict(set)
        for _,(name,) in delta('input_file','path'):
            result['changed_inputs'].append(name)
        result['changed_inputs']+= [r[0] for r in db.execute('SELECT a.path FROM old.input_file a JOIN new.input_file b ON b.path=a.path WHERE a.sha256<>b.sha256')]
        result['changed_inputs']=sorted(set(result['changed_inputs']))
        for _,r in delta('resource','id,kind,source,hash,layer,owner,activity,flags'):
            changes[r[0]].add('printed object or rule operands')
        for table,columns in (('dependency','source_id,target_id,relation'),('selector','resource_id,kind,policy,gate,expression'),
                              ('budget','resource_id,period,payment,exclusivity,condition'),('spell_owner','id,class_name,source,basis')):
            for _,r in delta(table,columns):changes[r[0]].add(table)
        for _,(who,lv,rid,condition) in delta('feature_gate','identity,level,resource_id,condition'):
            changes[rid].add('feature_gate');grants[who].add(int(lv))
        for _,(who,variant,rid,permission,lv,condition) in delta('career_spell','identity,variant,id,permission,unlock_level,condition'):
            changes[rid].add('career_spell')
            # A published optional grant can lack a fixed unlock level. Recheck the whole career.
            grants[who].add(1 if lv is None else int(lv))
        for side,r in delta('career','identity,base_source,limit_level,object_id,scope_status'):
            scope[r[0]].add(side+' career registration')
        for side,r in delta('shelf','identity,variant,source,permission'):
            scope[r[0]].add(side+' bookshelf '+r[1])
        for rid,reasons in sorted(changes.items()):
            vals=[db.execute(f'SELECT hash FROM {s}.resource WHERE id=?',(rid,)).fetchone() for s in ('old','new')]
            result['resources'][rid]={'op':'add' if not vals[0] else 'ban' if not vals[1] else 'modify',
                                      'before':vals[0][0] if vals[0] else None,'after':vals[1][0] if vals[1] else None,
                                      'reasons':sorted(reasons)}
        affected=set(changes);todo=deque(sorted(changes))
        while todo:
            rid=todo.popleft()
            users=db.execute('SELECT source_id FROM old.dependency WHERE target_id=? UNION SELECT source_id FROM new.dependency WHERE target_id=?',(rid,rid))
            for (user,) in users:
                if user not in affected:affected.add(user);todo.append(user)
        result['dependent_resources']=sorted(affected-changes.keys())
        result['direct_grants']={k:sorted(v) for k,v in sorted(grants.items())}
        result['career_scope']={k:sorted(v) for k,v in sorted(scope.items())}
    return result


def bind(diff,decisions=None):
    """A source fingerprint alone cannot tell which actions a newly printed rule permits."""
    decisions=decisions or {};rules=[];unresolved=[];same=[]
    if unknown:=decisions.keys()-diff['resources'].keys():
        raise ValueError(('interpretations for different resource versions',sorted(unknown)))
    for rid,rec in diff['resources'].items():
        decision=decisions.get(rid)
        if decision is None:
            if rec['op']=='ban':rules.append({'op':'ban','id':rid})
            else:unresolved.append(rid)
            continue
        if (decision.get('before'),decision.get('after'))!=(rec['before'],rec['after']):
            raise ValueError(('obsolete semantic decision',rid))
        if decision.get('equivalent'):
            if rec['op']!='modify' or not isinstance(decision['equivalent'],str):raise ValueError(('invalid equivalent rule',rid))
            same.append(rid);continue
        action=decision.get('change',{})
        if (action.get('id'),action.get('op'))!=(rid,rec['op']):raise ValueError(('incorrect intervention binding',rid))
        rules.append(action)
    scenario={'resources':rules}
    Scenario.from_dict(scenario)
    return {'ready':not (unresolved or diff['career_scope'] or diff['changed_character_menus'] or diff['changed_shared_inputs']),
            'scenario':scenario,'equivalent':same,'needs_rule_interpretation':unresolved,
            'roster_or_book_rebuild':list(diff['career_scope']),'menu_rebuild':diff['changed_character_menus'],
            'shared_input_rebuild':diff['changed_shared_inputs']}


def affected_access(previous,current,diff):
    from .resources import Catalog
    from .resources.interventions import holders
    findings={}
    ids=sorted(set(diff['resources'])|set(diff['dependent_resources']))
    for label,directory in (('before',previous),('after',current)):
        with Catalog(directory) as c:
            live=[k for k in ids if c.get(k) is not None]
            selected=holders(c,live) if live else []
            eligible=c.eligible_competitors(live) if live else []
            def contexts(rows):
                found=defaultdict(set)
                for r in rows:
                    if not c.admitted_identity(r['identity']):continue
                    found[r['identity'],r.get('shelf') or r.get('variant') or 'same'].add(r['level'])
                return [{'identity':k,'shelf':s,'levels':sorted(v)} for (k,s),v in sorted(found.items())]
            findings[label]={'selected_or_granted':contexts(selected),'eligible_replacements':contexts(eligible)}
    return findings


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('previous',type=Path);parser.add_argument('current',type=Path)
    parser.add_argument('--decisions',type=Path);parser.add_argument('--access',action='store_true')
    parser.add_argument('--out',type=Path,required=True);parser.add_argument('--scenario-out',type=Path)
    args=parser.parse_args();result=compare(args.previous,args.current)
    result['bindings']=bind(result,json.loads(args.decisions.read_bytes()) if args.decisions else None)
    if args.access:result['access']=affected_access(args.previous,args.current,result)
    write_json(args.out,result)
    if args.scenario_out:
        if not result['bindings']['ready']:raise SystemExit('See unresolved rules or new career sheets in '+str(args.out))
        write_json(args.scenario_out,result['bindings']['scenario'])
    print(json.dumps({'changed_inputs':len(result['changed_inputs']),'changed_rules':len(result['resources']),
                      'dependent_rules':len(result['dependent_resources']),'ready':result['bindings']['ready']},ensure_ascii=False))


if __name__=='__main__':main()
