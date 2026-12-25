"""Pay for either weapon in the militia assignment and retain all starting parties."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

from strength.adventure import paired_loadouts as earlier
from strength.adventure import point_measurement
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import gunner_day as action
else:
    import gunner_day as action

PUBLIC = ROOT / "docs/work-notes/gunner-day-20261226"
TAPE = "visits.jsonl.xz"
STEPS = (1, 2, 4, 8)
day = action.trial.day


def validate(body, seat, extension):
    raw, first, checkpoint, post = body
    proof = day.assess(*raw[:2], seat)
    require(
        proof["arrived"] == bool(extension) == bool(checkpoint) == bool(post)
        and bool(proof["finish"]) == bool(raw[3])
        and len(extension) in (0, action.N),
        "unseen passage",
    )
    start = dict(zip(action.book.FIELDS, first, strict=True))
    require(start["fired"] + start["left"] == start["start"] == 50, "unpriced pistol")
    if not extension:
        return proof, [proof] * action.N
    out = []
    for j, (pin, record, ids, signature, wait, clock, costs) in enumerate(extension):
        used = dict(zip(action.book.FIELDS, costs, strict=True))
        require(
            pin == extension[0][0]
            and len(pin) == 64
            and clock[0] == raw[-1][0]
            and (j or [*raw[1:], post] == extension[0][1:])
            and used["start"] == start["left"]
            and used["saved"] + start["saved"] <= 1
            and used["left"] + used["fired"] == used["start"],
            "changed supply",
        )
        result = day.assess(raw[0], record, seat)
        require(
            result["arrived"] and bool(result["finish"]) == bool(signature),
            "unwitnessed handoff",
        )
        out.append(result)
    return proof, out


def compute(folder):
    total = defaultdict(Counter)
    paired = defaultdict(Counter)
    with (
        lzma.open(earlier.PUBLIC / earlier.TAPE) as before,
        lzma.open(folder / TAPE) as f,
    ):
        next(before)
        for j, (seed, arrangement, _) in enumerate(action.trial.pilot.draws()):
            _, (a, t, refs) = json.loads(next(before))
            tag, who, results = json.loads(next(f))
            require(
                tag == a == seed and who == t == arrangement.index(0), "wrong people"
            )
            check = {ix: arms for ix, h, arms in refs if h == 0}
            groups = {}
            for (_, way), (ix, options) in zip(action.PLANS, results, strict=True):
                require(
                    way == "knife"
                    and ix == 8
                    or way in ("fire", "trained")
                    and ix == 2,
                    "different actor",
                )
                for i, ((g, p), (entry, extension)) in enumerate(
                    zip(point_measurement.OPTIONS, options, strict=True)
                ):
                    if way != "fire":
                        require(entry == check[ix][i // 2][i % 2][0], "updated past")
                    first, series = validate(entry, who, extension)
                    for n in STEPS:
                        record = Counter(
                            n=1, first=first["first"], entered=first["arrived"]
                        )
                        for u in series[:n]:
                            record.update(
                                finish=u["finish"],
                                selfSafe=u["selfSafe"],
                                others=u["friends"],
                                dead=u["dead"],
                                open=u["open"],
                                trials=u["arrived"],
                            )
                        record["score12"] = record["first"] * n + 9 * record["finish"]
                        groups[g, p, way, n] = record
                        for b in ("all", "a" if j < 286 else "b"):
                            total[g, p, way, b, n].update(record)
            for g, p, n in product(earlier.RULERS, action.trial.VIEWS, STEPS):
                for key, left, right in (
                    ("training", "trained", "fire"),
                    ("weapon", "fire", "knife"),
                ):
                    newer = groups[g, p, left, n]
                    old = groups[g, p, right, n]
                    x = paired[g, p, key, n]
                    v = newer["score12"] - old["score12"]
                    x.update(
                        n=1,
                        first=newer["first"] - old["first"],
                        delivered=newer["finish"] - old["finish"],
                        change12=v,
                        events=int(bool(v)),
                        best=max(0, v),
                        worst=max(0, -v),
                    )
        require(not f.read(1) and not before.read(1), "extra cases")
    table = []
    for (g, p, w, b, n), v in sorted(total.items()):
        require(
            v["n"] == (572 if b == "all" else 286)
            and v["trials"] == v["entered"] * n
            and v["dead"] + v["open"] + v["selfSafe"] + v["others"] == 4 * n * v["n"],
            "miscounted",
        )
        table.append(
            dict(
                grid=g,
                pace=p,
                choice=w,
                batch=b,
                repeat=n,
                **v,
                scale=12 * n * v["n"],
                rankEligible=False,
            )
        )
    effects = []
    for (g, p, k, n), x in sorted(paired.items()):
        require(
            x["n"] == 572
            and x["change12"]
            == x["first"] * n + 9 * x["delivered"]
            == x["best"] - x["worst"],
            "unmatched effect",
        )
        effects.append(
            dict(
                grid=g,
                pace=p,
                effect=k,
                repeat=n,
                **x,
                scale=12 * n * x["n"],
                rankEligible=False,
            )
        )
    return {"arms": table, "switches": effects}


def meta(out):
    return {
        "rankEligible": False,
        "programs": action.version(),
        "prior": sha((earlier.PUBLIC / "evidence.json").read_bytes()),
        "archive": sha((out / TAPE).read_bytes()),
        "validator": sha(Path(__file__).read_bytes()),
    }


def publish(src, out):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and (src / "inputs.txt").read_bytes() == encode(action.version()),
        "wrong programme",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for j in range(572):
            f.write((src / f"{j}.json").read_bytes() + b"\n")
    items = compute(out)
    (out / "evidence.json").write_bytes(
        encode(meta(out) | {"tables": [save(out, k, v) for k, v in items.items()]})
        + b"\n"
    )


def verify(out=PUBLIC):
    state = json.loads((out / "evidence.json").read_bytes())
    tables = state.pop("tables")
    require(encode(state) == encode(meta(out)), "source mismatch")
    for (k, v), (name, n, pin) in zip(compute(out).items(), tables, strict=True):
        require(
            name == k + ".csv"
            and len(v) == n
            and sha((out / name).read_bytes()) == pin
            and data(out / name) == [{s: str(q) for s, q in z.items()} for z in v],
            "changed ending",
        )
    return sum(z[1] for z in tables)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
