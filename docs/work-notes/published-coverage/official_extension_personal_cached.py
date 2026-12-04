"""Find expansion personal totals recoverable exclusively from existing physical dice."""
from concurrent.futures import ProcessPoolExecutor
import sqlite3
import sys
import time
from official_damage_barbs_inputs import OUT,save
from extension_damage import WORK,ROOT,ident,revision as base_folder
from extension_damage_publish import accepted_folders
from extension_damage_sources import subjects
from extension_damage_kernel import Cache,program
from extension_damage_audit_queue import physical_free
import official_extension_personal as personal


class MissingPhysical(Exception):pass


class NoSampling:
    def __call__(self,jobs,samples,seed):raise MissingPhysical((len(jobs),samples))
    def close(self):pass


def read_only(cls,lv):
    _,physics=program();shape=ident(cls)[:12]+f'-{lv}.sqlite3'
    base=ROOT/'tmp/published-coverage/dpr-jobs/dice-0cd4cb57a7bde991';runner=NoSampling()
    donors=[base/f'{kind}-{lv}.sqlite3' for kind in ('Fighter','Ranger','Rogue','Monk','Wizard','Sorcerer','Bard','Cleric','Warlock')]
    return Cache(WORK/('dice-'+physics[:16])/shape,donors,runner),runner


def chunk(task):
    cls,lv,keys=task;waited=0
    while physical_free()<26:
        time.sleep(15);waited+=15
    before=personal.open_sampler;personal.open_sampler=read_only;done=miss=0
    try:
        for key in keys:
            if personal.signed(key,lv).exists():continue
            try:personal.project(key,lv);done+=1
            except MissingPhysical:miss+=1
    finally:personal.open_sampler=before
    return cls,lv,len(keys),done,miss,waited


if __name__=='__main__':
    if not personal.approved():raise SystemExit('需要先复原全部23个底盘的实际个人测量')
    groups={};files=[({p.name for p in f.glob('*-subject.json.gz')},ok) for f,ok,_ in accepted_folders(base_folder())]
    for lv in (20,19,18,17,16,15,14,13,12,11,10,9,8,7,6,5,4,3,2,1):
        for k,s in subjects().items():
            if lv>s.limit or personal.signed(k,lv).exists():continue
            name=ident(k)[:16]+f'-{lv}-subject.json.gz'
            if any(name in seen and (not ok or ok(s.cls,k,lv)) for seen,ok in files):continue
            groups.setdefault((s.cls,lv),[]).append(k)
    results=[];print('只读骰档的待检身份等级',sum(map(len,groups.values())),flush=True)
    with ProcessPoolExecutor(1,max_tasks_per_child=1) as pool:
        jobs=[pool.submit(chunk,(*k,m)) for k,m in groups.items()]
        for f in jobs:
            r=f.result();results.append(r);print('扩展个人已存骰档',r,flush=True)
    save(OUT/'extension-damage-cached-personal-receipts.csv',('本职','等级','待检身份','新签身份','需要新物理而跳过','内存等待秒'),results)
