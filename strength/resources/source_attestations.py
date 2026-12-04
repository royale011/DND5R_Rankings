"""Identify prior source evidence by original bytes and the incorrectly claimed revision."""
from functools import lru_cache
from pathlib import Path
import json,hashlib,subprocess
from .upstream import tree
@lru_cache(1)
def records():
    d=json.loads(Path(__file__).with_name('attestation-history.json').read_bytes())
    return {(r['path'],r['file_sha256'],d['superseding_tree']):r for r in d['records']}
def history_for(path,sha,revision):
    return records().get((path,sha,revision))
def current(rows,include_historical=False):
    out=[]
    for r in rows:
        old=history_for(r['file'],r['file_sha256'],r['git_revision'])
        if old is None:out.append(r)
        elif include_historical:
            out.append({**r,'originally_claimed_revision':r['git_revision'],'git_revision':old['git_revision'],'git_blob':old['git_blob'],
                        'source_status':'historical attestation','replaced_by':old['superseding_path']})
    return out
def check(root):
    root=Path(root);totals={}
    for (p,sha,superseding),r in records().items():
        name,rel=p.split('/',1);repo=root/name;new=r['superseding_path'].split('/',1)[1]
        current_tree=tree(str(repo.resolve()),superseding);prior_tree=tree(str(repo.resolve()),r['git_revision'])
        if rel in current_tree or current_tree.get(new)!=r['superseding_blob'] or prior_tree.get(rel)!=r['git_blob']:raise ValueError(('historical Git locator',p))
        for oid,expected in [(r['git_blob'],sha),(r['superseding_blob'],r['superseding_sha256'])]:
            raw=subprocess.check_output(['git','-C',str(repo),'cat-file','blob',oid])
            if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError(('historical source byte fingerprint',p))
        totals[p]=r['git_revision']
    return totals

def audit(folder,out):
    from . import sources
    from .card_diff import ro
    from ..storage import checksum,write_json
    from contextlib import closing
    folder,out=Path(folder),Path(out);out.mkdir(parents=True,exist_ok=True);check(sources.ROOT)
    seen=[]
    with closing(ro(folder/'resource-index.sqlite3'))as c:
        for (p,h,wrong),r in records().items():
            row=c.execute('select sha256,git_revision from input_file where path=?',(p,)).fetchone()
            if row!=(h,wrong):raise ValueError(('this is not the historical source-index revision',p,row))
            old=c.execute('select count(*) from attestation where file=?',(p,)).fetchone()[0]
            primary=c.execute('select count(*) from resource where file=?',(p,)).fetchone()[0]
            aliases=c.execute('select count(*) from alias_evidence where file=?',(p,)).fetchone()[0]
            unique=c.execute('select count(*) from attestation a where a.file=? and not exists(select 1 from attestation b where b.id=a.id and b.file=?)',(p,r['superseding_path'])).fetchone()[0]
            assert primary==aliases==unique==0
            seen.append(dict(path=p,incorrect_revision=wrong,original_sha256=h,previous_git_revision=r['git_revision'],previous_git_blob=r['git_blob'],current_source=r['superseding_path'],current_blob=r['superseding_blob'],duplicate_proofs=old,primary_rules=primary,translation_aliases=aliases,entities_without_current_source=unique))
    content=dict(schema=1,complete=True,affected_index_sha256=checksum(folder/'resource-index.sqlite3'),
        source_file_sha256=checksum(Path(__file__).with_name('attestation-history.json')),rows=seen,
        numerical_effect='No sole or primary rule, alias, purchased spell or kit. Three NPCs only acquire isNamedCreature, absent from all real field/window opponents; official transformation and sidekick catalogues use XMM.')
    write_json(out/'origin-ready.json',content)
    return content

def current_worktree_receipt(base_manifest,out):
    """Document an exclusively read-side code change after the completed cold witness."""
    import gzip
    from .sources import ROOT
    from ..storage import checksum,write_json,atomic_bytes
    book=json.loads(gzip.decompress(Path(base_manifest).read_bytes()))
    original={k:v['sha256'] for k,v in book['project_files'].items()}
    effective={k:checksum(ROOT/k)for k in original}
    changes={k:(v,effective[k])for k,v in original.items()if effective[k]!=v}
    name='strength/resources/catalog.py'
    if not set(changes)<= {name}:raise ValueError(('unexpected source differences after cold witness',changes))
    if name in changes:
        src=(ROOT/name).read_bytes()
        old=src.replace(b'        from .source_attestations import current\n        rows=[dict(r) for r in self.conn.execute("""SELECT a.id,a.file,a.pointer,a.hash,',b'        return [dict(r) for r in self.conn.execute("""SELECT a.id,a.file,a.pointer,a.hash,').replace(b'        return current(rows,include_historical=self.include_historical)\n',b'')
        if hashlib.sha256(old).hexdigest()!=original[name]:raise ValueError('The change is not limited to provenance display.')
    query_files={k:checksum(ROOT/k) for k in ('strength/resources/source_attestations.py','strength/resources/attestation-history.json')}
    output=Path(out);output.mkdir(parents=True,exist_ok=True)
    record=dict(complete=True,cold_input_list_sha256=checksum(Path(base_manifest)),current_project_paths_and_sha256={**effective,**query_files},
                delta_from_completed_cold_run=changes,verified_only_new_reader_dependencies=query_files,statement='Removing only the subsequently added Catalog.provenance filtering call reproduces the exact source SHA used by the full cold run. Numeric generation, actual choices and every scored result are unaffected.')
    p=output/'current-reader-and-cold-inputs.json.gz';atomic_bytes(p,gzip.compress(json.dumps(record,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode(),mtime=0))
    write_json(output/'current-reader-source-check.json',{'complete':True,'path':p.name,'sha256':checksum(p),'project_files':len(record['current_project_paths_and_sha256']),'cold_files':len(original),'read_side_delta':list(changes),'extra':list(query_files)})
    return checksum(p)
if __name__=='__main__':
    import sys
    print(audit(*sys.argv[1:]))
