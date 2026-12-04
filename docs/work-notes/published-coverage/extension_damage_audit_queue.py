"""Resume signed class/level cohorts with a bounded Windows working set."""
import argparse
import ctypes
import hashlib
import json
import os
import time
from concurrent.futures import FIRST_COMPLETED,ProcessPoolExecutor,wait
from pathlib import Path


def physical_free():
    if os.name!="nt":return float("inf")
    class Memory(ctypes.Structure):
        _fields_=[("size",ctypes.c_uint32),("load",ctypes.c_uint32)]+[(f"m{i}",ctypes.c_uint64) for i in range(7)]
    m=Memory();m.size=ctypes.sizeof(m)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):raise OSError("Cannot read physical memory")
    return m.m1/1024**3

def launch(task):
    cls,lv,identities,_=task
    policy_job=cls.startswith('SCC party policy|')
    handles=[];acquired=[];case=None
    if os.name=="nt":
        from ctypes import wintypes as w
        k=ctypes.WinDLL("kernel32",use_last_error=True)
        k.CreateMutexW.argtypes=(w.LPVOID,w.BOOL,w.LPCWSTR);k.CreateMutexW.restype=w.HANDLE
        k.WaitForMultipleObjects.argtypes=(w.DWORD,ctypes.POINTER(w.HANDLE),w.BOOL,w.DWORD);k.WaitForMultipleObjects.restype=w.DWORD
        k.ReleaseMutex.argtypes=(w.HANDLE,);k.CloseHandle.argtypes=(w.HANDLE,)
        k.WaitForSingleObject.argtypes=(w.HANDLE,w.DWORD);k.WaitForSingleObject.restype=w.DWORD
        lock_cls=cls
        if policy_job:
            _,kind,body=cls.split('|',2)
            lock_cls=(('Official SCC full - ' if kind=='official' else 'Official SCC extension - ')+body
                      if not kind.startswith('formula-') else 'Optional named Apothecary '+kind.removeprefix('formula-'))
        name=hashlib.sha256((lock_cls+"/"+str(lv)).encode()).hexdigest()[:24]
        case=k.CreateMutexW(None,False,"Local\\DND5R-Published-Extension-DPR-Case-"+name)
        if not case:raise OSError('Cannot open class/level mutex')
        handles.append(case)
        if lv>=9 or policy_job:
            pool=[k.CreateMutexW(None,False,"Local\\DND5R-Published-Extension-DPR-High-"+str(i)) for i in range(3)]
            if not all(pool):raise OSError("Cannot open the high-level worker slots")
            handles.extend(pool);native=(w.HANDLE*3)(*pool)
            def capacity(timeout):
                v=k.WaitForMultipleObjects(3,native,False,timeout)
                if v==258:return None
                idx=v-128 if 128<=v<131 else v
                if idx>=3:raise OSError('Cannot acquire a high-level worker slot')
                return pool[idx]
            # A waiting ordinary job cannot reserve every remaining identity
            # on a level while the independently admitted fourth slot is free.
            # Hold both mutexes at once or release the first before waiting.
            while True:
                if k.WaitForSingleObject(case,0xffffffff) not in (0,128):raise OSError('Cannot reserve class/level')
                permit=capacity(0)
                if permit:break
                k.ReleaseMutex(case);permit=capacity(0xffffffff)
                state=k.WaitForSingleObject(case,0)
                if state in (0,128):break
                k.ReleaseMutex(permit)
                if state!=258:raise OSError('Cannot test class/level mutex')
            acquired.extend((case,permit))
        else:
            if k.WaitForSingleObject(case,0xffffffff) not in (0,128):raise OSError('Cannot reserve class/level')
            acquired.append(case)
    # Windows spawns a fresh interpreter for each cohort. Sign the exact
    # source that interpreter sees, including a warranted sparse correction
    # made after the parent formed its queue.
    try:
        if policy_job:
            from official_dpr_party_audit import settle
            _,kind,body=cls.split('|',2)
            return settle(kind,body,lv,identities,allow_new=True)
        if cls=="Apothecary alternate formula budget":
            from extension_damage_checks_formula_budget import projection
            return projection(lv)
        if cls.startswith('Optional named Apothecary '):
            from official_apothecary_dpr import solve
            return solve(lv,cls.removeprefix('Optional named Apothecary '))
        if cls.startswith("Official SCC personal - "):
            import official_damage_barbs_run as work
            from official_damage_barbs_kernel_fast import worker
            start=time.perf_counter()
            with worker(work,work.program):
                return (*work.personal_sample(cls.removeprefix("Official SCC personal - "),lv,identities),round(time.perf_counter()-start,2))
        if cls.startswith("Official SCC full - "):
            import official_damage_barbs_full as work
            from official_damage_barbs_kernel_fast import worker
            from official_dpr_party_audit import settle
            start=time.perf_counter()
            name=cls.removeprefix('Official SCC full - ')
            with worker(work,work.program,name):result=work.one(name,lv,identities)
            settle('official',name,lv,identities,allow_new=True)
            return (*result,round(time.perf_counter()-start,2))
        if cls.startswith("Official SCC extension - "):
            import official_damage_barbs_extension as work
            from official_damage_barbs_kernel_fast import worker
            from official_dpr_party_audit import settle
            start=time.perf_counter()
            name=cls.removeprefix('Official SCC extension - ')
            with worker(work,work.combined):result=work.one(name,lv,identities)
            settle('expanded',name,lv,identities,allow_new=True)
            return (*result,round(time.perf_counter()-start,2))
        from extension_damage import run,code_stamp,revision,ident
        from extension_damage_publish import accepted_folders
        sources=accepted_folders(revision())
        identities=tuple(key for key in identities if not any((not good or good(cls,key,lv)) and
                    (folder/(ident(key)[:16]+f"-{lv}-subject.json.gz")).is_file() for folder,good,_ in sources))
        if not identities:return cls,lv,"既有签收",0,0
        return run((cls,lv,identities,code_stamp()))
    finally:
        for h in reversed(acquired):k.ReleaseMutex(h)
        for h in handles:k.CloseHandle(h)

