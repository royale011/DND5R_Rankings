"""Seal the jointly paid harvested-domain/SCC-off independent probes, separate from default results."""
from pathlib import Path
import json,gzip
from ..function.store import FunctionStore
from ..storage import atomic_bytes,write_json
from .harvest_trial import KEY,sha,verified_release
from .harvest_receipt import flattened,close

def package(folder,inputs,out):
    p,i,root=map(Path,(folder,inputs,out));root.mkdir(parents=True,exist_ok=True);release=verified_release(p)
    names={};n=0;cases=0
    with FunctionStore(p) as f:
        for l in range(5,21):
            src=i/'scc-off/named/legacy'/f'level-{l}.json.gz';body=src.read_bytes();doc=json.loads(gzip.decompress(body))
            if set(doc)!={KEY,'Bard','Ref'}:raise ValueError(('unexpected seats',l,doc.keys()))
            sealed=f._data(1,KEY,l,'standard',1)[2]
            for k,panel in [(KEY,'panel'),('Bard','panel_bard'),('Ref','panel_ref')]:
                x=doc[k];assert len(x['panel'])==11 and all(len(q)==4 for q in x['panel'])
                if any(not close(a,b) for a,b in zip(flattened(x['panel']),flattened(sealed[panel]),strict=True)):raise ValueError(('SCC-off control differs',k,l))
                for g,expected in {'panel':44,'ward':32,'alarm':24,'civil':6,'joint':36}.items():
                    v=list(flattened(x[g]));assert len(v)==expected and all(-1e-10<=a<=1+1e-10 for a in v)
                    cases+=len(v)
                n+=44
            dest=root/src.name;atomic_bytes(dest,body);names[dest.name]=sha(dest)
    record=dict(complete=True,identity=KEY,edition=release['version'],levels=list(range(5,21)),world='Summer Winds bought only by the printed eligible Growing branch and the appropriate paid subset, with Silvery Barbs disabled for every seat. No cross-book Wish copy.',
                files=names,source=sha(Path(__file__).with_name('harvest_controls.py')),seats=[KEY,'Ref','Bard'],
                confirmed_release_panel_cells=n,all_generated_cells=cases,unchanged_central_on=True,scope='Independent tests only; day/field with this SCC setting requires the paired encounter replay.')
    write_json(root/'off-ready.json',record);return record
if __name__=='__main__':
    import sys
    r=package(*sys.argv[1:]);print(r['confirmed_release_panel_cells'],r['all_generated_cells'])
