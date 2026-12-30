"""Recheck each native movement, failure, return and second physical delivery."""

import gzip
import json
import sys
from collections import Counter, defaultdict
from math import dist
from pathlib import Path

from strength.adventure import pantry_report as baseline
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode, verify_bundle

if __package__:
    from . import coffer_view as bars
    from . import crossing_turn as sprint
else:
    import coffer_view as bars
    import crossing_turn as sprint

PUBLIC = ROOT / "docs/work-notes/foyer-20261226"
TAPE = "traces.json.gz"
SCRIPT = "f8ba3861d5b2e0f7a7a6f1688b374c4f2c4c5b904318df43ad7275b2d0e27f91"
RUSH = "9171054d68aff40e8ba5e86961c47b3593dbbf237ca4f445fce223ec0aa829dc"
PIVOT = "b7ab459029c18582d9cf21526d6723395110eda97c77277a81b12212f456df43"
DASH = "cdc060a9b900084fb55e6c73860bc1b036bfc692126d390635d03d0d80c898e5"
PLANS = (*sprint.prior.OPTIONS, "dash")
CHECKS = {
    "search": "no door seen",
    "workers": "watched passage",
    "risk": "risk at the bars",
    "decline": "no search here",
}
GATE = [-15, 0, 0]
PASSAGE = [-135, 215, -30]
EDGE = [-135, 255, -30]
CORNER = [-117, 255, -30]


def verify_movement(trace):
    last = {}
    fees = Counter()
    paid = {
        (e["at"], e["id"]): e
        for e in trace["trail"]
        if e["action"] == "cross the east edge"
    }
    legs = defaultdict(list)
    for at, name, here, there, distance, cost, remaining, _gate in trace["travel"]:
        ix = (at, name)
        budget = 60 if ix in paid else 30
        require(
            last.get(name, here) == here
            and 0 < distance <= cost + 1e-6
            and cost <= remaining + 1e-6
            and remaining + fees[ix] <= budget + 1e-6
            and abs(dist(here, there) - distance) < 1e-6,
            "walk or action budget",
        )
        last[name] = there
        fees[ix] += cost
        legs[ix].append(there)
    for ix, ev in paid.items():
        dest = ev["finish"]
        require(
            ev["channel"] == "main"
            and ev["base"] == ev["extra"] == 30
            and fees[ix] == 58
            and legs[ix] == [EDGE, dest]
            and ev["active"]
            and (ev["start"], dest) in ((PASSAGE, CORNER), (CORNER, PASSAGE)),
            "unfunded movement",
        )
    return len(paid)


