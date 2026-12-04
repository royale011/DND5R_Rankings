"""Count complete source receipts without rerolling or rewriting evaluated data."""
from collections import Counter
from datetime import datetime,timezone
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from official_damage_atomic import replace
from official_damage_barbs_inputs import SCRATCH,OUT,original,entry,key_digest
from official_damage_barbs_publish import load
from official_damage_barbs_full import revision
from official_damage_barbs_run import stamp
from official_damage_barbs_kernel import program
from official_damage_barbs_reserved import applicable,receipt
from extension_damage import code_stamp, ident, revision as ext_folder
from extension_damage_publish import accepted_folders
from extension_damage_sources import subjects,book_cases
from official_damage_barbs_extension import revision as combined_rules,combined
from official_dpr_party_policies import marker_dir,policy
from official_apothecary_dpr import relevant as formula_applies,file_for as formula_file,edition as formula_rules
from official_extension_personal import approved as projected_approved,directory as projected_directory


def summary():
    paid=stamp();full=revision();ext=combined_rules()
    p_dir=SCRATCH/('personal-'+paid[:16]);pfiles={p.name:p for p in p_dir.glob('*.json.gz')}
    ffiles={p.name for p in (SCRATCH/('full-'+full[:16])).glob('*.json.gz')}
    efiles={p.name for p in (SCRATCH/('extension-full-'+ext[:16])).glob('*.json.gz')}
    signed=[(p.name,{f.name for f in p.glob('*-subject.json.gz')},rule) for p,rule,_ in accepted_folders(ext_folder())]
    labels=('officialPersonal','officialAllResources','extensionBaseline','extensionSCC','extensionJoint','extensionPersonal')
    individual={p.name for p in projected_directory().glob('*.json.gz')} if projected_approved() else set()
    totals={k:Counter() for k in labels};pending={k:Counter() for k in labels}
    groups={k:{} for k in labels}
    def add(column,cls,lv,n,ok):
        totals[column]['expected']+=n
        group=groups[column].setdefault((cls,lv),[0,0]);group[0]+=n;group[1]+=n if ok else 0
        if ok:totals[column]['signed']+=n
        else:pending[column][cls]+=n
    for key,lv in sorted({(k,v) for k,v,_ in original()}):
        alias='EldritchKnight' if key.startswith('Fighter/Eldritch Knight/') else key
        f=key_digest(alias)[:18]+f'-{lv}.json.gz';owner=entry(key,lv)[0]==0 or f in pfiles
        if owner and f in pfiles and applicable(key,lv):owner=load(pfiles[f]).get('sourceReaction')==receipt()
        cls=alias.split('/')[0]
        add(labels[0],cls,lv,6,owner);add(labels[1],cls,lv,6,owner and f in ffiles)
    for key,s in subjects().items():
        for lv in range(1,s.limit+1):
            f=ident(key)[:16]+f'-{lv}-subject.json.gz';n=6*len(book_cases(s))
            base=any(f in files and (rule is None or rule(s.cls,key,lv)) for _,files,rule in signed)
            party=key_digest(key)[:18]+f'-{lv}.json.gz' in efiles
            if formula_applies(s.cls,lv):
                base=base and formula_file(key,lv,'baseline').is_file()
                party=party and formula_file(key,lv,'scc').is_file()
            add(labels[2],s.cls,lv,n,base);add(labels[3],s.cls,lv,n,party);add(labels[4],s.cls,lv,n,base and party)
            add(labels[5],s.cls,lv,n,base or key_digest(key)[:18]+f'-{lv}.json.gz' in individual)
    batches={}
    for column,values in groups.items():
        complete=sum(n==signed for n,signed in values.values());partial=sum(0<signed<n for n,signed in values.values())
        if sum(signed for _,signed in values.values())!=totals[column]['signed']:raise ValueError(('batch detail does not sum to lanes',column))
        batches[column]={'expected':len(values),'complete':complete,'partial':partial,'no_complete_identity':len(values)-complete-partial}
    return {'UTC':datetime.now(timezone.utc).isoformat(),'officialPersonalRules':paid,'officialAllRules':full,'officialDice':program()[1],
            'extensionRules':code_stamp(),'extensionCombinedRules':ext,'extensionCombinedDice':combined()[1],'optionalFormulaRules':formula_rules(),
            'totals':{k:dict(v) for k,v in totals.items()},'class_level_batches':batches,'remainingByClass':{k:dict(v.most_common()) for k,v in pending.items()},
            'party_policy_rules':policy(),'party_policy_complete_identity_levels':{k:sum(1 for _ in marker_dir(k).glob('*.json.gz')) for k in ('official','expanded','formula-scc','formula-scc-shared')},
            'checkedPublishedRelease':(OUT/'dpr-run.json').is_file()}


if __name__=='__main__':
    x=summary();dest=SCRATCH/'current-checkpoint.json'
    with NamedTemporaryFile(dir=dest.parent,delete=False,mode='w',encoding='utf8') as f:
        tmp=Path(f.name);f.write(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
    replace(tmp,dest);print(x['UTC'],x['totals'],flush=True)
