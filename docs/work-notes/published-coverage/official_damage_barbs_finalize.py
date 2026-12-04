"""Resume the final official/expanded publications once their signed inputs are complete."""
import argparse
import hashlib
import json
import os
import sys
import time

from official_damage_barbs_inputs import HERE,OUT,SCRATCH


def try_official():
    from official_damage_barbs_progress import snapshot
    from official_damage_barbs_publish import full
    from official_damage_barbs_compatible import emit
    from official_damage_barbs_outputs import nova,raw_screens,comparison
    from official_damage_barbs_handoff import handoff,export_source
    from official_damage_barbs_full import revision
    from official_dpr_party_policies import complete as policies,final_rules,publish_evidence
    final=OUT/'dpr-run.json'
    if final.exists():
        prior=json.loads(final.read_text('utf8'))
        if prior.get('complete') and prior['rules']==final_rules(revision()) and prior.get('publication_source_sha256')==export_source():return True
    _,_,personal,all_views=snapshot()
    if personal!=18360 or all_views!=18360:return False
    if not policies('official'):return False
    full(complete=True)
    emit(complete=True)
    nova();comparison();raw_screens()
    publish_evidence('official',OUT/'official-barbs-dpr-party-policy.csv.gz')
    handoff(complete=True)
    return True


def try_extended():
    from extension_damage import WORK,code_stamp
    from official_damage_barbs_extension import revision
    from official_damage_barbs_extension_final import finalize
    from official_apothecary_dpr import edition,file_for
    from official_dpr_party_policies import complete as policies,policy
    from extension_damage_sources import subjects
    final=HERE/'extension-damage-run.json';overlay=revision()
    if final.exists():
        prior=json.loads(final.read_text('utf8'))
        if prior.get('complete') and prior.get('base_and_scc_rules')==overlay and prior.get('optional_formula_rules')==edition() and prior.get('party_policy_rules')==policy():return True
    status=WORK/'signed-progress.json'
    if not status.exists():return False
    reached=json.loads(status.read_text('utf8'))
    if reached['rules']!=code_stamp() or reached['counts']['reached']!=14640:return False
    if sum(1 for _ in (SCRATCH/('extension-full-'+overlay[:16])).glob('*.json.gz'))!=2080:return False
    if any(not file_for(k,lv,mode).is_file() for k,s in subjects().items() if s.cls=='Apothecary'
           for lv in (19,20) for mode in ('baseline','scc','scc-shared')):return False
    if not all(policies(k) for k in ('expanded','formula-scc','formula-scc-shared')):return False
    finalize()
    return True


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--watch',action='store_true');args=parser.parse_args()
    sources=('official_damage_barbs_handoff.py','official_damage_barbs_publish.py','official_damage_barbs_outputs.py',
             'official_damage_barbs_compatible.py','official_damage_barbs_extension_final.py','official_damage_barbs_extension_publish.py',
             'extension_damage_publish.py','official_apothecary_dpr.py','extension_damage_checks_formula_budget.py','official_damage_barbs_finalize.py')
    def version():return hashlib.sha256(b'\0'.join((HERE/n).read_bytes() for n in sources)).digest()
    initial=version()
    signed=set();jobs={'official':try_official,'expanded':try_extended}
    while len(signed)<len(jobs):
        if args.watch and version()!=initial:
            os.execv(sys.executable,[sys.executable,*sys.orig_argv[1:]])
        for name,task in jobs.items():
            if name not in signed and task():
                signed.add(name);print('完整正式数据校验通过',name,flush=True)
        if not args.watch or len(signed)==len(jobs):break
        time.sleep(180)
