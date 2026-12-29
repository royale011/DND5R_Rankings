"""Isolated inter-process physical-request experiment. No cross-seat menu reuse."""

from __future__ import annotations
import sys, sqlite3, hashlib, json, os, gzip, time, multiprocessing, resource
from pathlib import Path
from collections import Counter
from time import perf_counter_ns as now
from contextlib import closing
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode, digest
from strength.physical_workers import physical_cpus
from meter import profile
from totals import fingerprint, load


def tag(physics, job, n, seed):
    # Unchanged full physical object *and* kernel and salt, after local
    # memory and certified parent lookup. No renaming, no shape heuristics.
    return hashlib.sha256(encode([physics, n, seed, job])).digest()


def build(path):
    require(not path.exists(), "new exchange required")
    with closing(sqlite3.connect(path)) as db:
        db.execute(
            "CREATE TABLE answer (k BLOB PRIMARY KEY, owner INTEGER NOT NULL,v BLOB) WITHOUT ROWID"
        )
        db.commit()


class Exchange:
    def __init__(self, conn, owner, mode):
        require(mode in ("local", "finished", "ready"), "unknown sharing")
        self.conn = conn
        self.owner = owner
        self.mode = mode
        self.answers = []
        self.current = {}
        self.pending = {}
        self.stats = Counter()
        self.steps = []
        self.cohorts = Counter()

    def begin(self, s, todo, n, seed):
        require(not self.current and not self.pending, "incomplete earlier decision")
        self.n = n
        self.start = now()
        self.stats["eligible"] += len(todo)
        if self.mode == "local":
            self.before = self.start
            return
        ids = {
            h: tag(s.physics, row, n, seed)
            for h, row in todo.items()
            if "sourceStateSha256" not in row
        }
        self.stats["key"] += now() - self.start
        t = now()
        db = self.conn
        with db:
            db.execute("BEGIN IMMEDIATE")
            for h, k in ids.items():
                prior = db.execute(
                    "SELECT owner,v FROM answer WHERE k=?", (k,)
                ).fetchone()
                if prior and prior[1] is not None:
                    self.cohorts["finished", n] += 1
                    s.values[h] = json.loads(prior[1])
                elif prior and self.mode == "ready":
                    require(prior[0] != self.owner, "reentrant dependency")
                    self.cohorts["inflight", n] += 1
                    self.pending[h] = k
                else:
                    self.current[h] = k
                    if self.mode == "ready":
                        db.execute(
                            "INSERT INTO answer VALUES(?,?,NULL)", (k, self.owner)
                        )
                    continue
                self.stats["saved"] += 1
                s.reused += 1
                del todo[h]
        self.before = now()
        self.stats["claim"] += self.before - t

    def finish(self, s, work, ids):
        arrive = now()
        self.stats["solveAndPersist"] += arrive - self.before
        self.stats["solved"] += len(work)
        db = self.conn
        if self.mode != "local":
            # Always release every owned answer before waiting for another
            # worker, even when we each won some of the keys. This prevents
            # reciprocal waits between different actor menus.
            with db:
                db.execute("BEGIN IMMEDIATE")
                for h, k in self.current.items():
                    value = encode(s.values[h])
                    if self.mode == "ready":
                        wrote = db.execute(
                            "UPDATE answer SET v=? WHERE k=? AND owner=? AND v IS NULL",
                            (value, k, self.owner),
                        )
                        require(wrote.rowcount == 1, "missing claim")
                    else:
                        wrote = db.execute(
                            "INSERT OR IGNORE INTO answer VALUES(?,?,?)",
                            (k, self.owner, value),
                        )
                        if not wrote.rowcount:
                            self.stats["simultaneous"] += 1
                            require(
                                db.execute(
                                    "SELECT v FROM answer WHERE k=?", (k,)
                                ).fetchone()
                                == (value,),
                                "different answers",
                            )
            self.current.clear()
            polling = now()
            self.stats["fill"] += polling - arrive
            while self.pending:
                require(
                    now() - polling < 120_000_000_000,
                    "stalled partner, discard experiment",
                )
                for h, k in list(self.pending.items()):
                    (v,) = db.execute("SELECT v FROM answer WHERE k=?", (k,)).fetchone()
                    if v is not None:
                        s.values[h] = json.loads(v)
                        del self.pending[h]
                if self.pending:
                    time.sleep(0.002)
            self.stats["wait"] += now() - polling
        mark = now()
        self.answers.append([[h.hex(), s.values[h]] for h in ids])
        self.steps.append(
            [
                self.n,
                len(ids),
                len(work),
                self.before - self.start,
                arrive - self.before,
                mark - arrive,
            ]
        )
        self.stats["audit"] += now() - mark


