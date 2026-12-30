"""One held-out, already published combat. No cross-party or cross-grid state reuse."""

import copy
import hashlib
import json
import os
import sys
import time
from collections import Counter, defaultdict
from itertools import product
from multiprocessing import get_context
from pathlib import Path
from typing import ClassVar

import vault

from strength.adventure import pangil_exit as play
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.physical_workers import physical_cpus
from strength.storage import ROOT, checksum

Fight = play.clash
Stream = Fight.Stream
ARMS = play.ARMS
PANEL = (
    "wall",
    "split",
    "wallPause",
    "wallDirect",
    "early",
    "revive",
    "watch",
    "revivePause",
    "reviveDirect",
    "stand",
)
ROLES = ("none", *play.SOURCE.TEAM)
GRIDS = Fight.grid.MODES


def preflight():
    Fight.build()
    play.build()
    require(
        checksum(play.PUBLIC / "evidence.json") == EXIT
        and checksum(Fight.PUBLIC / "evidence.json") == FIGHT
        and checksum(Path(sys.modules[Stream.__module__].__file__)) == DRAW,
        "unreviewed policy or random stream",
    )
    require(
        set(PANEL) == set(play.CASES)
        and len(play.SOURCE.SEEDS) == len(set(play.SOURCE.SEEDS)) == 1024
        and GRIDS == ("square", "alternating"),
        "wrong panel",
    )
    for mode in GRIDS:
        for amount in (3, 5):
            Fight.dome(mode, amount)
        Fight.audit(mode, "test", play.SOURCE.move(mode))
    play.SOURCE.veteran("XMM")


class SameRoll(Stream):
    """Per seed, limited to one worker. Never share a mutable RNG or a player's observations."""

    memo: ClassVar[dict] = {}

    def number(self, key, faces):
        addr = self.seed, key, faces
        if addr not in self.memo:
            self.memo[addr] = super().number(key, faces)
        return self.memo[addr]


# If the paid trigger never fired, the less permissive branch can use the
# same actual transitions. Keep the candidate's own parameters in its copy.
def trials(grid, seed, role, reduce):
    found = {}
    for case in PANEL:
        origin = None
        if reduce:
            possible = {
                "split": "wall",
                "revive": "wall",
                "revivePause": "wallPause",
                "reviveDirect": "wallDirect",
            }.get(case)
            if possible and not found[possible][0].counter["walls"]:
                origin = possible
            elif (
                case == "revive"
                and found["early"][0].counter["healDragon"]
                == found["early"][0].counter["raiseDragon"]
            ):
                origin = "early"
            elif case == "watch" and not found["revive"][0].counter["healDragon"]:
                origin = "revive"
        if origin:
            old, stop = found[origin]
            state = copy.copy(old)
            setup = Fight.SCENES[case]
            state.covered = setup[10] if len(setup) > 10 else 0
            state.intervene = setup[9]
        else:
            state, stop = play.trace(grid, seed, role, case)
        found[case] = state, stop
        yield case, state, stop, origin


def option_key(first, option):
    # A truce alone does not protect a dying dragon. In particular it could
    # revive during a turn while allies are still swallowed.
    if play.cleared(first.boss) and (
        first.truce or first.stance.warning and first.stance.hold == "hold"
    ):
        return "cease"
    if option == "release" and not first.swallowed:
        option = "appeal"
    if option == "appeal" and not first.asked:
        option = "sky"
    return option


def exits(state, reduce):
    rows = {}
    shared = 0
    for name in ARMS:
        key = option_key(state, name) if reduce else name
        if key not in rows:
            rows[key] = play.continue_turn(state, key)
        else:
            shared += 1
        rows[name] = rows[key]
    return [rows[n] for n in ARMS], shared


def body(state):
    values = vars(state).copy()
    values["draw"] = state.draw.seed.hex()
    values["stance"] = vars(state.stance)
    values["team"] = [vars(state.team[i]) for i in range(4)]
    values["boss"] = vars(state.boss)
    for k in ("targets", "spent", "swallowed"):
        values[k] = sorted(values[k])
    return encode(values)


def walk(seed, grid, role, kind):
    acc = []
    counts = Counter()
    for case, state, stop, origin in trials(grid, seed, role, kind == "group"):
        if origin:
            counts[origin + "->" + case] += 1
        if stop["cleared"]:
            follow, reused = exits(state, kind == "group")
            counts["resolved"] += 1
            counts["sameExit"] += reused
        else:
            follow = []
        acc.append((case, stop, follow))
    return acc, counts


def prove(seed, grid, role):
    raw = [
        (case, body(s), encode(r), encode(exits(s, False)[0]) if r["cleared"] else None)
        for case, s, r, _ in trials(grid, seed, role, False)
    ]
    out = hashlib.sha256()
    try:
        Fight.Stream = SameRoll
        for ref, (case, state, stop, origin) in zip(
            raw, trials(grid, seed, role, True), strict=True
        ):
            current = (
                case,
                body(state),
                encode(stop),
                encode(exits(state, True)[0]) if stop["cleared"] else None,
            )
            require(
                ref == current, (seed, grid, role, case, origin, "state, contact or flight changed")
            )
            out.update(current[1])
    finally:
        Fight.Stream = Stream
    return out.digest()


