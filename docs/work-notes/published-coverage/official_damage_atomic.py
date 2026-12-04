"""Publish a complete file while overlapping Windows readers finish their read."""
import os
import time
from contextlib import contextmanager


def replace(source, target):
    deadline = time.monotonic() + 12.0
    delay = 0.025
    while True:
        try:
            os.replace(source, target)
            return
        except PermissionError as exc:
            if getattr(exc, "winerror", None) not in (5, 32, 33) or time.monotonic() >= deadline:
                raise
            time.sleep(delay)
            delay = min(0.25, delay * 2)


@contextmanager
def writer_lock(path):
    """An event-triggered and a periodic update share one publisher across processes."""
    with path.open("a+b") as stream:
        if stream.tell()==0:stream.write(b"0");stream.flush()
        stream.seek(0)
        if os.name=="nt":
            import msvcrt
            while True:
                try:msvcrt.locking(stream.fileno(),msvcrt.LK_LOCK,1);break
                except OSError as exc:
                    if getattr(exc,"winerror",None) not in (33,36) and exc.errno not in (13,36):raise
            try:yield
            finally:stream.seek(0);msvcrt.locking(stream.fileno(),msvcrt.LK_UNLCK,1)
        else:
            import fcntl
            fcntl.flock(stream,fcntl.LOCK_EX)
            try:yield
            finally:fcntl.flock(stream,fcntl.LOCK_UN)
