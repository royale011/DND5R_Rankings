"""Compare confirmed rescue, actual handoff and survival separately through the same day."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

from strength.adventure import stages_report as stages
from strength.adventure import wildfire_report as earlier
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import wildfire_day as trial
else:
    import wildfire_day as trial

PUBLIC = ROOT / "docs/work-notes/wildfire-day-20261225"
TAPE = "handoff.jsonl.xz"
FIELDS = (
    "first",
    "losses",
    "unresolved",
    "arrived",
    "finish",
    "late",
    "lower",
    "upper",
    "selfSafe",
    "friends",
    "saved",
    "dead",
    "open",
    "trip",
    "laterLoss",
    "onSitePending",
)
COMPARE = (
    ("plain", "cauterize"),
    ("plain", "road"),
    ("road", "across"),
    ("plain", "across"),
)


def payments(arm, ledger, receipts, arrived):
    bill = Counter(dict(zip(trial.EVIDENCE, receipts, strict=True)))
    require(
        all(type(v) is int and v >= 0 for v in receipts)
        and bool(bill["arrival"]) == bool(arrived)
        and bill["available"] <= int(bool(arrived))
        and bill["arrival"] >= bill["road"],
        "invalid arrival",
    )
    quota = ledger["duration"] if arm == "across" else 0
    require(
        bill["last"] <= quota
        and (not bill["available"] or bill["arrival"] < quota)
        and (
            not bill["fort"] + bill["area"]
            or bill["available"]
            and bill["last"] > bill["arrival"]
        ),
        "expired spirit",
    )
    for count, bonus in (
        ("medical", "medicalExtra"),
        ("fort", "fortExtra"),
        ("area", "fireExtra"),
    ):
        require(
            bill[count] <= bill[bonus] <= 8 * bill[count]
            and (not bill[count] or bill["last"] > 0),
            "missing roll",
        )
    return bill


def series(root):
    weight = earlier.mix.weights(data(earlier.mix.PUBLIC / "paths.csv.gz"))
    sets = defaultdict(Counter)
    changes = defaultdict(Counter)
    with (
        lzma.open(root / TAPE) as stream,
        lzma.open(earlier.PUBLIC / earlier.TAPE) as proof,
        lzma.open(earlier.old.earlier.PUBLIC / earlier.old.earlier.TAPE) as parent,
        lzma.open(earlier.prior.PUBLIC / earlier.prior.TAPE) as original,
    ):
        token = digest(json.loads(next(original))[0])
        definitions = json.loads(next(parent))
        base = next(i for i, ((k, _), _) in enumerate(definitions) if k[0] == "Druid")
        for j, case in enumerate(earlier.prior.probe.draws()):
            stamp, ix, (s, t, rows) = json.loads(next(stream))
            certificate, i, (seed, slot, initial) = json.loads(next(proof))
            native, other, *_ = json.loads(next(parent))
            require(
                token == certificate == stamp
                and i == ix
                and seed == s == native == case[0]
                and slot == t == case[1].index(0),
                "lost pairing",
            )
            anchors = {q[0][2]: q[2] for q in other if q[0][1] == base}
            seen = {(h, m): (costs, traces) for h, m, costs, _, traces in initial}
            prior = {}
            for entry, (arm, h, grid) in zip(
                rows, product(trial.CASES, range(4), trial.day.MODES), strict=True
            ):
                name, k, g, charges, bill, full = entry
                require([arm, h, grid] == [name, k, g], "reordered arm")
                idx = trial.day.MODES.index(g)
                status = stages.assess(*full[:2], slot)
                if full[1] is not None:
                    stages.contact(full, status, "respond")
                else:
                    require(full[2:] == [None, [], [], []], "unreached mission")
                if arm == "base":
                    require(anchors[h][idx][1] == full[0], "different chassis")
                else:
                    receipts, trace = seen[h, trial.PAIR[arm]]
                    require(
                        trace[idx][3] == full[0] and receipts[idx] == charges,
                        "different first leg",
                    )
                wallet = earlier.wallet(trial.PAIR[arm], charges)
                spend = payments(arm, wallet, bill, status["arrived"])
                for batch in ("all", "ab"[j // 286]):
                    group = sets[g, batch, arm, h]
                    group.update(n=1)
                    group.update({k: status[k] for k in FIELDS})
                    group.update(
                        {
                            k: spend[k]
                            for k in (
                                "available",
                                "medical",
                                "medicalExtra",
                                "fort",
                                "fortExtra",
                                "area",
                                "fireExtra",
                                "over",
                            )
                        }
                    )
                prior[g, arm, h] = status
            for left, right in COMPARE:
                for grid, h in product(trial.day.MODES, range(4)):
                    a = prior[grid, left, h]
                    b = prior[grid, right, h]
                    for key in ("first", "finish", "lower", "dead", "open", "saved"):
                        delta = b[key] - a[key]
                        t = changes[grid, h, left, right]
                        t[key + "Plus"] += max(delta, 0)
                        t[key + "Minus"] += max(-delta, 0)
        require(
            not stream.read(1) and not proof.read(1) and not parent.read(1),
            "extra cases",
        )
    controls = {
        (row["grid"], row["batch"]): row
        for row in data(stages.OUTPUT / "groups.csv")
        if row["arm"] == "respond" and row["index"] == "0"
    }
    hands = [
        dict(grid=g, batch=b, arm=a, hand=h, **values)
        for (g, b, a, h), values in sorted(sets.items())
    ]
    paired = [
        dict(grid=g, left=a, right=z, hand=h, **counts)
        for (g, h, a, z), counts in sorted(changes.items())
    ]
    outcomes = []
    for g, b in sorted(controls):
        ctrl = controls[g, b]
        for arm in trial.CASES:
            cls = "Druid" if arm == "base" else earlier.mix.WILD
            families = weight[cls]
            adopted = sum(m for flag, m in weight["Druid"].values() if flag)
            for setting in ("original", "common"):
                totals = Counter()
                for h, (group, share) in families.items():
                    if setting == "common":
                        subtotal = sum(m for u, m in families.values() if u == group)
                        share = share * (adopted if group else 1 - adopted) / subtotal
                    z = sets[g, b, arm, h]
                    for k, v in z.items():
                        totals[k] += v * share
                n = int(ctrl["n"])
                require(
                    totals["n"] == n
                    and totals["first"] + totals["losses"] + totals["unresolved"]
                    == 3 * n
                    and totals["saved"] + totals["dead"] + totals["open"] == 4 * n
                    and totals["lower"] == totals["first"] + 9 * totals["finish"],
                    "mixed score",
                )
                totals.update(
                    versusRef12=totals["lower"] - int(ctrl["lower"]),
                    minimum12=totals["lower"] - int(ctrl["upper"]),
                    maximum12=totals["upper"] - int(ctrl["lower"]),
                )
                outcomes.append(
                    dict(
                        grid=g,
                        batch=b,
                        arm=arm,
                        share=setting,
                        **{k: str(v) for k, v in totals.items()},
                        rankEligible=False,
                    )
                )
    return {"hands": hands, "transitions": paired, "outcomes": outcomes}


def meta(out):
    return {
        "schema": "timed-recovery-1",
        "ranking": False,
        "share": "1/4",
        "sources": [
            sha((x / "evidence.json").read_bytes())
            for x in (earlier.PUBLIC, earlier.mix.PUBLIC, stages.OUTPUT)
        ],
        "programs": {
            p.name: sha(p.read_bytes())
            for p in map(
                Path,
                (
                    __file__,
                    trial.__file__,
                    trial.march.__file__,
                    trial.day.__file__,
                    trial.fire.__file__,
                ),
            )
        },
        "raw": sha((out / TAPE).read_bytes()),
    }


def publish(src, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=3) as f:
        for j in range(572):
            f.write((src / f"{j}.json").read_bytes() + b"\n")
    info = meta(out)
    info["files"] = [save(out, k, v) for k, v in series(out).items()]
    (out / "evidence.json").write_bytes(encode(info) + b"\n")


def verify(root=PUBLIC):
    info = json.loads((root / "evidence.json").read_bytes())
    files = info.pop("files")
    require(info == meta(root), "changed setup")
    results = series(root)
    for (k, rows), (f, n, pin) in zip(results.items(), files, strict=True):
        require(
            f.split(".")[0] == k
            and n == len(rows)
            and pin == sha((root / f).read_bytes())
            and data(root / f) == [{u: str(v) for u, v in x.items()} for x in rows],
            "check " + k,
        )
    return sum(x["n"] for x in results["hands"] if x["batch"] == "all")


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
