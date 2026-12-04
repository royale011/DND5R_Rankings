"""Publish complete expansion intersections as the cold source and funded opportunities arrive."""
import argparse
import os
import sys
import time
import hashlib
from official_damage_barbs_inputs import HERE,OUT,SCRATCH,rows,key_digest
from official_damage_barbs_extension import revision
from official_damage_barbs_extension_publish import emit
from official_dpr_party_policies import marker_dir,complete
from official_damage_personal_release import manifest,sha


def publish():
    n,t=emit();p=OUT/'extension-barbs-dpr-ready-levels.csv.gz';stage=OUT/'extension-barbs-dpr-ready-tiers.csv.gz'
    verified=sum(int(r['具名队伍增益候选已核']) for r in rows(p))
    manifest(OUT/'extension-barbs-dpr-ready-run.json',dict(complete=False,rows=n,tiers=t,file=p.name,sha256=sha(p),tier_file=stage.name,
             tier_sha256=sha(stage),rules=revision(),party_policy_confirmed_cells=verified))
    return n,t,verified


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--watch',action='store_true');a=p.parse_args();last=None
    names=('official_damage_barbs_extension_publish.py','official_damage_barbs_extension_status.py','official_dpr_party_policies.py','extension_damage_publish.py','official_apothecary_dpr.py')
    version=lambda:hashlib.sha256(b'\0'.join((HERE/n).read_bytes() for n in names)).digest();initial=version()
    while True:
        if a.watch and version()!=initial:os.execv(sys.executable,[sys.executable,*sys.orig_argv[1:]])
        source=SCRATCH/('extension-full-'+revision()[:16]);n=sum(1 for _ in source.glob('*.json.gz'));v=sum(1 for _ in marker_dir('expanded').glob('*.json.gz'))
        if last is None or n-last[0]>=80 or v-last[1]>=80 or n==2080 and complete('expanded'):
            print('扩展六项实际预览',publish(),flush=True);last=n,v
        if not a.watch or n==2080 and complete('expanded'):break
        time.sleep(180)