def main():
    from extension_damage import code_stamp,revision,subjects,ident
    from extension_damage_publish import accepted_folders
    p=argparse.ArgumentParser()
    p.add_argument("--levels",type=int,nargs="+",required=True);p.add_argument("--classes",nargs="+");p.add_argument("--ids",nargs="+")
    p.add_argument("--workers",type=int,default=3);p.add_argument("--free-gib",type=float,default=11)
    p.add_argument("--latest-delta",action="store_true")
    p.add_argument("--diseases",action="store_true")
    o=p.parse_args();tag=code_stamp();data=subjects();classes=o.classes or sorted({s.cls for s in data.values()})
    folder=revision();sources=accepted_folders(folder);tasks=[];passed=0
    def done(k,lv):
        cls=data[k].cls
        return any((not condition or condition(cls,k,lv)) and (d/(ident(k)[:16]+f"-{lv}-subject.json.gz")).is_file()
                   for d,condition,_ in sources)
    for lv in o.levels:
        for cls in classes:
            from extension_damage_finish import affected
            from extension_damage_diseases import affected as final
            selected=tuple(k for k,s in data.items() if s.cls==cls and lv<=s.limit and (not o.latest_delta or affected(k,lv))
                           and (not o.diseases or final(k,lv)) and (not o.ids or k in o.ids))
            needed=tuple(k for k in selected if not done(k,lv))
            passed+=len(selected)-len(needed)
            if needed:tasks.append((cls,lv,needed,tag))
    print("工作版本",tag,"已签身份等级",passed,"待办职业等级",len(tasks),"工位上限",o.workers,flush=True)
    failures=[];tasks=iter(tasks);finished=False;waiting={};lastwarn=0.
    with ProcessPoolExecutor(o.workers,max_tasks_per_child=1) as pool:
        while waiting or not finished:
            while not finished and len(waiting)<o.workers:
                if physical_free()<o.free_gib:
                    if time.monotonic()-lastwarn>300:
                        print("保留现有工位，等待内存",round(physical_free(),2),flush=True);lastwarn=time.monotonic()
                    break
                task=next(tasks,None)
                if task is None:finished=True;break
                waiting[pool.submit(launch,task)]=task[:2];time.sleep(.7)
            if waiting:
                completed,_=wait(waiting,timeout=15,return_when=FIRST_COMPLETED)
                for fut in completed:
                    try:print("签收",fut.result(),flush=True)
                    except Exception as exc:
                        failures.append([*waiting[fut],repr(exc)]);print("待修复",failures[-1],flush=True)
                    del waiting[fut]
            elif not finished:time.sleep(7)
    if failures:raise SystemExit(json.dumps(failures,ensure_ascii=False))
if __name__=="__main__":main()
