"""Reserve the original Windows class/level mutex without taking a local CPU work slot."""
from contextlib import contextmanager
import ctypes
from ctypes import wintypes
import hashlib
import os


@contextmanager
def idle_official_level(cls, level):
    if os.name != "nt":
        raise RuntimeError("admission for the existing Windows producer must run on its host")
    tag = hashlib.sha256(f"Official SCC full - {cls}/{level}".encode()).hexdigest()[:24]
    label = "Local\\DND5R-Published-Extension-DPR-Case-"+tag
    win = ctypes.WinDLL("kernel32",use_last_error=True)
    win.CreateMutexW.argtypes = (wintypes.LPVOID,wintypes.BOOL,wintypes.LPCWSTR)
    win.CreateMutexW.restype = wintypes.HANDLE
    win.WaitForSingleObject.argtypes = (wintypes.HANDLE,wintypes.DWORD)
    win.WaitForSingleObject.restype = wintypes.DWORD
    win.ReleaseMutex.argtypes = (wintypes.HANDLE,)
    win.CloseHandle.argtypes = (wintypes.HANDLE,)
    handle = win.CreateMutexW(None,False,label)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    owned = False
    try:
        result = win.WaitForSingleObject(handle,0)
        if result not in (0,128,258):
            raise ctypes.WinError(ctypes.get_last_error())
        owned = result in (0,128)
        yield owned
    finally:
        if owned:
            win.ReleaseMutex(handle)
        win.CloseHandle(handle)
