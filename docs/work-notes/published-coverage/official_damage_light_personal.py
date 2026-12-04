"""One bounded small personal projection. Large parties, high levels and wide builds remain in the four main slots."""
import argparse
import json
import re
import sys
import time
from official_damage_barbs_inputs import OUT,SCRATCH
from official_damage_spare_worker import enabled,todo,mutex,reserve,release,launched,document
from extension_damage_audit_queue import physical_free
from extension_damage_sources import subjects,book_cases,cohort
from official_extension_personal import approved,project,signed
from dpr.resource_matrix.model import tier

SMALL={'Illrigger','Pugilist','Blood Hunter','Monster Hunter','Expert Sidekick','Warrior Sidekick','Ranger (Revised)',
       'Captain','Champion','Messenger','Scholar','Treasure Hunter','Warden','Kindred'}
ACTIVE=SCRATCH/'light-personal-slot.json'


def active():return enabled() and ACTIVE.is_file() and json.loads(ACTIVE.read_text('utf8')).get('enabled') is True


def eligible(cls,lv,key):
    if not 9<=lv<=16:return False
    if cls not in SMALL:
        observed=set()
        for name in ('fourth-paid-projection.log','small-personal-slot.log','small-personal-matched.log'):
            f=SCRATCH/name
            if not f.is_file():continue
            for line in f.read_text('utf-8-sig',errors='replace').splitlines():
                found=re.search(r'工位实测峰值MiB及秒数 (?:第四|轻) ([0-9.]+) ([0-9.]+) base (.+?) (\d+) (.+) 0$',line)
                if not found:continue
                mem,seconds,other,measured,identity=found.groups();measured=int(measured)
                if other==cls and lv<=measured<=16 and tier(lv)==tier(measured) and float(mem)<=500 and float(seconds)<=15:observed.add(identity)
        if key not in observed and len(observed)<2:return False
    s=subjects()[key]
    return s.cls==cls and sum(len(cohort(key,lv,b)) for b in book_cases(s))<=4


def one(mode,cls,lv,key):
    if mode!='base' or not active() or not approved() or physical_free()<28 or not eligible(cls,lv,key):return 3
    case=reserve(mutex('base',cls,lv));slot=None
    if not case:return 3
    try:
        slot=reserve('Local\\DND5R-Published-DPR-Small-Personal-Only')
        if not slot or signed(key,lv).is_file():return 3
        result=project(key,lv);print('轻工位个人签收',key,lv,result,flush=True);return 0
    finally:release(slot);release(case)


def watch(after_cache=False):
    demoted=set()
    while active():
        if after_cache and not (OUT/'extension-damage-cached-personal-receipts.csv').is_file():time.sleep(10);continue
        if physical_free()<28:time.sleep(20);continue
        group=[(cls,lv,key) for cls,lv,key in todo()['base'] if (cls,lv) not in demoted and eligible(cls,lv,key)]
        if not group:break
        occupied=set();finished=False
        for cls,lv,key in group:
            if (cls,lv) in occupied:continue
            occupied.add((cls,lv));handle=reserve(mutex('base',cls,lv))
            if not handle:continue
            release(handle);status=launched('base',cls,lv,key,light=True)
            if status==3:continue
            if status==5:demoted.add((cls,lv))
            elif status:raise RuntimeError(('轻工位需要核查',status,cls,lv,key))
            finished=True;break
        if not finished:time.sleep(10)
    document(SCRATCH/'light-personal-slot-status.json',{'state':'complete-or-yielded','demoted':sorted(demoted),'available_GiB':physical_free()})


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--one',nargs=4);p.add_argument('--start',action='store_true');p.add_argument('--after-cache',action='store_true');a=p.parse_args()
    if a.one:
        m,c,l,i=a.one;sys.exit(one(m,c,int(l),i))
    if a.start:document(ACTIVE,{'enabled':True,'admit_available_GiB':28,'yield_available_GiB':23,'max_combined_commit_MiB':1280,'wall_limit_seconds':45,'max_fixed_cards':4,'max_level':16})
    watch(a.after_cache)
