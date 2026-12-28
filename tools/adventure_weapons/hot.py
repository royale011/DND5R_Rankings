"""Add one specific feature to a paid Fighter. Never read a child result while executing."""

import json
import sys
import time
import zlib
from collections import Counter
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import cohorts as c
import decisions as d
import replay as r
import scene
import walk

from strength.adventure import light_patrol
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import ROOT, checksum

FAST = ("checked", "routes", "light", "hybrid")
WALK = None


def version():
    # Include the actual controller, battle engines and tables used in this process.
    paths = {
        Path(m.__file__).resolve()
        for m in tuple(sys.modules.values())
        if getattr(m, "__file__", None)
    }
    dep = {
        str(p.relative_to(ROOT)): checksum(p)
        for p in paths
        if p.is_relative_to(ROOT / "strength") and p.suffix == ".py"
    }
    here = Path(__file__).resolve().parent
    for name in ("hot", "replay", "scene", "cohorts", "decisions"):
        dep[name] = checksum(here / (name + ".py"))
    for ext in ("py", "cpp"):
        dep["walk." + ext] = checksum(Path(walk.__file__).with_suffix("." + ext))
    return digest(
        [
            dep,
            c.RULES,
            c.SOURCE,
            c.dex.stamp(),
            c.dex.pilot.draws(),
            sys.version_info[:3],
        ]
    )


def witness(ob):
    require(ob.mode == "protect" and set(ob.paths) == {"protect"}, "parent only")
    runs = []
    for (_name, _, events), selected in zip(
        ob.records, ob.paths["protect"], strict=True
    ):
        path = []
        for event, move in zip(events, selected, strict=True):
            _, _, key, _, menu, receipt = event
            route = key == "approach"
            require(not menu.spent and not (move and move.bonus), "parent paid special")
            # Retain selection inputs independently of hit/miss. No future target HP, dice or next turn.
            path.append(
                [
                    menu,
                    receipt[0][12] if route else None,
                    move,
                    None if route or not move else bool(receipt["face"][1]),
                ]
            )
        runs.append(path)
    return runs


def read_menu(data):
    v = list(data)
    v[8] = tuple(d.Target(*t) for t in v[8])
    v[10] = tuple(v[10])
    return d.Menu(*v)


def project(build, seq, summary):
    # Restricted to this pair. In particular, no change to start-of-turn
    # resources, initiative, movement, teammates, provisioning or defence.
    source = d.policies(build)["protect"]
    policy = d.policies(build)["viking"]
    require(source._replace(bonus=True, estimate_bonus=True) == policy, "unproved path")
    paths = []
    silent = False
    for section in seq:
        path = []
        for raw, budget, original, hit in section:
            menu = read_menu(raw)
            require(menu.build == build and not menu.spent, "different opening")
            before = d.Intent(*original) if original else None
            if budget is not None:
                target = d.intercept(menu, policy, budget)
                after = d.Intent(
                    target or "", "step" if target else "hold", "route", "", False
                )
                if after != before:
                    return None, "approach"
            else:
                after = d.lookup(menu, policy)
                if (
                    (after is None) != (before is None)
                    or after
                    and after.physical != before.physical
                ):
                    return None, "choice"
                if after:
                    require(type(hit) is bool, "unresolved swing")
                    if hit and after.on_hit != before.on_hit:
                        return None, "hit"
                    if not hit and after.on_miss != before.on_miss:
                        return None, "graze"
                    silent |= after != before
                else:
                    require(hit is None, "roll without action")
            path.append(after)
        paths.append(path)
    proof, _, v, gate, count = summary
    require(not count.get("bonus"), "borrowed benefit")
    return [proof, digest(paths), v, gate, count], "miss" if silent else "same"


class Passage:
    """Only between station repetitions for the same actor, opening and strategy."""

    def __init__(self, repeat):
        self.repeat = repeat
        self.saved = None
        self.restored = 0

    def play(self, case, job, grid, ob, rep):
        if not self.repeat or rep < 0:
            return r.drive(case, job, grid, ob, rep)
        run = r.trial.day.play.play
        field = run.field
        calls = 0

        def entry(*a, register, method):
            nonlocal calls
            calls += 1
            # The same invocation may be rebuilt to check an alternate continuation.
            if calls > 1:
                return field(*a, register=register, method=method)
            key = (*a, method, ob.build, ob.mode)
            if self.saved is None:
                original = field(*a, register=register, method=method)
                if not original[1] or not original[1].ready:
                    return original
                require(
                    not register[1:] and [e[0] for e in ob.records] == ["trail"],
                    "other arrival",
                )
                # Retain the unmodified hero state before any station actor can spend supplies.
                self.saved = (
                    key,
                    deepcopy(original, {id(a[5]): a[5], id(a[6]): a[6]}),
                    list(register),
                    ob.records[:],
                    ob.paths[ob.mode][:],
                )
                return original
            before, pair, marks, history, actions = self.saved
            require(
                key == before and not ob.records and not register, "different journey"
            )
            register.extend(marks)
            ob.records.extend(history)
            ob.paths[ob.mode].extend(actions)
            self.restored += 1
            return deepcopy(pair, {id(a[5]): a[5], id(a[6]): a[6]})

        with patch.object(run, "field", entry):
            return r.drive(case, job, grid, ob, rep)


