"""One producer for a complete joint physical menu; each consumer still verifies its own funding."""
from contextlib import contextmanager,closing
from contextvars import ContextVar
from pathlib import Path
import json
import os
import time

from .handoff import atomic
from .store import connection,digest

DEFER=ContextVar("defer_inflight_joint_menu",default=False)
TRANSITION="MENU_SINGLE_PRODUCER_BEFORE_NEXT_UNPAID_FIXED_CHOICE"


class InFlight(Exception):
    def __init__(self,menu):self.menu=menu;super().__init__(menu)


@contextmanager
def other_work_first():
    token=DEFER.set(True)
    try:yield
    finally:DEFER.reset(token)


def lock_file(root,menu):
    # Bound the number of filesystem objects. An unrelated stripe collision can
    # only postpone a choice. Actual values still require a full SHA and funding.
    return Path(root)/"damage-work/menu-leases"/(f"{int(menu[:12],16)%8192:04x}.lock")


class Lease:
    def __init__(self,fd):self.fd=fd
    def close(self):
        if self.fd is None:return
        if os.name=="nt":
            import msvcrt
            self.fd.seek(0);msvcrt.locking(self.fd.fileno(),msvcrt.LK_UNLCK,1)
        else:
            import fcntl
            fcntl.flock(self.fd,fcntl.LOCK_UN)
        self.fd.close();self.fd=None


def try_lease(root,menu):
    f=lock_file(root,menu);f.parent.mkdir(exist_ok=True,parents=True)
    fd=os.fdopen(os.open(f,os.O_CREAT|os.O_RDWR,0o600),"r+b",buffering=0)
    fd.seek(0)
    if os.name=="nt":
        import errno,msvcrt
        try:msvcrt.locking(fd.fileno(),msvcrt.LK_NBLCK,1)
        except OSError as exc:
            fd.close()
            if exc.errno in (errno.EACCES,errno.EAGAIN,errno.EDEADLK):return None
            raise
    else:
        import fcntl
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:fd.close();return None
    if not os.fstat(fd.fileno()).st_size:fd.write(b"0");fd.seek(0)
    return Lease(fd)


def take(root,menu):
    while True:
        lease=try_lease(root,menu)
        if lease:return lease
        if DEFER.get():raise InFlight(menu)
        time.sleep(.15)


def admit_cohort(root,who,shelf,level):
    # An old worker has no menu lock. Its next paid choice is fenced in SQLite;
    # the replacement already owns this identity's exclusive cohort lease.
    root=Path(root);f=root/"damage-work/menu-transition.active"
    if not f.is_file():return
    dbfile=root/"damage-actions.sqlite3"
    with closing(connection(dbfile,write=True)) as db,db:
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='old_menu_producer'").fetchone():
            db.execute("DELETE FROM old_menu_producer WHERE identity=? AND shelf=? AND level=?",(who,shelf,level))


def path_for(root,who,shelf,level):
    return Path(root)/"damage-work/menu-wait"/(digest((who,shelf,level))+".json")


def waiting(root,who,shelf,level,edition,needs):
    f=path_for(root,who,shelf,level)
    if not needs:
        if f.is_file():f.unlink(missing_ok=True)
        return
    data={"identity":who,"shelf":shelf,"level":level,"edition":edition,"menus":sorted(set(needs)),"at":time.time()}
    atomic(f,json.dumps(data,ensure_ascii=False).encode())
    if os.name=="posix":
        from .resume import pool
        with closing(connection(Path(root)/"damage.sqlite3")) as db:
            cls=db.execute("SELECT base FROM identity WHERE identity=? AND shelf=?",(who,shelf)).fetchone()[0]
        contract=Path(root)/"damage-flow-dispatch.json"
        kept=json.loads(contract.read_bytes())["primary_inflight"] if contract.is_file() else []
        tag="primary" if [cls,level] in kept else pool(cls,level)
        from .source_revision import needed
        priority=Path(root)/"damage-work/priority";name="waiting-menu-"+digest((who,shelf,level,edition,needed(who,level)))[:24]+".json"
        if not any((priority/r/name).exists() for r in ("pending","claimed","complete","failed")):
            atomic(priority/"pending"/name,json.dumps({"operation":"finish-shared-inputs","flow_pool":tag,"source_case":[who,shelf,level]}).encode())


def available(root,who,shelf,level):
    root=Path(root);path=path_for(root,who,shelf,level)
    if not path.is_file():return True
    try:data=json.loads(path.read_bytes())
    except FileNotFoundError:return True
    if (root/'damage.sqlite3').is_file():
        with closing(connection(root/'damage.sqlite3')) as db:
            count=db.execute("""SELECT count(*) FROM current_cell v JOIN cell c ON c.id=v.cell JOIN identity i ON i.id=c.who
                    WHERE i.identity=? AND i.shelf=? AND c.level=? AND v.edition=?""",(who,shelf,level,data['edition'])).fetchone()[0]
            if count==6:return True
    catalog=root/"damage-actions.sqlite3"
    if not catalog.is_file():return True
    with closing(connection(catalog)) as db:
        for menu in data["menus"]:
            if db.execute("SELECT 1 FROM evaluation WHERE menu=? LIMIT 1",(menu,)).fetchone():return True
            free=try_lease(root,menu)
            if free:
                free.close();return True
    return False


def ready_request(root,request):
    if request.get('retry_after',0)>time.time():return False
    op=request.get('operation')
    if op!='finish-shared-inputs' and not (op=='reclaim-failed-group' and request.get('physical_key')==TRANSITION):return True
    case=request.get('source_case')
    if not case or not available(root,*case):return False
    from .cohort_lock import claim
    from .assignment import policy
    with claim(root,*case,policy()['edition']) as free:return free
