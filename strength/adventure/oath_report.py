"""The oath is the intervention. Distinguish two assignments that change later exposure."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure import stages_report as stages
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import oath_road as study
else:
    import oath_road as study

read = study.road
PUBLIC = ROOT / "docs/work-notes/spellguard-20261225"
TAPE = "reaction.jsonl.xz"
PAIRS = (
    ("base", "paired"),
    ("paired", "matched"),
    ("matched", "neither"),
    ("matched", "stow"),
    ("native", "stow"),
    ("neither", "shield"),
    ("neither", "counter"),
    ("shield", "stow"),
    ("counter", "stow"),
    ("leave", "sword"),
    ("sword", "stow"),
)
TRACK = (
    "first",
    "losses",
    "unresolved",
    "arrived",
    "finish",
    "lower",
    "upper",
    "saved",
    "dead",
    "selfSafe",
    "friends",
    "open",
    "laterLoss",
)


def gate(stamp):
    return "fort" if stamp["arrived"] else "trip" if stamp["trip"] else "trail"


def check(mode, t):
    require(
        len(t) == len(study.COLUMNS) and all(type(v) is int and v >= 0 for v in t),
        "bad cost",
    )
    c = Counter(dict(zip(study.COLUMNS, t, strict=True)))
    require(
        c["stopped"] <= c["reaction"] <= c["shield"]
        and c["recovered"] <= c["lost"]
        and c["throw"] <= 6
        and c["sheathe"] + c["interact"] + c["lost"]
        <= c["draw"] + int(mode in ("sword", "leave"))
        and c["recovered"] <= c["draw"],
        "unfunded action",
    )
    if mode in ("base", "paired", "neither", "matched", "counter"):
        require(not c["shield"], "extra Shield")
    if mode in ("base", "paired", "neither", "matched", "shield"):
        require(not c["counter"], "extra Counterspell")
    if mode == "leave":
        require(not c["recovered"], "unpaid pickup")
    return c


def evidence(raw, slot, events):
    status = raw[0]
    outcome = stages.assess(*raw[:2], slot)
    if raw[1] is not None:
        stages.contact(raw, outcome, "respond")
    else:
        require(raw[2:] == [None, [], [], []], "unreached fort")
    credit = read.gate.admit(
        "same-opening", status, events, bool(outcome["finish"]), raw[2]
    )
    require(
        credit["first"] == outcome["first"]
        and credit["stationDeath"] == outcome["laterLoss"],
        "unmatched patrol",
    )
    return outcome


def load(folder):
    groups = defaultdict(Counter)
    flows = defaultdict(Counter)
    details = []
    with lzma.open(read.PUBLIC / read.TAPE) as original, lzma.open(folder / TAPE) as f:
        stock, cards, crew, _ = json.loads(next(original))
        deck, _mass = read.unpack(stock, cards, crew)
        indices = {a[0][0]: j for j, a in enumerate(deck)}
        pid, sid = indices["Paladin"], indices[study.KEY]
        wm, ws = ([x[1] for x in deck[i][1]] for i in (pid, sid))
        require(
            len(set(wm)) == len(wm) == 3 and sorted(wm) == sorted(ws),
            "different growth weights",
        )
        for j, t in enumerate(read.probe.draws()):
            seed, slot, b, s, v, items = json.loads(next(f))
            ref, rows, *_ = json.loads(next(original))
            earlier = {
                row[0][1]: row
                for row in rows
                if row[0][-1] == "base" and row[0][1] in (pid, sid)
            }
            require(
                seed == ref == t[0]
                and slot == t[1].index(0)
                and b == earlier[pid][0][2]
                and s == earlier[sid][0][2]
                and v == wm.index(ws[s]),
                "wrong hand",
            )
            results = {}
            for (mode, notes, record, post), name in zip(
                items, study.MODES, strict=True
            ):
                require(mode == name, "assigned after the event")
                for index, (g, c, segment, tail) in enumerate(
                    zip(read.GRIDS, notes, record, post, strict=True)
                ):
                    ruler, opening, footprint, status, events, n = segment
                    require(
                        ruler == g and opening == [21, 30, []] and len(footprint) == 64,
                        "unpaired inputs",
                    )
                    if mode in ("base", "native"):
                        require(
                            [opening, status, events, n]
                            == earlier[pid if mode == "base" else sid][2][index],
                            "lost baseline",
                        )
                    spent = check(mode, c)
                    obs = evidence([status, *tail], slot, events)
                    require(n == obs["first"], "rescue changed")
                    results[mode, g] = (obs, segment, tail)
                    details.append(
                        dict(
                            seed=seed,
                            slot=slot,
                            grid=g,
                            arm=mode,
                            hand=s,
                            old=b,
                            paired=v,
                            route=gate(obs),
                            **{k: obs[k] for k in TRACK},
                            **spent,
                        )
                    )
                    for batch in ("all", "ab"[j // 286]):
                        grp = groups[g, batch, mode]
                        grp.update(n=1, mispaired=int(b != v))
                        grp.update({k: obs[k] for k in TRACK})
                        grp.update(spent)
            for g in read.GRIDS:
                for left, right in PAIRS:
                    a, road_a, tail_a = results[left, g]
                    z, road_z, tail_z = results[right, g]
                    if left == "matched" and right == "neither":
                        require(
                            road_a == road_z,
                            "unexplained road gain with both spells off",
                        )
                    for tag in ("all", gate(a) + "-" + gate(z)):
                        q = flows[g, left, right, tag]
                        q.update(
                            n=1,
                            changedFirstLeg=int(road_a != road_z),
                            changedSecond=int(tail_a != tail_z),
                        )
                        for k in TRACK:
                            d = z[k] - a[k]
                            q[k + "Plus"] += max(0, d)
                            q[k + "Minus"] += max(0, -d)
        require(not f.read(1), "extra results")
    reference = {
        (x["grid"], x["batch"]): x
        for x in data(stages.OUTPUT / "groups.csv")
        if x["arm"] == "respond" and x["index"] == "0"
    }
    summary = []
    for (g, batch, mode), q in sorted(groups.items()):
        ref = reference[g, batch]
        require(
            q["n"] == int(ref["n"])
            and q["lower"] == q["first"] + 9 * q["finish"]
            and q["first"] + q["losses"] + q["unresolved"] == q["n"] * 3
            and q["saved"] + q["dead"] + q["open"] == q["n"] * 4,
            "partial outcomes",
        )
        summary.append(
            dict(
                grid=g,
                batch=batch,
                arm=mode,
                **q,
                delta12=q["lower"] - int(ref["lower"]),
                low12=q["lower"] - int(ref["upper"]),
                high12=q["upper"] - int(ref["lower"]),
                rankEligible=False,
            )
        )
    return {
        "trials": details,
        "groups": summary,
        "pairs": [
            dict(grid=g, left=l, right=h, path=tag, **value)
            for (g, l, h, tag), value in sorted(flows.items())
        ],
    }


def manifest(folder):
    return {
        "schema": "spellguard-hands-v1",
        "rules": study.sources(),
        "rankEligible": False,
        "parents": [
            sha((p / "evidence.json").read_bytes())
            for p in (stages.OUTPUT, read.PUBLIC)
        ],
        "programs": {
            p.name: sha(p.read_bytes())
            for p in map(
                Path,
                (
                    __file__,
                    study.__file__,
                    study.fort_units.__file__,
                    read.__file__,
                    stages.__file__,
                ),
            )
        },
        "activation": digest(study.MODES),
        "trace": sha((folder / TAPE).read_bytes()),
    }


def publish(source, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=3) as f:
        for j in range(572):
            f.write((source / f"{j}.json").read_bytes() + b"\n")
    report = manifest(out)
    report["files"] = [
        save(out, name, rows, compress=name == "trials")
        for name, rows in load(out).items()
    ]
    (out / "evidence.json").write_bytes(encode(report) + b"\n")


def verify(folder=PUBLIC):
    report = json.loads((folder / "evidence.json").read_bytes())
    labels = report.pop("files")
    require(report == manifest(folder), "different behavior or input")
    tables = load(folder)
    for (k, v), (f, n, check) in zip(tables.items(), labels, strict=True):
        require(
            f.split(".")[0] == k
            and len(v) == n
            and sha((folder / f).read_bytes()) == check
            and [{s: str(r) for s, r in x.items()} for x in v] == data(folder / f),
            "check " + k,
        )
    return len(tables["trials"])


if __name__ == "__main__":
    a = list(map(Path, sys.argv[1:]))
    if len(a) == 2:
        publish(*a)
    else:
        print(verify(*a))
