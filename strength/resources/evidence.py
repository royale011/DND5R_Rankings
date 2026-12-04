"""Pack a small, release-checked audit of generated choices and the independent selected action budgets."""
from pathlib import Path
import hashlib,json,gzip
from .harvest_trial import verified_release,sha
from ..storage import atomic_bytes,write_json

def record(folder,work,out):
    folder,work,out=map(Path,(folder,work,out));out.mkdir(parents=True,exist_ok=True)
    release=verified_release(folder)
    samples=json.loads((work/'structured-cards-contrast.json').read_bytes())
    real=json.loads((work/'structured-release-only-executed.json').read_bytes())
    physical=json.loads((work/'cold-input-classification.json').read_bytes())
    young=json.loads((work/'structured-cards-young-final.json').read_bytes())
    rights=release['files'];reference={}
    for f in ('resource-index.sqlite3','resource-manifest.json',*(f'resource-profiles-L{l:02}.sqlite3'for l in (1,2,3,9,17))):
        h=sha(folder/f);assert h==rights[f]['sha256'];reference[f]=h
        # These scans used only the named resource shards in the stage, never
        # its obsolete four-part functional summaries.
        stage=Path(__file__).resolve().parents[2]/'tmp/strength-vectors/stage'
        if stage.is_dir() and (stage/f).is_file():assert sha(stage/f)==h
    for r,ph in zip(real,physical,strict=True):
        assert ((r['identity'],r['level'],r['window'],r['stock'])==(ph['identity'],ph['level'],ph['window'],ph['stock']))
        r['dpr_source']=ph['dpr_source']
    assert sum(r['actual_equals_fresh'] for r in real)==12 and len(real)==14 and not young['differences']
    body=json.dumps({'sampled_ages':[3,9,17],'exact_source_cards_per_group':len(samples['checked']),'differences':real,'under_three':{'ages':[1,2],'windows':len(young['checked']),'unexplained':0},'release':release['version'],'release_sha256':sha(folder/'release.json'),'checked_resource_inputs':reference},ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
    file=out/'resource-card-contrast.json.gz'
    atomic_bytes(file,gzip.compress(body,mtime=0))
    print(sha(file),len(real),'differences after independently regenerating paid choice portfolios')
if __name__=='__main__':
    import sys
    record(*sys.argv[1:])
