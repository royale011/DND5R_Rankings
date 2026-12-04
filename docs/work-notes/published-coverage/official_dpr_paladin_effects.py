"""Check the optional pure-owner fast path on real SCC Paladin preparations before enabling it."""
import hashlib
import inspect
import json
import time
from contextlib import contextmanager
from collections import defaultdict
import csv

from official_damage_barbs_inputs import HERE,OUT,SCRATCH,key_digest,save
from official_damage_barbs_publish import load
from official_damage_barbs_full import revision,funded_scopes
from official_damage_barbs_kernel import program
from official_damage_barbs_run import Store
from official_damage_barbs_actions import patched
from official_damage_paladin_router import install,SOURCE_HASH
from official_dpr_party_policies import trace
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import LANES
from dpr.resource_matrix.subclasses import measure
from dpr.resource_matrix.subclasses.deployment import preparation
from dpr.retained_support import registered,REGISTRY,witnesses


class Captured(Exception):pass


@contextmanager
def certified(cls):
    if cls!='Paladin':yield;return
    witness=OUT/'official-barbs-dpr-paladin-owner-controls.csv'
    source=HERE/'official_damage_paladin_router.py'
    if not witness.is_file() or hashlib.sha256(source.read_bytes()).hexdigest()!='928ae969a08a8b4ba6a9c9d3459120a642122231283bb5fa44e3934c5e6da558':yield;return
    evidence=defaultdict(list);physics=program()[1]
    with witness.open(encoding='utf-8-sig',newline='') as fp:
        for r in csv.DictReader(fp):
            if r['SCC骰核SHA256']==physics and r['原归属函数SHA256']==SOURCE_HASH:
                evidence[r['等级'],r['lane']].append(r)
    eligible={('9','close_sustained'),('9','close_burst'),('20','close_sustained'),('20','close_burst')}
    if set(evidence)!=eligible or any(len({(r['物理任务序列SHA256'],r['完整结果SHA256']) for r in group})!=1
            or {r['快捷'] for r in group}!={'True','False'} for group in evidence.values()):yield;return
    try:undo=install(cls)
    except ValueError:yield;return
    try:yield
    finally:undo()


def run(lv,card,lane,probe=False):
    cls='Paladin';script,dice=program()
    def existing(jobs,number,seed):raise ValueError(('要求只读既有骰档时缺票',number,len(jobs)))
    native={l:engine.native(cls,lv,l) for l in LANES};signatures={};timings=[]
    for fast in (False,True,True,False):
        store=Store(cls,lv,existing,dice);store.stream=existing;store.alias_stream=None
        restore=install(cls) if fast else lambda:None;old=store.numeric;calls=[]
        def checked(jobs,n,seed):
            raw=hashlib.sha256()
            for j in jobs:raw.update(json.dumps(j,sort_keys=True,separators=(',',':')).encode());raw.update(b'\0')
            calls.append((n,seed,len(jobs),raw.hexdigest()))
            if probe:raise Captured
            return old(jobs,n,seed)
        store.numeric=checked;start=time.process_time();out={}
        try:
            ps=measure.make_portfolios(cls,lv,None,card,native)
            retained=registered(REGISTRY.stat().st_mtime_ns).get((cls,lv),{}) if REGISTRY.is_file() else {}
            for l in LANES:
                keep=retained.get((cls,card,l));ps[l]=[*ps[l],*witnesses(cls,lv,l,ps[l],keep)] if keep else ps[l]
            sc=funded_scopes(preparation(cls,lv,None,card),cls,lv,None,card)
            with patched(cls,lv,False,'',True),trace(True):
                try:out=engine.solve_class_level(cls,lv,256,8192,engine.SEED,portfolios=ps,lanes=[lane],party=True,simulation=store,deployments=sc)[2][lane]
                except Captured:
                    if not probe:raise
            elapsed=time.process_time()-start
            pair=key_digest(calls),key_digest(out);signatures[fast]=pair
            if len(set(signatures.values()))!=1:raise ValueError(('圣武士快捷生成与原事件不同',lv,card,lane,signatures))
            timings.append((lv,card,lane,'候选全物理输入' if probe else '全部机会实值',fast,elapsed,sum(r[2] for r in calls),*pair,SOURCE_HASH,dice))
        finally:restore();store.close()
    return timings


if __name__=='__main__':
    data=[]
    for lv,opt,lane,probe in ((9,'evocation@early_dual','close_sustained',False),(9,'ordinary@shield','close_burst',False),
                              (20,'evocation@early_dual','close_sustained',True),(20,'ordinary@shield','close_burst',True)):
        subset=run(lv,opt,lane,probe);data.extend(subset);print(lv,opt,lane,[(r[4],round(r[5],4),r[6]) for r in subset],flush=True)
    save(OUT/'official-barbs-dpr-paladin-owner-controls.csv',('等级','固定卡','lane','检验','快捷','PythonCPU秒','实际输入数','物理任务序列SHA256',
         '完整结果SHA256','原归属函数SHA256','SCC骰核SHA256'),data)
