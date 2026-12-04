"""An independently recoverable fourth high-level slot, with a real free-memory reserve."""
import argparse
import ctypes
from ctypes import wintypes as wt
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from tempfile import NamedTemporaryFile
from official_damage_atomic import replace
from official_damage_barbs_inputs import SCRATCH,entry,original,key_digest
from extension_damage_audit_queue import physical_free

CFG=SCRATCH/'fourth-slot.json'
STATE=SCRATCH/'fourth-slot-status.json'
EXTRA_INDEX=3
FLOOR=20.
ADMIT=26.


def document(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with NamedTemporaryFile(dir=path.parent,delete=False,mode='w',encoding='utf8') as f:
        tmp=Path(f.name);f.write(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    replace(tmp,path)


def enabled():
    return CFG.exists() and json.loads(CFG.read_text('utf8')).get('slots')==4


def todo():
    from official_damage_barbs_run import stamp
    from official_damage_barbs_full import revision
    from official_damage_barbs_extension import revision as phase_ext
    from official_damage_barbs_publish import load
    from official_damage_barbs_reserved import applicable,receipt
    from extension_damage import revision as ext_base,ident
    from extension_damage_publish import accepted_folders
    from extension_damage_sources import subjects
    from official_extension_personal import approved,directory as individual_dir
    out={s:[] for s in ('personal','base','full','extension')};roster=subjects()
    pdir=SCRATCH/('personal-'+stamp()[:16]);pfiles={p.name:p for p in pdir.glob('*.json.gz')}
    ffiles={p.name for p in (SCRATCH/('full-'+revision()[:16])).glob('*.json.gz')}
    originals={k for k,_,_ in original() if not k.startswith('Fighter/Eldritch Knight/')}
    extfiles={p.name for p in (SCRATCH/('extension-full-'+phase_ext()[:16])).glob('*.json.gz')}
    projected={p.name for p in individual_dir().glob('*.json.gz')} if approved() else set()
    basefolders=[({p.name for p in f.glob('*-subject.json.gz')},rule) for f,rule,_ in accepted_folders(ext_base())]
    for lv in range(20,0,-1):
        for k in sorted(originals):
            h=key_digest(k)[:18]+f'-{lv}.json.gz';cls=k.split('/')[0]
            if entry(k,lv)[0] and (h not in pfiles or applicable(k,lv) and load(pfiles[h]).get('sourceReaction')!=receipt()):
                out['personal'].append((cls,lv,k))
            if h not in ffiles:out['full'].append((cls,lv,k))
        for k,s in roster.items():
            if lv>s.limit:continue
            f=ident(k)[:16]+f'-{lv}-subject.json.gz'
            if key_digest(k)[:18]+f'-{lv}.json.gz' not in projected and not any(f in names and (not pred or pred(s.cls,k,lv)) for names,pred in basefolders):
                out['base'].append((s.cls,lv,k))
            if key_digest(k)[:18]+f'-{lv}.json.gz' not in extfiles:out['extension'].append((s.cls,lv,k))
    return out


k32=ctypes.WinDLL('kernel32',use_last_error=True)
k32.CreateMutexW.argtypes=(wt.LPVOID,wt.BOOL,wt.LPCWSTR);k32.CreateMutexW.restype=wt.HANDLE
k32.WaitForSingleObject.argtypes=(wt.HANDLE,wt.DWORD);k32.WaitForSingleObject.restype=wt.DWORD
k32.ReleaseMutex.argtypes=(wt.HANDLE,);k32.CloseHandle.argtypes=(wt.HANDLE,)


def mutex(mode,cls,lv):
    if mode.startswith('policy-'):
        role=mode.removeprefix('policy-')
        label=('Optional named Apothecary '+role.removeprefix('formula-') if role.startswith('formula-') else
               ('Official SCC full - ' if role=='official' else 'Official SCC extension - ')+cls)
        return 'Local\\DND5R-Published-Extension-DPR-Case-'+hashlib.sha256((label+'/'+str(lv)).encode()).hexdigest()[:24]
    prefix={'personal':'Official SCC personal - ','base':'','full':'Official SCC full - ','extension':'Official SCC extension - '}[mode]
    if mode=='base':
        from official_extension_personal import approved
        if approved():prefix='Verified expansion personal - '
    name=hashlib.sha256((prefix+cls+'/'+str(lv)).encode()).hexdigest()[:24]
    return 'Local\\DND5R-Published-Extension-DPR-Case-'+name


def reserve(name):
    h=k32.CreateMutexW(None,False,name)
    if not h:raise ctypes.WinError(ctypes.get_last_error())
    if k32.WaitForSingleObject(h,0) in (0,128):return h
    k32.CloseHandle(h);return None


def release(h):
    if h:k32.ReleaseMutex(h);k32.CloseHandle(h)


def one(mode,cls,lv,key):
    case=reserve(mutex(mode,cls,lv))
    if not case:return 3
    slot=None
    try:
        slot=reserve('Local\\DND5R-Published-Extension-DPR-High-'+str(EXTRA_INDEX))
        if not slot or not enabled() or physical_free()<ADMIT:return 3
        if mode.startswith('policy-'):
            from official_dpr_party_audit import settle
            result=settle(mode.removeprefix('policy-'),cls,lv,(key,),allow_new=True)
        elif mode=='base':
            from extension_damage import run,code_stamp
            from official_extension_personal import approved,project
            result=project(key,lv) if approved() else run((cls,lv,(key,),code_stamp()))
        else:
            from official_damage_barbs_kernel_fast import worker
            if mode=='personal':
                import official_damage_barbs_run as m
                with worker(m,m.program):result=m.personal_sample(cls,lv,(key,))
            elif mode=='full':
                import official_damage_barbs_full as m
                category='official';folder=SCRATCH/('full-'+m.revision()[:16])
                peers=sorted(k for k,level,lane in original() if level==lv and lane=='close_sustained' and k.split('/')[0]==cls and not k.startswith('Fighter/Eldritch Knight/'))
                jobs=[key,*[k for k in peers if k!=key and not (folder/(key_digest(k)[:18]+f'-{lv}.json.gz')).exists()][:1 if cls in ('Paladin','Wizard') and lv>=17 else 2]]
                with worker(m,m.program,cls):result=m.one(cls,lv,jobs)
            else:
                import official_damage_barbs_extension as m
                from extension_damage_sources import subjects
                category='expanded';folder=SCRATCH/('extension-full-'+m.revision()[:16])
                peers=sorted(k for k,s in subjects().items() if s.cls==cls and lv<=s.limit)
                jobs=[key,*[k for k in peers if k!=key and not (folder/(key_digest(k)[:18]+f'-{lv}.json.gz')).exists()][:2]]
                with worker(m,m.combined):result=m.one(cls,lv,jobs)
            if mode in ('full','extension'):
                from official_dpr_party_audit import settle
                settled=settle(category,cls,lv,jobs,allow_new=True)
                print('第四工位完整机会与队友凭证',jobs,settled,flush=True)
        print('第四工位签收',mode,key,lv,result,flush=True)
        rollover=SCRATCH/'fourth-slot-graceful-reload.json'
        if rollover.is_file() and json.loads(rollover.read_text('utf8')).get('after_child_of')==os.getppid():
            print('本份收据已写，交还旧版调度器',flush=True);return 4
        return 0
    finally:release(slot);release(case)


class BasicLimits(ctypes.Structure):
    _fields_=[('processTime',ctypes.c_int64),('jobTime',ctypes.c_int64),('flags',wt.DWORD),('workingMin',ctypes.c_size_t),
              ('workingMax',ctypes.c_size_t),('activeLimit',wt.DWORD),('affinity',ctypes.c_size_t),('priority',wt.DWORD),('scheduling',wt.DWORD)]


class JobLimits(ctypes.Structure):
    _fields_=[('basic',BasicLimits),('io',ctypes.c_uint64*6),('processMemory',ctypes.c_size_t),('jobMemory',ctypes.c_size_t),
              ('peakProcess',ctypes.c_size_t),('peakJob',ctypes.c_size_t)]


def launched(mode,cls,lv,key,*,light=False):
    # One Windows Job Object contains only this Python and its dice subprocess.
    # Closing it releases their working sets and leaves all three normal slots untouched.
    k32.CreateJobObjectW.argtypes=(wt.LPVOID,wt.LPCWSTR);k32.CreateJobObjectW.restype=wt.HANDLE
    k32.SetInformationJobObject.argtypes=(wt.HANDLE,ctypes.c_int,wt.LPVOID,wt.DWORD)
    k32.AssignProcessToJobObject.argtypes=(wt.HANDLE,wt.HANDLE)
    job=k32.CreateJobObjectW(None,None)
    if not job:raise ctypes.WinError(ctypes.get_last_error())
    proc=None;limits=JobLimits();limits.basic.flags=0x2000
    if light:
        limits.basic.flags|=0x200;limits.jobMemory=1280*1024**2
    state=SCRATCH/'light-personal-slot-status.json' if light else STATE
    begun=time.monotonic();status=None
    try:
        if not k32.SetInformationJobObject(job,9,ctypes.byref(limits),ctypes.sizeof(limits)):raise ctypes.WinError(ctypes.get_last_error())
        script=Path(__file__).with_name('official_damage_light_personal.py') if light else Path(__file__)
        proc=subprocess.Popen([sys.executable,'-B','-X','utf8',str(script.resolve()),'--one',mode,cls,str(lv),key])
        if not k32.AssignProcessToJobObject(job,int(proc._handle)):
            err=ctypes.get_last_error();proc.terminate();proc.wait();raise ctypes.WinError(err)
        document(state,dict(state='running',pid=proc.pid,mode=mode,cls=cls,level=lv,identity=key,available_GiB=physical_free()))
        while True:
            interval=max(.05,min(3,45-(time.monotonic()-begun))) if light else 3
            try:status=proc.wait(timeout=interval);return status
            except subprocess.TimeoutExpired:pass
            available=physical_free()
            if light and (available<23 or time.monotonic()-begun>45 or not enabled()):
                print('轻工位退让；未完配置仍归常规队列',cls,lv,key,round(available,2),flush=True);status=5;return status
            if available<FLOOR or not enabled():
                document(CFG,dict(slots=3,available_GiB=available,reason='memory reserve or external pause'))
                print('已降回3个高阶工位',round(available,2),flush=True);status=4;return status
    finally:
        info=JobLimits();k32.QueryInformationJobObject.argtypes=(wt.HANDLE,ctypes.c_int,wt.LPVOID,wt.DWORD,ctypes.POINTER(wt.DWORD))
        if proc is not None and k32.QueryInformationJobObject(job,9,ctypes.byref(info),ctypes.sizeof(info),None):
            print('工位实测峰值MiB及秒数','轻' if light else '第四',round(info.peakJob/1024**2,1),round(time.monotonic()-begun,2),mode,cls,lv,key,status,flush=True)
        k32.CloseHandle(job)
        if proc and proc.poll() is None:proc.wait(timeout=20)


def supervise():
    import os
    fingerprint=lambda:hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    initial=fingerprint()
    turn=0
    while enabled():
        if fingerprint()!=initial:os.execv(sys.executable,[sys.executable,*sys.orig_argv[1:]])
        candidates=todo()
        priority=('personal','base') if not turn%2 else ('base','personal')
        if not any(candidates[k] for k in priority):
            priority=('full','extension') if not turn%2 else ('extension','full')
            # Actual observed remaining fixed-choice work is concentrated in
            # Paladin/Fighter and Magus/Blood Hunter/Gunslinger. Independent
            # slots already climbing the level range keep their current cases.
            order={'full':('Paladin','Fighter','Bard','Sorcerer','Wizard'),
                   'extension':('Magus','Blood Hunter','Gunslinger','Psion','Apothecary','Tamer')}
            for group in priority:
                weight={c:i for i,c in enumerate(order[group])}
                candidates[group].sort(key=lambda r:(r[1]>=9,weight.get(r[0],len(weight)),-r[1],r[2]))
        if not any(candidates.values()):
            from official_dpr_party_queue import tasks
            for tag,lv,people,_ in tasks():
                _,role,cls=tag.split('|',2);mode='policy-'+role
                candidates.setdefault(mode,[]).extend((cls,lv,k) for k in people)
            priority=tuple(k for k in candidates if k.startswith('policy-'))
            if not priority:break
        used=set();worked=False
        if physical_free()>=ADMIT:
            for mode in priority:
                for cls,lv,key in candidates[mode]:
                    name=mutex(mode,cls,lv)
                    if name in used:continue
                    used.add(name);case=reserve(name)
                    if not case:continue
                    release(case);begin=time.monotonic();status=launched(mode,cls,lv,key)
                    if status==4:return
                    if status==3:continue
                    if status:raise RuntimeError(('第四工位异常退出，保留现有断点',status,mode,cls,lv,key))
                    print('第四工位实耗秒',round(time.monotonic()-begin,2),mode,cls,lv,key,flush=True);worked=True;turn+=1;break
                if worked:break
        if not worked:
            document(STATE,dict(state='waiting',available_GiB=physical_free(),reserve_GiB=FLOOR));time.sleep(30)
    document(STATE,dict(state='complete-or-released',available_GiB=physical_free()))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--one',nargs=4);parser.add_argument('--enable',action='store_true');a=parser.parse_args()
    if a.one:
        mode,cls,lv,key=a.one;sys.exit(one(mode,cls,int(lv),key))
    if a.enable:document(CFG,dict(slots=4,reserve_GiB=FLOOR,admission_GiB=ADMIT,reason='authorized fourth high slot; individual inputs first'))
    supervise()