def analyze(v, old, arm, archived):
    spec = v["spec"]["q"]
    seed = spec["seed"]
    route = spec["scenario"]["variant"]
    log = v["examination"]
    trail = log["trail"]
    report = v["report"]
    require(
        v["rankEligible"] is False
        and all(
            old[k] == v[k]
            for k in ("spec", "message", "moves", "walks", "prefix", "mark", "medical")
        )
        and report["forces"] == old["report"]["forces"]
        and report["at"] <= 14430
        and max(log["time"].values()) < 3600,
        "different past or missed check",
    )
    baseline.audit.camp(v)
    delivered = baseline.audit.transfer(v)
    charge = verify_movement(log)
    halt = sum(int(t["halted"]) for t in report["forces"])
    require(
        halt == 2
        and ((arm == "dash" and charge == 4) or (arm != "dash" and not charge)),
        "wrong objective",
    )
    turn = [t for t in trail if t["action"] == "change course"]
    points = Counter()
    attempts = []
    reasons = []
    physical = 0
    for e in trail:
        action = e["action"]
        if e.get("channel") == "main":
            points[e["at"], e["id"]] += 1
        if action in ("check stonework", "Search wall"):
            key = e.get("key", "d33-secret")
            floor = 1 if arm == "search" else 10
            face = baseline.audit.face(seed, "rogue", e["at"])
            require(
                e["id"] == "rogue"
                and e["dc"] == 20
                and e["floor"] == floor
                and e["skill"] == "Perception"
                and e["modifier"] == 10
                and not e["exhaustion"]
                and e["channel"] == "main"
                and e["faces"] == [face]
                and e["total"] == max(face, floor) + 10
                and e["passed"] == (e["total"] >= 20),
                "wrong search",
            )
            attempts.append((key, e["at"], face, e["passed"]))
        elif action == "end-search":
            reasons.append(e["why"])
        elif action == "open-door":
            require(
                e["channel"] == "main"
                and e["reach"] <= 5 + 1e-6
                and e["dc"] == 10
                and e["faces"] == [baseline.audit.face(seed, e["id"], e["at"])]
                and e["total"] == e["face"] + e["modifier"]
                and e["passed"] == (e["total"] >= e["dc"]),
                "unpaid gate",
            )
            if e["door"].startswith("d3"):
                require(
                    any(
                        k == e["door"] and yes and at < e["at"]
                        for k, at, _, yes in attempts
                    ),
                    "undiscovered door",
                )
        elif action in ("Hide", "Search floor", "Study barrel image"):
            baseline.audit.confirm_check(seed, e, e["id"])
        elif action == "false vault":
            require(
                not e["approachChests"] and e["point"] == PASSAGE,
                "unexpected diversion",
            )
            physical += 1
    require(
        all(x == 1 for x in points.values())
        and len(attempts) == len({k for k, *_ in attempts}),
        "duplicate action or secret door",
    )
    if arm in ("search", "undisturbed"):
        before = archived[("roll" if arm == "search" else "west") + f"-{seed}-{route}"]
        recorded = [
            (t.get("key", "d33-secret"), t["at"], t["face"], t["passed"])
            for t in before["examination"]["trail"]
            if t["action"] in ("check stonework", "Search wall")
        ]
        require(attempts[: len(recorded)] == recorded, "replaced earlier dice")
        if not turn:
            require(report == before["report"], "changed ordinary crossing")
    expected = int(arm in CHECKS and CHECKS[arm] in reasons)
    require(len(turn) == expected, "one visible decision at most")
    if turn:
        x = turn[0]
        at = x["at"]
        require(
            x["reason"] == CHECKS[arm]
            and x["id"] == "rogue"
            and x["atGate"] == GATE
            and x["channel"] == "main"
            and x["health"] > 0,
            "imagined reason",
        )
        back = [t for t in log["travel"] if t[1] == "rogue" and t[0] < at]
        later = [t for t in log["travel"] if t[1] == "rogue" and t[0] > at]
        require(
            back[-1][3] == GATE == later[0][2]
            and at - back[-1][0] == 6
            and [-30, 210, 0] in [s[3] for s in later]
            and not any(t[3] == PASSAGE for t in log["travel"])
            and attempts[-1][0] == "d33-secret"
            and attempts[-1][1] > at,
            "skipped physical return",
        )
    if arm == "alarm":
        require(
            report["stop"] == "implementation-gap"
            and not delivered
            and report["gaps"]
            and trail[-1]["action"] == "listen at service"
            and trail[-1]["warning"],
            "borrowed opportunity after warning",
        )
    else:
        require(
            not report["gaps"]
            and report["stop"]
            == ("local-chain-complete" if delivered else "empty-handed-at-camp"),
            "unobserved continuation",
        )
    if delivered:
        require(
            attempts[-1][0] == "d33-secret"
            and attempts[-1][-1]
            and any(
                t["action"] == "open-door" and t["door"] == "d33-secret" and t["passed"]
                for t in trail
            ),
            "unearned location",
        )
        contact = baseline.custody(log)
        if not turn:
            require(physical == 2, "missing false vault")
    else:
        require(not report["changes"], "missing stone")
        contact = 0
    return {
        "seed": seed,
        "route": route,
        "plan": arm,
        "first": reasons[0] if reasons else "",
        "doors": "/".join(s[0] for s in attempts),
        "dice": " ".join(str(s[2]) for s in attempts),
        "gate": turn[0]["at"] if turn else 0,
        "change": len(turn),
        "dash": charge,
        "falseHoard": physical,
        "lower": log["time"]["lower"],
        "upper": log["time"]["upper"],
        "received": report["receipt"]["at"] if delivered else 0,
        "contact": contact,
        "delivered": int(delivered),
        "confirmed": 45 * halt + 10 * int(delivered),
        "end": report["stop"],
        "rankEligible": False,
    }


