"""Test edition growth, a replaced publication, a missing permission and a mismatched grant."""
from copy import deepcopy
import hashlib,tempfile
from pathlib import Path
from . import public_scope as ps
from .scope_inputs import read,verified_decisions,HISTORICAL_IDENTITIES_SHA
def check(source_rows,approved):
    counts,_=verified_decisions(source_rows,approved,approved)
    # Unit fixture only. This deliberately synthetic name never enters any file
    # consumed by a release; it models a new source which has been reviewed.
    one=deepcopy(source_rows[0]);one.update(身份='Unit test / independent new licensed edition',来源='@test-release',许可册='@test-release')
    decision={'identity':one['身份'],'status':'included','authority':'partnered_publication','evidence':'test-only publisher permission / edition and book','reason':'Only this publication and its named resources are within scope.','source':one['来源'],'licensed_book':one['许可册']}
    bigger,_=verified_decisions([*source_rows,one],[*approved,decision],[*approved,decision]);assert bigger['included']==counts['included']+1
    previous=next(r for r in approved if r['status']=='included');remaining=[r for r in source_rows if r['身份']!=previous['identity']]
    newer=[r for r in approved if r['identity']!=previous['identity']]
    replacement,r=verified_decisions([*remaining,one],[*newer,decision],[*newer,decision]);assert replacement==counts and previous['identity'] not in r
    for bad in (approved,[*approved,{**decision,'licensed_book':'different source'}],[*approved,{**decision,'authority':'community submission'}],[*approved,{**decision,'evidence':''}]):
        try:verified_decisions([*source_rows,one],approved,bad)
        except ValueError:continue
        raise ValueError('An unverified source gained access in the scope control.')
    # Exercise the real public CLI's output as well. The hypothetical new
    # edition is deliberately untrusted without the companion permission.
    from tempfile import TemporaryDirectory
    import csv
    raw2={**one,'源文':'rules-test/unpublished.json','范围':'合作方／出版第三方'}
    with TemporaryDirectory(prefix='dnd-edition-scope-') as t:
        root=Path(t);rawfile=root/'actual.csv';permit=root/'reviewed.csv'
        def write(file,rs):
            with file.open('w',encoding='utf-8-sig',newline='') as fp:
                w=csv.DictWriter(fp,fieldnames=list(rs[0]),extrasaction='ignore',lineterminator='\n');w.writeheader();w.writerows(rs)
        decision={**approved[0],**decision}
        write(rawfile,[*source_rows,raw2]);write(permit,[*approved,decision])
        values=ps.main(root/'with-permission',identity_file=rawfile,approved_file=permit)
        assert sum(r['status']=='included' for r in values)==counts['included']+1
        values=ps.main(root/'awaiting-proof',identity_file=rawfile)
        assert {r['identity'] for r in values if r['status']=='included'}=={r['identity'] for r in approved if r['status']=='included'}
        assert next(r for r in values if r['identity']==one['身份'])['status']=='unverified'
        write(rawfile,[*remaining,raw2]);write(permit,[*newer,decision])
        values=ps.main(root/'replacement',identity_file=rawfile,approved_file=permit)
        assert sum(r['status']=='included' for r in values)==counts['included']
    return dict(original=dict(counts),next_edition=dict(bigger),replacement=dict(replacement),invalid_decisions_rejected=4,real_public_scope_cases=3)
if __name__=='__main__':
    import sys
    out=Path(sys.argv[1]);print(check(read(ps.NOTES/'identities.csv'),read(out/'public-scope.csv')))