def compact(records):
    # Only names repeat here. Column order is carried by each block,
    # including for the post-combat results, of which there may be none.
    a = list(records[0][4])
    b = list(next(q[5][0] for q in records if q[5]))

    def words(row, fields):
        require(len(row) == len(fields), "unexpected field")
        return [row[k] for k in fields]

    encoded = encode(
        [a, b, [[*r[:4], words(r[4], a), [words(s, b) for s in r[5]]] for r in records]]
    )
    payload = vault.codec(encoded, 9)
    f, g, tables = json.loads(vault.unpack(payload, len(encoded)))
    decoded = [
        [*r[:4], dict(zip(f, r[4], strict=True)), [dict(zip(g, s, strict=True)) for s in r[5]]]
        for r in tables
    ]
    source = encode(records)
    require(encode(decoded) == source, "storage drift")
    baseline = vault.codec(source, 9)
    require(vault.unpack(baseline, len(source)) == source, "codec drift")
    return [len(records), len(source), len(baseline), len(payload), vault.sha(source)]


EXIT = "1667fa68f7baffad4f847f2d3afd753b0f4307286e711559c1c1f873295ceb7f"
FIGHT = "860b7941d05efec1f84be5038b03b87fa5d98ce9c4e79234b57dd371852f7926"
DRAW = "b048fc197afd520bf611dd26e4053803378dd8f0a671b320af1d79eed8c6034c"


def lane(job):
    cpu, first, kind = job
    os.sched_setaffinity(0, {cpu})
    require(os.sched_getaffinity(0) == {cpu}, "one physical core")
    begin = time.perf_counter()
    audit = hashlib.sha256()
    counts = Counter()
    marks = []
    resident = []
    compare = kind == "check"
    archive = []
    book = defaultdict(Counter)
    arms = defaultdict(Counter)
    try:
        if not compare:
            Fight.Stream = SameRoll if kind != "baseline" else Stream
        for pos in range(first, first + 64):
            seed = play.SOURCE.SEEDS[pos]
            SameRoll.memo.clear()
            for grid, role in product(GRIDS, ROLES):
                if compare:
                    audit.update(prove(seed, grid, role))
                    continue
                results, c = walk(seed, grid, role, kind)
                counts.update(c)
                # No encoded digest or archive cost is charged to only one arm.
                for case, contact, follow in results:
                    resident.append([seed, grid, role, case, contact, follow])
            if not compare and (pos + 1) % 8 == 0:
                marks.append(digest(resident))
                if kind == "save":
                    archive.append(compact(resident))
                    for _, g, r, k, z, continued in resident:
                        book[g, k, r, pos // 512].update(z)
                        if continued:
                            for option, v in zip(ARMS, continued, strict=True):
                                arms[g, k, r, pos // 512, option].update(v)
                resident.clear()
    finally:
        SameRoll.memo.clear()
        Fight.Stream = Stream
    require(not resident, "partial block")
    return (
        first,
        dict(counts),
        marks,
        audit.hexdigest(),
        archive,
        book,
        arms,
        round(time.perf_counter() - begin, 6),
    )


def signed(rows):
    contact = defaultdict(Counter)
    later = defaultdict(Counter)
    for _, _, _, _, _, book, arms, _ in rows:
        for key, v in book.items():
            contact[key].update(v)
        for key, v in arms.items():
            later[key].update(v)
    initial = play.data(Fight.PUBLIC / "contact.csv")
    terminal = play.data(play.PUBLIC / "flight.csv")
    for row in initial:
        if row["plan"] not in PANEL:
            continue
        key = row["mode"], row["plan"], row["replaced"]
        batch = int(row["batch"])
        z = contact[key + (batch,)] if batch < 2 else contact[key + (0,)] + contact[key + (1,)]
        require(
            all(
                int(value) == z[name]
                for name, value in row.items()
                if name not in ("mode", "plan", "batch", "replaced", "rankEligible")
            )
            and set(z) <= set(row),
            "contact reference changed",
        )
    for row in terminal:
        key = row["mode"], row["case"], row["replaced"]
        batch = int(row["batch"])
        policy = row["policy"]
        z = Counter()
        for b in (batch,) if batch < 2 else (0, 1):
            z.update(later[key + (b, policy)])
        fields = set(row) - {
            "mode",
            "case",
            "policy",
            "batch",
            "replaced",
            "n",
            "cleared",
            "settled",
            "dead",
            "unknown",
            "rankEligible",
        }
        require(all(int(row[k]) == z[k] for k in fields) and set(z) <= fields, "continuation drift")
        require(
            int(row["settled"]) == z["safe"] + z["transport"] + z["flew"]
            and int(row["cleared"]) == int(row["settled"]) + z["lostAfter"] + z["openAfter"],
            "unsettled exit",
        )
    require(len(contact) == 200 and len(terminal) == 1800, "condition dropped")


def run(out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "fresh outside output",
    )
    preflight()
    cpus = physical_cpus()
    require(len(cpus) == 16, "full host")
    out.mkdir()
    table = {}
    with get_context("fork").Pool(16) as pool:
        for kind in ("check", "save", "baseline", "memo", "group", "group", "memo", "baseline"):
            begin = time.perf_counter()
            rows = pool.map(lane, [(cpu, 64 * i, kind) for i, cpu in enumerate(cpus)], chunksize=1)
            elapsed = round(time.perf_counter() - begin, 5)
            require([r[0] for r in rows] == list(range(0, 1024, 64)), "lost chunk")
            counts = Counter()
            for r in rows:
                counts.update(r[1])
            print(kind, elapsed, counts, flush=True)
            if kind == "check":
                table.update(
                    states=[r[3] for r in rows],
                    rankEligible=False,
                    source=[EXIT, FIGHT, DRAW],
                    runs=[],
                )
            elif kind == "save":
                signed(rows)
                blocks = [record for r in rows for record in r[4]]
                table["storage"] = blocks
                table["proof"] = digest([r[-1] for r in blocks])
            else:
                proof = digest([p for r in rows for p in r[2]])
                require(proof == table["proof"], "individual state or arm changed")
                table["runs"].append([kind, elapsed, counts, proof])
            (out / "conditions.json").write_bytes(encode(table))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