def run_one(i, cpu, folder, mode, who, base, shared, lanes):
    os.sched_setaffinity(0, {cpu})
    out = folder / str(i)
    with closing(sqlite3.connect(folder / "joint.db", timeout=120)) as db:
        x = Exchange(db, i, mode)
        profile(out, shared, who, base, lanes=lanes, exchange=x)
        r = load(out / "timed.json")
        k = r["measure"]
        require(
            x.stats["solved"] == k["actual_new_dice_jobs"]
            and x.stats["eligible"] == x.stats["solved"] + x.stats["saved"],
            "work count",
        )
        answers = encode(x.answers)
        require(len(x.steps) == len(r["requests"]), "unexpected stage")
        (out / "answers.gz").write_bytes(gzip.compress(answers, 1, mtime=0))
        return dict(
            slot=i,
            actor=who,
            payments=digest(fingerprint(out, len(lanes))),
            signed=r["verified"],
            queries=digest(r["requests"]),
            values=hashlib.sha256(answers).hexdigest(),
            reusedAtSource=k.get("reused_dice_jobs", 0) - x.stats["saved"],
            stats=dict(x.stats),
            steps=x.steps,
            claims=[[*key, v] for key, v in sorted(x.cohorts.items())],
            peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
            childPeak=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss * 1024,
        )


def group(shared, out, mode, pairs, lanes):
    # Each identity remains independently locked and produces its own
    # complete menu, choices, payments, observations and verification.
    require(out.resolve().is_relative_to("/tmp") and not out.exists(), "isolated")
    require(
        len(pairs) == len({s for s, d in pairs}) and len(pairs) >= 2, "duplicate roles"
    )
    cpus = physical_cpus()
    require(len(pairs) == len(cpus), "one work stream per core")
    start = now()
    out.mkdir()
    build(out / "joint.db")
    with multiprocessing.get_context("spawn").Pool(len(cpus)) as pool:
        rows = pool.starmap(
            run_one,
            [
                (i, cpus[i], out, mode, w, b, shared, lanes)
                for i, (w, b) in enumerate(pairs)
            ],
            chunksize=1,
        )
    with closing(sqlite3.connect(out / "joint.db")) as db:
        require(
            db.execute("pragma integrity_check").fetchone() == ("ok",)
            and not db.execute("SELECT 1 FROM answer WHERE v IS NULL").fetchone(),
            "unclosed physical request",
        )
    evidence = dict(
        method=mode, wall=now() - start, lanes=lanes, rows=rows, rankEligible=False
    )
    (out / "metrics.json").write_bytes(encode(evidence))
    print(
        mode,
        evidence["wall"] / 1e9,
        [(r["stats"].get("saved", 0), r["stats"]["solved"]) for r in rows],
        flush=True,
    )


if __name__ == "__main__":
    root = Path(sys.argv[1])
    actors = sys.argv[5:]
    require(len(actors) % 2 == 0, "pair identity and baseline")
    pairs = [
        (w, root / b if b != "-" else None)
        for w, b in zip(actors[::2], actors[1::2], strict=True)
    ]
    group(
        root / "rules", root / sys.argv[2], sys.argv[3], pairs, sys.argv[4].split(",")
    )