def outcomes(folder):
    with gzip.open(folder / TAPE, "rt") as f:
        rows = json.load(f)
    with gzip.open(baseline.OUT / baseline.TAPE, "rt") as f:
        witness = json.load(f)
    original = baseline.original()
    records = []
    paths = {}
    totals = defaultdict(Counter)
    for (seed, route), past in sorted(original.items()):
        for arm in PLANS:
            v = rows.pop(f"{arm}-{seed}-{route}")
            if arm in ("undisturbed", "dash"):
                paths[arm, seed, route] = v["examination"]["travel"]
            x = analyze(v, past, arm, witness)
            require((x["seed"], x["route"]) == (seed, route), "swapped opening")
            records.append(x)
            totals[route, arm].update(
                n=1,
                changes=x["change"],
                hand=x["delivered"],
                points=x["confirmed"],
                probing=x["contact"],
                after=x["delivered"] * x["change"],
                beforeIssue=int(x["first"] == "no door seen"),
            )
    require(not rows and len(records) == 112, "wrong comparison")
    for arm in PLANS:
        for a, b in zip(
            (s for s in records if s["route"] == "default" and s["plan"] == arm),
            (s for s in records if s["route"] == "split" and s["plan"] == arm),
            strict=True,
        ):
            require(a["seed"] == b["seed"], "other wave")
    return {
        "routes": records,
        "groups": [
            dict(route=k, plan=m, **t, rankEligible=False)
            for (k, m), t in sorted(totals.items())
        ],
        "lines": bars.chart(),
        "exposure": bars.exposure(paths),
    }


def info(folder):
    return {
        "rankEligible": False,
        "map": bars.decision(),
        "source": bars.facts(),
        "original": baseline.sources(),
        "inputs": [SCRIPT, RUSH, PIVOT, DASH],
        "parent": sha((baseline.OUT / baseline.TAPE).read_bytes()),
        "archive": sha((folder / TAPE).read_bytes()),
        "scripts": [
            sha(Path(v).read_bytes())
            for v in (__file__, sprint.__file__, sprint.prior.__file__, bars.__file__)
        ],
    }


def publish(paths, rush, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "new external result",
    )
    all_rows = {}
    for root, name, pin, entry in (
        (paths, SCRIPT, PIVOT, "reconsider.mjs"),
        (rush, RUSH, DASH, "dash.mjs"),
    ):
        require(sha((root / entry).read_bytes()) == pin, "changed observer")
        verify_bundle(root / "units" / name, name)
        for file in root.glob("*.json"):
            require(file.stem not in all_rows, "extra case")
            all_rows[file.stem] = json.loads(file.read_bytes())
    out.mkdir()
    with gzip.GzipFile(filename=str(out / TAPE), mode="wb", mtime=0) as f:
        f.write(encode(all_rows))
    cases = outcomes(out)
    (out / "evidence.json").write_bytes(
        encode(info(out) | {"tables": [save(out, k, v) for k, v in cases.items()]})
        + b"\n"
    )


def verify(out=PUBLIC):
    header = json.loads((out / "evidence.json").read_bytes())
    tables = header.pop("tables")
    require(encode(header) == encode(info(out)), "unmatched dossier")
    for (k, v), (name, n, stamp) in zip(outcomes(out).items(), tables, strict=True):
        require(
            name == k + ".csv"
            and n == len(v)
            and sha((out / name).read_bytes()) == stamp
            and data(out / name) == [{k: str(m) for k, m in z.items()} for z in v],
            "different table",
        )
    return sum(n for _k, n, _s in tables)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 3:
        publish(*args)
    else:
        print(verify(*args))
