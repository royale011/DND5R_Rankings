"""Short distributable input inventory derived from a genuinely bare source run."""
from pathlib import Path
from collections import Counter
import gzip,hashlib,json,subprocess
from . import sources
from .upstream import VENDORS
from ..storage import atomic_bytes,write_json,checksum
def status(root,files):
    raw=subprocess.check_output(['git','-C',str(root),'ls-files','-z'])
    tracked={v.decode('utf8') for v in raw.split(b'\0') if v}
    test=subprocess.run(['git','-C',str(root),'check-ignore','--no-index','-z','--stdin'],input=b'\0'.join(v.encode() for v in files)+b'\0',capture_output=True)
    if test.returncode not in (0,1):raise ValueError(test.stderr)
    ignored={v.decode('utf8')for v in test.stdout.split(b'\0') if v}
    return tracked,ignored
def publish(fresh,out):
    fresh,out=Path(fresh),Path(out);book=json.loads((fresh/'cold-input-receipt.json').read_bytes())
    if not book['complete'] or book.get('read_editorial_checklist') is not False or book.get('read_archived_identity_or_pair_csv') is not False or not book.get('upstream'):
        raise ValueError('This is not an audited source-only run from the actual Git trees.')
    raw=book['input_sha256s'];project={k:h for k,h in raw.items() if k.split('/')[0] not in VENDORS};root=sources.ROOT
    if any(Path(k).name in ('official-review-checklist.md','identities.csv','book-pairs.csv') for k in project):raise ValueError('An optional previous export became a required input.')
    tracked,ignored=status(root,project);info={}
    receipts=set(book['empirical_metadata'])
    for k,h in project.items():
        kind='source' if k.endswith('.py') else 'previous verified event evidence' if Path(k).name in receipts else 'authored choice or source qualification'
        info[k]=dict(sha256=h,bytes=(root/k).stat().st_size,purpose=kind,tracked_before_commit=k in tracked,ignored_by_existing_rule=k in ignored)
    out.mkdir(parents=True,exist_ok=True)
    arc=out/'resource-bare-source-trace.json.gz';atomic_bytes(arc,gzip.compress((fresh/'cold-input-receipt.json').read_bytes(),mtime=0))
    body=dict(complete=True,source='No editorial checklist or previously computed character/score shards were read. Each consumed upstream file matched the Git blob in its pinned revision (tracking and content tested).',
              submodule_commits=book['source_revisions'],upstream_file_count=len(book['upstream']['blobs']),project_files=info,
              future_recalculation='Keep the source/qualification files and pinned submodules for generation. The three named empirical records only populate previously observed-use evidence; they do not decide new choices or scores.',
              output_shards=book['output_files'],eligible_scope=checksum(fresh/'public-scope.csv'),validation_trace=checksum(arc))
    path=out/'resource-required-git-files.json.gz';atomic_bytes(path,gzip.compress(json.dumps(body,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode(),mtime=0));summary=dict(complete=True,project_files=len(project),by_purpose=dict(Counter(k['purpose'] for k in info.values())),upstream_files=body['upstream_file_count'],shards=len(book['output_files']),files={v.name:checksum(v) for v in (arc,path)},seconds=book['seconds'],scope_counts=json.loads((fresh/'public-scope-ready.json').read_bytes())['counts'])
    write_json(out/'resource-bare-ready.json',summary);return summary
if __name__=='__main__':
    import sys
    print(publish(*sys.argv[1:]))
