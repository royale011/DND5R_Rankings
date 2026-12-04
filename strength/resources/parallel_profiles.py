"""Independent source-only level shards. Workers never read past scores or own the shared index writer."""
from pathlib import Path
from contextlib import closing
from concurrent.futures import ProcessPoolExecutor,as_completed
import json,os
from . import sources

def level_job(task):
    lv,folder,approved,allowed=task;folder=Path(folder)
    from .input_record import watch,modules,hash_files
    tracked=None
    if os.environ.get('DND5R_RESOURCE_TRACE_OUTPUT'):
        tracked=watch(sources.ROOT,Path(os.environ['DND5R_RESOURCE_TRACE_OUTPUT']),allowed)
    from .card_diff import ro
    from .cold_checks import PublishedResolver
    from .loads import profiles
    with closing(ro(folder/'resource-index.sqlite3'))as cx:
        b=PublishedResolver(cx);b.folder=folder;b.admitted=set(approved);sources.projects()
        profiles(b,input_source='rules',levels=[lv],register=False)
    if tracked:
        inputs,rejected=tracked;assert not rejected;modules(sources.ROOT,inputs);inputs.active=False
        # Imported rule data are also registered by the parent resource reader.
        # Hash program/control files in each worker; hash rulebooks once centrally.
        host_files={p for p in inputs if not p.relative_to(sources.ROOT).parts[0].startswith(('5etools','DND'))}
        return lv,{**{p.relative_to(sources.ROOT).as_posix():'' for p in inputs},**hash_files(sources.ROOT,host_files)}
    return lv,{}

def regions(b,workers,allowed=()):
    from .loads import profiles
    if not 1<=workers<=20:raise ValueError('1–20 independent level workers required')
    if workers==1:profiles(b,input_source='rules');return {}
    profiles(b,input_source='rules',levels=())
    for l in range(1,21):b.db.execute("insert into shard values('profiles',?,?)",(str(l),f'resource-profiles-L{l:02}.sqlite3'))
    b.db.commit()
    collected={}
    # One interpreter per submitted level keeps independent release choices reproducible
    # even where an old source normalizer retains per-class memoized state.
    with ProcessPoolExecutor(workers,max_tasks_per_child=1)as pool:
        waits=[pool.submit(level_job,(l,b.folder,sorted(b.admitted),[str(x) for x in allowed])) for l in range(1,21)]
        for fin in as_completed(waits):
            lv,items=fin.result()
            for p,h in items.items():
                if collected.setdefault(p,h)!=h:raise ValueError(('construction inputs changed between level workers',p))
            print('source profiles',lv,flush=True)
    return collected
