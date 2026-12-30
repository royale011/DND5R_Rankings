"""Paired checks against delivery first and the already measured immediate incursion."""

import sys
from collections import Counter
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import approach_audit as audit
from . import junction_clock as clock
from .chain_catalog import require
from .live_pilot import sha
from .ritual_trials import load, record
from .validation import digest, verify_bundle

I = audit.I
j = audit.j
run = audit.run


def marker():
    return {f.name: sha(f.read_bytes()) for f in (Path(__file__), Path(audit.__file__), Path(run.__file__))}


def keys():
    return product(run.ARMS, I.BLOCKS, I.SIDES)


def delivered(old, wagon, first, source, side):
    name = "deliver-" + side
    if source == "repeat":
        data = load(first / "hold", name)
        require([len(data), digest(data)] == I.prior.public()["raw"][name], "new shipment changed")
    else:
        before = clock.rows(wagon, old / "day", "deliver", side, j.parent.public())
        fresh = load(old / "clock", name)
        require(
            [len(fresh), digest(fresh)] == I.a.runs.gate.public()["runs"]["clock/" + name],
            "previous clock drift",
        )
        late = {I.a.addr(x): x for x in fresh}
        data = [late.get(I.a.addr(x), x) for x in before]
    return {I.a.addr(x): x for x in data}


def check_receipts(new, old, first, wagon, source, side, corrected=None):
    base = delivered(old, wagon, first, source, side) if corrected is None else corrected
    witnesses = {I.a.addr(x): x for x in new}
    rows = []
    for k, x in witnesses.items():
        y = base[k]
        h = x["haul"]
        together = y["haul"]
        j.parent.audit.earlier(x, y)
        require(
            x["goals"][0] == y["goals"][0] == 1
            and h["threat"] == together["threat"]
            and x["checkpoint"].get("alarm") == y["checkpoint"].get("alarm"),
            "different road capture or guard",
        )
        left, right = h["ready"], together["ready"]

        def remaining(w):
            return [r[1:] for r in w]

        require(remaining(left) == remaining(right), "different conditions after rest")
        rows.append(
            {
                "source": source,
                "side": side,
                "level": k[0],
                "grid": k[2],
                "seed": k[1],
                "driver": x["q"]["driver"],
                "splitReceipt": h["received"],
                "wholeReceipt": together["received"],
                "jointH6": y["checkpoint"]["entered"],
                "revisitH6": x["checkpoint"]["entered"],
                "jointEscort": int(y["delivered"]),
                "revisitEscort": int(x["delivered"]),
                "jointSafe": together.get("safe"),
                "revisitSafe": h.get("safe"),
                "sameReady": int(left == right),
                "sameStock": int(h["resources"] == together["resources"]),
                "sameSurvivors": int(
                    x["final"] == y["final"]
                    and [v[2] for v in x["remaining"]] == [v[2] for v in y["remaining"]]
                ),
                "wholeSleeps": len(together["rests"]),
                "revisitSleeps": len(h["rests"]),
                "formerDriverDead": int(bool(h["meeting"].get("survivorsOnly"))),
                "sameCombat": int(x["combat"] == y["combat"]),
                "sameOutcome": int(x["goals"] == y["goals"]),
                "samePeople": int(x["final"] == y["final"] and x["remaining"] == y["remaining"]),
                "guided": int(bool(x["checkpoint"].get("escort", {}).get("passed"))),
                "hitFirst": int("fall" in x["checkpoint"]),
                "hitLater": int("fall" in y["checkpoint"]),
                "jointTrace": digest(y),
                "returnTrace": digest(x),
            }
        )
    return rows


def check(old, first, wagon, source_dir, routes, out, partial):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "outside repository")
    out.mkdir(parents=True, exist_ok=True)
    codes = run.programs(source_dir, routes)
    for arm, source, side in keys():
        key = f"{arm}-{source}-{side}"
        path = routes / (key + ".gz")
        if not path.exists() and partial:
            continue
        code = sha(path.read_bytes())
        if (out / path.name).exists():
            z = load(out, key)
            require(
                z["marker"] == marker() and z["archive"] == code and z["programs"] == codes, "changed witness"
            )
            continue
        data = load(routes, key)
        require([x["q"] for x in data] == run.questions(source, side, arm), "missing assignment")
        obs = I.observations(old, first, source, side)
        group = {m: {k[:2]: None for k in obs if k[-1] == m} for m in I.MODES}
        profiles = {lv: I.sheet(old / "clock", lv, side) for lv in (1, 2)}
        results = []
        for x in data:
            k = I.a.addr(x)
            group[k[2]][k[:2]] = x
            try:
                v = audit.verify(x, obs[k], side, arm, profiles[k[0]])
            except Exception:
                print(key, k, x["reason"], flush=True)
                raise
            results.append(dict(v, source=source))
        grid = j.grid.choose(group, j.parent.audit.geometry)
        compare = check_receipts(data, old, first, wagon, source, side) if arm == "assemble" else []
        record(
            out,
            key,
            {
                "rows": results,
                "grid": grid,
                "compare": compare,
                "programs": codes,
                "raw": [len(data), digest(data)],
                "archive": code,
                "marker": marker(),
            },
        )
        print(key, len(data), Counter(r["status"] for r in results), grid["primary"], flush=True)
    for v in codes.values():
        verify_bundle(routes / "programs" / v, v)


if __name__ == "__main__":
    check(*(Path(p) for p in sys.argv[1:7]), "--partial" in sys.argv)
