"""Independently sign the paid Bard-on side under the owner's unmodified official entry and isolated caches."""
import argparse,hashlib,json,os,sqlite3,sys,time,subprocess
from pathlib import Path
from barbs_nova_personal import DEST,physical,program,key_digest
from barbs_inputs import packed
from barbs_named_engine import sha
from barbs_named_jobs import jdump

def run(lv,rules,dice):
    if physical.stamp()!=rules or program()[1]!=dice:raise ValueError('个人正式SCC来源已变更')
    original=physical.SCRATCH;canonical=original/('personal-'+rules[:16])/(key_digest('Bard')[:18]+f'-{lv}.json.gz')
    private=DEST/(rules[:16]+'-'+dice[:16])/'private-on';prior_store=physical.Store
    class ReadCurrent(prior_store):
        def __init__(self,cls,level,stream,sha_):
            super().__init__(cls,level,stream,sha_)
            candidate=original/('dice-'+sha_[:16])/f'{cls}-{level}.sqlite3'
            if candidate.is_file():self.priors.append(sqlite3.connect(candidate.as_uri()+'?mode=ro',uri=True,timeout=90))
    try:
        # No rule, candidate, roll count or scoring routine changes.
        physical.SCRATCH=private;physical.Store=ReadCurrent
        physical.personal_sample('Bard',lv,('Bard',))
    finally:
        physical.SCRATCH=original;physical.Store=prior_store
    file=private/('personal-'+rules[:16])/canonical.name;data=packed(file)
    if (data['who'],data['payer'],data['rules'],data['dice'])!=('Bard','Dissonant Whispers',rules,dice):raise ValueError(file)
    comparisons=0
    if canonical.is_file():
        finished=packed(canonical);assert data['levels']==finished['levels']
        p={(o,l):(w,old,new,sign) for o,w,l,old,new,tag,sign in data['parts']}
        q={(o,l):(w,old,new,sign) for o,w,l,old,new,tag,sign in finished['parts']}
        if p!=q:raise ValueError(('对应的逐卡签名或未舍入四列不同',lv))
        comparisons=4*len(p)
    jdump(private/f'level-{lv}.receipt.json',{'who':'Bard','level':lv,'rules':rules,'dice':dice,'output':sha(file),'canonicalValuesChecked':comparisons,'file':str(file)})
    print(lv,len(data['parts']),comparisons,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--level',required=True,type=int);p.add_argument('--rules',required=True);p.add_argument('--dice',required=True)
    a=p.parse_args();run(a.level,a.rules,a.dice)
