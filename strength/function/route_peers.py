"""Re-evaluate the separately paid regional opponents from the signed native decks."""

from contextlib import closing
from functools import lru_cache
import gzip, json
from . import route_trials as trials
from .core import packed
from .store import connection
from .scene_remeasure import digest
from .replay import execute
from .kernel import materialize
from strength.storage import atomic_bytes


def selected(lv, typ, k, i, branch):
    if typ == "day":
        return i in (15, 18) and k in ("Monk", "Barbarian", "Fighter", "Rogue")
    return (11 <= lv <= 16 and (i, branch) == (8, 1)) or (
        6 <= lv <= 10 and k == "Ranger" and (i, branch) in ((12, 1), (14, 0))
    )


def assignments(db):
    for lv, env, blob in db.execute("select level,env,source from roster order by level,env"):
        for typ, k, i, b, h, share, x, y, px, py, rx, ry in json.loads(gzip.decompress(blob)):
            if share and selected(lv, typ, k, i, b):
                yield lv, env, typ, k, i, b, px, py


@lru_cache(2)
def native(lv):
    with closing(connection(trials.BASE / "function-regional-peers.sqlite3")) as db:
        row = db.execute("select data from asset where name=?", (f"actors/level-{lv}.json.gz",)).fetchone()
        return json.loads(gzip.decompress(gzip.decompress(row[0])))


def run(task):
    lv, env, typ, k, i, b, px, py = task
    label, spec, jobs, _, _ = trials.prepare((lv, 1, k, trials.f.envs[env], "", typ))
    deck = native(lv)
    paid = k + "@paid-drops"
    added = {}

    def include(i):
        if i not in added:
            added[i] = len(spec["profiles"])
            spec["profiles"].append(deck["profiles"][i])
        return added[i]

    spec["families"]["candidate"] = [
        [[([include(i) for i in ids], weight) for ids, weight in stock] for stock in window]
        for window in deck["families"][paid]
    ]
    spec["identities"]["candidate"] = paid
    spec["jobs"] = [
        j
        for j in spec["jobs"]
        if j["task"] == i and (int(j["team"] == "bard") if typ == "day" else j["branch"]) == b
    ]
    if len(spec["jobs"]) != 4:
        raise ValueError(task)
    out = execute(trials.f, (label, spec))
    values = [z["seats"]["candidate"]["mean"][0] for z in out]
    if max(abs(px - values[0]), abs(py - values[1])) > 1e-8:
        raise ValueError((task, values))
    return (task, values, digest(spec), materialize(trials.f, label).name)


def main():
    from .replay import _compute_allowed
    from concurrent.futures import ProcessPoolExecutor
    from pathlib import Path
    import sys

    _compute_allowed()
    with closing(connection(trials.BASE / "function-regional-peers.sqlite3")) as db:
        tasks = list(assignments(db))
    with ProcessPoolExecutor(int(sys.argv[2]), initializer=trials.init) as pool:
        data = list(pool.map(run, tasks))
    atomic_bytes(Path(sys.argv[1]), gzip.compress(packed(data).encode(), mtime=0))
    print("regional paid confirmations", len(data))


if __name__ == "__main__":
    main()
