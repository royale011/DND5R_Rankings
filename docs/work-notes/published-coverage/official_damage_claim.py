"""Claim one full chassis/level. Independent source-specific lane shards remain compatible."""
from contextlib import contextmanager
import json
import os


def same_windows_process(pid,started):
    import ctypes
    from ctypes import wintypes
    api=ctypes.WinDLL("kernel32",use_last_error=True)
    api.OpenProcess.argtypes=(wintypes.DWORD,wintypes.BOOL,wintypes.DWORD)
    api.OpenProcess.restype=wintypes.HANDLE
    api.GetExitCodeProcess.argtypes=(wintypes.HANDLE,ctypes.POINTER(wintypes.DWORD))
    api.GetProcessTimes.argtypes=(wintypes.HANDLE,*([ctypes.POINTER(wintypes.FILETIME)]*4))
    api.CloseHandle.argtypes=(wintypes.HANDLE,)
    handle=api.OpenProcess(0x1000,False,pid)
    if not handle:return False
    try:
        code=wintypes.DWORD()
        if not api.GetExitCodeProcess(handle,ctypes.byref(code)) or code.value!=259:return False
        times=[wintypes.FILETIME() for _ in range(4)]
        if not api.GetProcessTimes(handle,*(ctypes.byref(v) for v in times)):return False
        birth=((times[0].dwHighDateTime<<32)|times[0].dwLowDateTime)/10_000_000-11644473600
        return birth<=started+1
    finally:api.CloseHandle(handle)


def previous_runner(root,folder,cls,level):
    # An older running Windows worker may predate this lock. Its start time
    # also distinguishes it from unrelated applications reusing the process ID.
    if os.name!="nt":return False
    for file in (root/"runtime").glob("worker-*.json"):
        try:j=json.loads(file.read_text("utf8"))
        except (OSError,ValueError):continue
        if (j.get("rules")==folder.name and j.get("cls")==cls and j.get("level")==level and
            j.get("pid")!=os.getpid() and "finish" not in j and same_windows_process(j["pid"],j["start"])):
            return True
    return False


@contextmanager
def claim(root,folder,cls,level):
    directory=root/"claims"/folder.name;directory.mkdir(parents=True,exist_ok=True)
    with (directory/f"{cls}-{level}.lock").open("a+b") as fp:
        if fp.tell()==0:fp.write(b"0");fp.flush()
        fp.seek(0)
        if os.name=="nt":
            import msvcrt
            try:msvcrt.locking(fp.fileno(),msvcrt.LK_NBLCK,1)
            except OSError as err:
                if err.errno not in (13,36) and getattr(err,"winerror",None) not in (33,36):raise
                yield False;return
            def unlock():
                fp.seek(0);msvcrt.locking(fp.fileno(),msvcrt.LK_UNLCK,1)
        else:
            import fcntl
            try:fcntl.flock(fp,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:yield False;return
            def unlock():fcntl.flock(fp,fcntl.LOCK_UN)
        try:yield not previous_runner(root,folder,cls,level)
        finally:unlock()
