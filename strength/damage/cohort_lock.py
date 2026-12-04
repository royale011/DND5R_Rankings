"""Keep a promoted and an ordinary FLOW request from doing the same fixed cohort twice."""
from contextlib import contextmanager
from pathlib import Path
import os
from .store import digest

class HeldByCurrentWorker(RuntimeError):
    """A live worker already owns these particular physical inputs."""

@contextmanager
def claim(output,who,shelf,level,edition):
    if os.name!="posix":
        yield True;return
    import fcntl
    base=Path(output)/"damage-work/cohort-leases";base.mkdir(parents=True,exist_ok=True)
    f=base/(digest((edition,who,shelf,level))+".lock")
    with f.open("a+b") as fd:
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:yield False;return
        try:yield True
        finally:fcntl.flock(fd,fcntl.LOCK_UN)