def direct(case, job, g, b, rep, mode, passage):
    ob = scene.Monitor(b, mode, (), True)
    raw, values, mark = passage.play(case, job, g, ob, rep)
    result = r.pack(ob, raw, values, mark)[mode]
    return [*result[:4], r.stats(result[4], rep)], ob


def name(i, b, g):
    return f"{i}-{b}-{g}.z"


def restore(file, stamp, identity):
    require(checksum(file) == stamp, "damaged input")
    key, rows = json.loads(zlib.decompress(file.read_bytes()))
    require(
        key == identity and [k for k, *_ in rows] in ([-1, 0], [-1, *range(8)]),
        "foreign parent",
    )
    return {k: rest for k, *rest in rows}


def same_entry(a, b):
    # Cached states use JSON lists. Live trial results are tuples. Keep
    # the values, their order, scalar types and the full arrival witness.
    return encode((a[2][:4], a[3])) == encode((b[2][:4], b[3]))


def run(task):
    i, b, g, method, folder, stamp = task
    start = time.process_time()
    case = c.dex.pilot.draws()[i]
    identity = [i, b, g, case[0], case[1].index(0)]
    mode = "protect" if method == "parent" else "viking"
    job = r.loadouts(case, b)[mode]
    passage = Passage(method in ("resume", "hot", *FAST))
    if WALK:
        WALK.counters.clear()
    file = name(i, b, g)
    by = restore(folder.parent / "parent" / file, stamp, identity) if stamp else {}
    rows = []
    count = Counter()
    source = []
    for rep in [-1, *range(8)]:
        result = None
        if rep in by:
            summary, tape = by[rep]
            result, why = project(b, tape, summary)
            count[why] += 1
        elif stamp:
            count["noEntry"] += 1
        if result is None:
            result, ob = direct(case, job, g, b, rep, mode, passage)
            if method == "parent":
                source.append([rep, result, witness(ob)])
        else:
            count["copied"] += 1
        rows.append([rep, result])
        if rep == 0 and not result[2][3]:
            break
        if rep > 0:
            prior = rows[1][1]
            require(
                same_entry(result, prior),
                "lost station entry",
            )
    count["rows"] = len(rows)
    count["restored"] = passage.restored
    if WALK:
        count.update({"path_" + k: v for k, v in WALK.counters.items()})
    block = encode([identity, source] if method == "parent" else rows)
    (folder / file).write_bytes(zlib.compress(block, 3))
    return (
        i,
        b,
        g,
        digest(rows),
        time.process_time() - start,
        count,
        checksum(folder / file),
    )


def receipt(folder):
    return json.loads((folder / "result.json").read_bytes())


def verify(record, folder, base):
    # This is the only place that reads the independent executions.
    mode = "protect" if record["method"] == "parent" else "viking"
    for i, b, g, got, _, _, stamp in record["rows"]:
        address = name(i, b, g)
        require(checksum(folder / address) == stamp, "changed receipt")
        raw = json.loads(zlib.decompress((base / address).read_bytes()))
        expected = [[rep, view[mode]] for rep, view, _ in raw[2] if mode in view]
        require(digest(expected) == got, ("failed independent replay", i, b, g))


def batch(src, base, out, method, count=572):
    t = time.perf_counter()
    folder = out / method
    c.protect(folder)
    require(
        method in ("parent", "cold", "resume", "hot", "lookup", *FAST)
        and 1 <= count <= 572,
        "unknown method",
    )
    c.decks(src)
    code = version()
    pins = {}
    if method in ("lookup", "hot", *FAST):
        index = receipt(out / "parent")
        require(
            code == index["version"] and index["method"] == "parent", "foreign receipt"
        )
        pins = {(i, b, g): s for i, b, g, *_, s in index["rows"]}
        require(len(pins) == 4 * count, "different trial")
    jobs = [
        (
            i,
            b,
            g,
            method,
            folder,
            pins[i, b, g] if pins and not (method == "hybrid" and b == "str") else None,
        )
        for i in range(count)
        for b in ("dex", "str")
        for g in ("square", "alternating")
    ]
    folder.mkdir(parents=True)
    global WALK
    WALK = (
        walk.Walk(walk.compile_library(), compare=method == "checked")
        if method in ("checked", "routes", "hybrid")
        else None
    )
    initial, maps = c.DATA
    with (
        light_patrol.lean(initial) if method in FAST else nullcontext(initial) as decks,
        WALK.install() if WALK else nullcontext(),
    ):
        c.DATA = decks, maps
        try:
            ready = time.perf_counter() - t
            with c.pool() as workers:
                rows, elapsed = c.measure(workers, run, jobs, method)
        finally:
            c.DATA = initial, maps
    report = {
        "rows": rows,
        "method": method,
        "seconds": elapsed,
        "version": code,
        "setup": ready,
        "wall": time.perf_counter() - t,
        "rankEligible": False,
    }
    verify(report, folder, base)
    (folder / "result.json").write_bytes(encode(report))
    print(
        "verified",
        method,
        len(rows),
        round(elapsed, 3),
        round(report["wall"], 3),
        flush=True,
    )


if __name__ == "__main__":
    batch(*map(Path, sys.argv[1:4]), *sys.argv[4:])
