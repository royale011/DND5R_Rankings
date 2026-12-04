"""Hand an old live menu to the new single producer at the next committed fixed choice."""
from contextlib import closing
from pathlib import Path
import argparse
import json
import os
import time
from .handoff import atomic
from .menu_leases import TRANSITION,try_lease
from .store import ROOT,connection,digest


def active_flow(stage):
    from .assignment import policy
    with closing(connection(stage/'damage.sqlite3')) as db:
        owners={digest((policy()['edition'],r[0],r[1],r[2])):tuple(r) for r in db.execute('SELECT i.identity,i.shelf,c.level,i.base FROM identity i JOIN cell c ON c.who=i.id GROUP BY i.id,c.level')}
    out={}
    for p in Path('/proc').iterdir():
        if not p.name.isdigit():continue
        try:
            if '/dnd5r-strength-damage-' not in (p/'cgroup').read_text() or b'spawn_main' not in (p/'cmdline').read_bytes():continue
            for fd in (p/'fd').iterdir():
                try:t=os.readlink(fd)
                except OSError:continue
                if '/cohort-leases/' in t and (r:=owners.get(Path(t).stem)) and r[3]=='Bard' and r[2] in (19,20):
                    out[int(p.name)]=(r[:3],(p/'stat').read_text().rsplit(')',1)[1].split()[19]);break
        except (OSError,ProcessLookupError):pass
    return out


def active_pc(stage):
    from .pc_claims import process
    p=stage.parent/'pc-cohorts.sqlite3';rows={}
    with closing(connection(p)) as db:
        for pid,birth,who,shelf,lv,slot in db.execute("SELECT pid,birth,identity,shelf,level,slot FROM unit WHERE state='running'"):
            if process(pid)==birth and lv==20 and (who.startswith('Wizard/') if stage.name=='Ranger' else who.startswith('Sorcerer/')):
                rows[pid]=((who,shelf,lv),str(birth),slot)
    return rows


def alive(pid,token,case,stage):
    if os.name=='nt':
        from .pc_claims import process
        if str(process(pid))!=token:return False
        with closing(connection(stage.parent/'pc-cohorts.sqlite3')) as db:
            return bool(db.execute("SELECT 1 FROM unit WHERE pid=? AND identity=? AND shelf=? AND level=? AND state='running'",(pid,*case)).fetchone())
    try:return (Path('/proc')/str(pid)/'stat').read_text().rsplit(')',1)[1].split()[19]==token
    except (FileNotFoundError,ProcessLookupError):return False


def recover_changed(stage):
    stage=Path(stage);root=stage/'damage-work';folder=root/'menu-transition'
    if not folder.is_dir():return
    out=folder/'recovered-dispatchers.json'
    old=json.loads(out.read_bytes()).get('cases',[]) if out.is_file() else []
    observed=[]
    for f in root.glob('queue-*/dispatch-*.json'):
        for row in json.loads(f.read_bytes()).get('failed',[]):
            if TRANSITION in row.get('error',''):
                observed.append([f.name,row.get('identity'),row.get('shelf'),row.get('level')])
    observed=sorted(observed)
    if observed and old!=observed:
        from .resume import recover
        result=recover(stage);atomic(out,json.dumps({'cases':observed,'recovery':result,'at':time.time()},ensure_ascii=False,indent=2).encode())


def arm(stage):
    from .scope import included
    from .assignment import slot_for
    from .source_snapshot import pin,smoke
    stage=Path(stage).resolve();work=stage/'damage-work';folder=work/'menu-transition';folder.mkdir(parents=True,exist_ok=True)
    code=pin();verified=smoke();assert verified['worker_entries_loaded'] and (ROOT/'tmp/strength-vectors/damage-code'/code/'menu_leases.py').is_file()
    real=active_flow(stage) if os.name=='posix' else active_pc(stage)
    if not real:return {'no_live_old_workers':True}
    people={tuple(r[0]) for r in real.values()};current={pid:[list(v[0]),v[1]] for pid,v in real.items()}
    if os.name=='posix':
        # Each original pool assigned three successive published people to a
        # process. Fence other members of these two old printed cohorts before
        # launch of a new die. Fresh, identity-locked owners remove their own row.
        levels={case[2] for case in people}
        with closing(connection(stage/'damage.sqlite3')) as db:
            people.update((who,shelf,lv) for who,shelf in db.execute("SELECT identity,shelf FROM identity WHERE base='Bard'") for lv in levels if included(stage,who) and slot_for(who,'Bard',lv,shelf) is None)
    else:
        # Short loans already stop after their next committed fixed choice.
        people={tuple(v[0]) for v in real.values() if v[2] in range(4)}
    graph=stage/'damage-actions.sqlite3';menus={};held={}
    with closing(connection(graph)) as db:
        for pid,r in real.items():
            who,s,lv=r[0]
            for row in db.execute("""SELECT DISTINCT u.menu FROM actor_card a JOIN menu_use u ON u.card=a.key WHERE a.identity=? AND a.shelf=? AND a.level=?
                   AND NOT EXISTS(SELECT 1 FROM evaluation v WHERE v.menu=u.menu)""",(who,s,lv)):
                menus.setdefault(row[0],set()).add(pid)
    for k,pids in menus.items():
        if len(pids)<2:continue
        ticket=try_lease(stage,k)
        if ticket:held[k]=ticket
    stamp=digest([code,current,sorted(people)])[:16];record={'code':code,'holders':current,'fenced':sorted(people),'existing_shared':{k:sorted(menus[k]) for k in held},'start':time.time()}
    f=folder/(stamp+'.json');atomic(f,json.dumps(record,ensure_ascii=False,indent=2).encode());marker=work/'menu-transition.active';atomic(marker,(stamp+'\n').encode())
    try:
        with closing(connection(graph,write=True)) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS old_menu_producer(identity TEXT,shelf TEXT,level INTEGER,arm TEXT,PRIMARY KEY(identity,shelf,level)) WITHOUT ROWID')
            db.executemany('INSERT OR REPLACE INTO old_menu_producer VALUES(?,?,?,?)',((*case,stamp) for case in people))
            db.execute("CREATE TRIGGER IF NOT EXISTS old_single_producer_boundary BEFORE INSERT ON actor_card WHEN EXISTS(SELECT 1 FROM old_menu_producer b WHERE b.identity=NEW.identity AND b.shelf=NEW.shelf AND b.level=NEW.level) BEGIN SELECT RAISE(ABORT,'"+TRANSITION+"');END")
        while True:
            living={pid for pid,(case,token) in current.items() if alive(pid,token,case,stage)}
            with closing(connection(graph)) as db:
                for menu in list(held):
                    if not (living&menus[menu]) or db.execute('SELECT 1 FROM evaluation WHERE menu=?',(menu,)).fetchone():held.pop(menu).close()
            if not living:break
            time.sleep(3)
    finally:
        for ticket in held.values():ticket.close()
        with closing(connection(graph,write=True)) as db,db:
            db.execute('DELETE FROM old_menu_producer WHERE arm=?',(stamp,))
            if not db.execute('SELECT 1 FROM old_menu_producer').fetchone():db.execute('DROP TRIGGER IF EXISTS old_single_producer_boundary')
        if marker.is_file() and marker.read_text().strip()==stamp:marker.unlink(missing_ok=True)
    record['returned']=time.time();atomic(f,json.dumps(record,ensure_ascii=False,indent=2).encode());return record


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',type=Path);a=p.parse_args();print(json.dumps(arm(a.stage),ensure_ascii=False),flush=True)
