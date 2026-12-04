"""Backfill old SCC opportunity receipts through the same bounded sampler as ongoing batches."""
from concurrent.futures import ProcessPoolExecutor,as_completed
import argparse
import json
import time
from official_damage_barbs_inputs import SCRATCH,OUT,key_digest,original
from official_damage_barbs_full import revision
from official_damage_barbs_extension import revision as extension_revision
from official_dpr_party_policies import marker_dir,complete
from official_apothecary_dpr import directory as formula_directory
from extension_damage_sources import subjects
from extension_damage_audit_queue import launch,physical_free


def tasks():
    ss=subjects();result=[];o=original()
    for kind in ('formula-scc','formula-scc-shared','official','expanded'):
        markers={p.name for p in marker_dir(kind).glob('*.json.gz')}
        if kind=='official':
            cases={(k.split('/')[0],lv,k) for k,lv,_ in o if not k.startswith('Fighter/Eldritch Knight/')}
            folder=SCRATCH/('full-'+revision()[:16])
        elif kind=='expanded':
            cases={(s.cls,lv,k) for k,s in ss.items() for lv in range(1,s.limit+1)}
            folder=SCRATCH/('extension-full-'+extension_revision()[:16])
        else:
            cases={(s.cls,lv,k) for k,s in ss.items() if s.cls=='Apothecary' for lv in (19,20)}
            folder=formula_directory(kind.removeprefix('formula-'))
        present={p.name for p in folder.glob('*.json.gz')};by={}
        for cls,lv,who in sorted(cases,key=lambda r:(r[1],r[0],r[2])):
            key=key_digest(who)[:18]+f'-{lv}.json.gz'
            if key in present and key not in markers:by.setdefault((cls,lv),[]).append(who)
        for (cls,lv),people in by.items():result.append(('SCC party policy|'+kind+'|'+cls,lv,people,''))
    return result


def individual_complete():
    for n in ('official-damage-personal-run.json','extension-damage-personal-run.json'):
        f=OUT/n
        if not f.is_file() or not json.loads(f.read_text('utf8')).get('complete'):return False
    return True


def all_physical_cards_written():
    unduplicated={'EldritchKnight' if k.startswith('Fighter/Eldritch Knight/') else k for k,_,_ in original()}
    official={p.name for p in (SCRATCH/('full-'+revision()[:16])).glob('*.json.gz')}
    other={p.name for p in (SCRATCH/('extension-full-'+extension_revision()[:16])).glob('*.json.gz')}
    return (all(key_digest(k)[:18]+f'-{lv}.json.gz' in official for k in unduplicated for lv in range(1,21)) and
            all(key_digest(k)[:18]+f'-{lv}.json.gz' in other for k,s in subjects().items() for lv in range(1,s.limit+1)))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--after-personal',action='store_true');p.add_argument('--watch',action='store_true');a=p.parse_args()
    while a.after_personal and not individual_complete():time.sleep(60)
    while True:
        work=tasks()
        print('待补队伍选择凭证的已完成职业等级',len(work),flush=True)
        if work:
            workers=3 if all_physical_cards_written() else 1
            batch=work[:16] if a.watch else work
            with ProcessPoolExecutor(workers,max_tasks_per_child=1) as pool:
                for i in range(0,len(batch),workers):
                    while physical_free()<20:time.sleep(20)
                    for future in as_completed([pool.submit(launch,task) for task in batch[i:i+workers]]):
                        print('原队伍增益选择签出',future.result(),flush=True)
        if not a.watch or all(complete(k) for k in ('official','expanded','formula-scc','formula-scc-shared')):break
        if not work:time.sleep(90)
