"""Accept a reconstructed source graph only when the original paid profile and every existing result match."""
from __future__ import annotations
from contextlib import closing
from pathlib import Path
import json,os,shutil
from .assignment import policy
from .graph import fixed_evidence,locate
from .handoff import atomic
from .store import connection,digest,file_sha,unpack

NOTE='damage-reconstructed-current-menus.json'

def install(stage,incoming):
    from .artifacts import publish_combined
    stage,incoming=map(Path,(stage,incoming));proof=json.loads((incoming/'proof.json').read_bytes())
    ed=policy()['edition'];complete=[];files=[]
    with closing(connection(stage/'damage.sqlite3')) as paid:
        for i,p in enumerate(proof):
            who,sh,lv,lane,profile=(p[k] for k in ('identity','shelf','level','lane','profile'));menu=p['menu']
            q=paid.execute('''SELECT f.provenance,f.measurement,f.weight,f.receipt,v.body FROM current_fixed f
                     JOIN identity i ON i.id=f.who JOIN current_value v ON f.measurement=v.measurement
                     WHERE i.identity=? AND i.shelf=? AND f.level=? AND f.lane=? AND f.profile=? AND f.edition=?''',
                     (who,sh,lv,lane,profile,ed)).fetchone()
            if not q:raise ValueError(('no signed source payment',who,sh,lv,lane,profile))
            old=unpack(q['provenance']);actual=unpack(q['body'])
            if (q['receipt']!=digest(old) or (old['menu'],old['result'],old['physics'])!=(menu,p['result'],p['physics'])
                    or str(p['weight'])!=q['weight'] or digest(actual)!=p['full_value_sha256']):
                raise ValueError(('replayed case differs from the original physics or payment',who,p['result']))
            path=incoming/(str(i)+'.sqlite3');h=file_sha(path)
            if h!=p['graph_sha256']:raise ValueError(('received graph checksum',who))
            with closing(connection(path)) as graph:
                if graph.execute('PRAGMA quick_check').fetchone()[0]!='ok' or list(graph.execute('PRAGMA foreign_key_check')):raise ValueError(('incomplete graph',who))
                row=graph.execute('SELECT rules,physics,body FROM evaluation WHERE menu=? AND measurement_key=?',(menu,old['result'])).fetchone()
                held=graph.execute('''SELECT a.key,u.weight FROM actor_card a JOIN menu_use u ON a.key=u.card WHERE a.identity=? AND a.shelf=?
                     AND a.level=? AND a.profile=? AND u.lane=? AND u.menu=?''',(who,sh,lv,profile,lane,menu)).fetchone()
                if (not row or not held or held['weight']!=q['weight'] or row['physics']!=old['physics']
                        or digest(unpack(row['body']))!=digest(actual) or digest((menu,row['rules'],row['physics'],actual))!=old['result']):
                    raise ValueError(('independent FLOW reconstruction of the entire graph failed',who))
                tags={r[0] for r in graph.execute('SELECT kind FROM conditional_receipt WHERE menu=?',(menu,))}
                if not {'confirmed joint offers','actual scope tags','actual scope weights','post-pricing state selections'}<=tags:
                    raise ValueError(('missing observed alternatives',who))
            name='damage-actions-reconstructed-'+digest((who,sh,lv,lane,profile))[:16]+'.sqlite3';dest=stage/name
            if dest.exists():
                if file_sha(dest)!=h:raise ValueError(('a different reconstructed graph is already present',name))
            else:
                temp=dest.with_suffix('.validated');shutil.copyfile(path,temp)
                if file_sha(temp)!=h:raise ValueError(('changed during source installation',name))
                os.replace(temp,dest)
            files.append({'file':name,'origin':'reconstructed original payment','size':dest.stat().st_size,'sha256':h})
            complete.append({'identity':who,'shelf':sh,'level':lv,'lane':lane,'profile':profile,'weight':q['weight'],
                             'menu':menu,'measurement':p['result'],'complete_physical_sha256':digest(actual),'unchanged_fixed_receipt':q['receipt'],
                             'native_calculation':{'N':p['N'],'own':p['own'],'central':p['central'],'unit':p['unit']},'graph':name})
    for c in complete:
        evidence=fixed_evidence(stage,c['identity'],c['level'],c['lane'],c['profile'],shelf=c['shelf'],edition=ed,
                                include_sequences=False,include_resources=False)
        if evidence['input']['shard']!=c['graph'] or digest(evidence['outcome'])!=c['complete_physical_sha256']:
            raise ValueError(('the public evidence reader selected a different funding realization',c['identity']))
    out={'edition':ed,'complete':True,'cases':complete,'files':files,'common_numbers_changed':0}
    atomic(stage/NOTE,json.dumps(out,ensure_ascii=False,indent=2).encode())
    combined=stage/'damage-extra-sources.json'
    if combined.is_file():publish_combined(stage,json.loads(combined.read_bytes()))
    return out
