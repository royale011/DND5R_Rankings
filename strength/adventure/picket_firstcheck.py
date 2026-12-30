"""Verify opening decisions with the same exposed opponents and first-volley draws."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import picket_check as proof
from . import picket_opener as opener
from .chain_catalog import require
from .cordon_grants import roll
from .live_pilot import sha
from .ritual_trials import load, record
from .validation import digest

p = opener.p
I = p.I


def volley(x, old, side):
    q = x["q"]
    name = q["entry"]
    # The query is authenticated with its plan before forwarding the unchanged
    # scene inputs to the shared actor/geometry audits.
    proof.check.actor_state(
        {**x, "q": {k: v for k, v in q.items() if k not in ("entry", "shaded")}}, old, side
    )
    w = x["contact"]
    require(
        x["look"]["sight"]["guardsSeen"] and bool(x["look"]["light"]) == bool(q.get("shaded")),
        "undisclosed target or lamp",
    )
    ops = w["operation"]["log"]
    shots = []
    early = 0
    for ev in ops:
        if ev["round"] != 1:
            continue
        if ev["type"] == "lit":
            require(
                name.endswith("Light") and ev["id"] == "cleric" and ev["item"] == "cleric-pouch",
                "unpaid light",
            )
            early += 1
        if ev["type"] == "attack" and ev["weapon"] != "Scimitar":

            def die(kind, n, j, event=ev):
                return roll(q["seed"], n, "post-entry", kind, event["id"], event["target"], j)

            require(
                ev["pair"] == [die("hit", 20, j) for j in range(1 + abs(ev["edge"]))], "different first draw"
            )
            face = max(ev["pair"]) if ev["edge"] == 1 else min(ev["pair"])
            bow = ev["weapon"] == "Shortbow"
            hit = face == 20 or face != 1 and face + (4 if bow else 2) >= ev["ac"]
            paid = sum(die("harm", 6, j) for j in range(1 + (face == 20))) + (2 if bow else 0) if hit else 0
            require(ev["amount"] == paid, "different first damage")
            shots.append([ev[k] for k in ("id", "target", "pair", "amount", "after", "shield")])
    if name == "anchor":
        require(
            shots
            == [
                [t[k] for k in ("id", "target", "pair", "amount", "after", "shield")]
                for t in old["contact"]["shots"]
            ],
            "original volley changed",
        )
    z = proof.projection(x, side)
    z.update(
        style=name,
        early=early,
        firstShots=len(shots),
        firstHit=sum(e[3] > 0 for e in shots),
        firstActions=sum(e["round"] == 1 and e["type"] == "counter" for e in ops),
    )
    return z


def fingerprint():
    return {
        r.name: sha(r.read_bytes())
        for r in map(Path, (__file__, proof.__file__, proof.check.__file__, opener.__file__))
    }


def verify(old, second, root, qa, out, partial=False):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external only")
    out.mkdir(parents=True, exist_ok=True)
    codes = opener.programs(second, root)
    prev = p.first.public()
    for plan, case, side in opener.batches():
        key = f"{plan}-{case}-{side}"
        if partial and not (root / (key + ".gz")).exists():
            continue
        prior = "routine-" + case + "-" + side
        authority = [sha(f.read_bytes()) for f in (root / (key + ".gz"), qa / (prior + ".gz"))]
        if (out / (key + ".gz")).exists():
            sheet = load(out, key)
            require(
                sheet["authority"] == authority
                and sheet["stamp"] == fingerprint()
                and sheet["codes"] == codes,
                "stale opening",
            )
            continue
        arm = case + "-" + side + "-aid"
        base = load(old, arm)
        rows = load(root, key)
        same = load(qa, prior)
        require(
            prev["raw"][arm] == [len(base), digest(base)]
            and [x["q"] for x in rows] == opener.select(plan, case, side),
            "roster changed",
        )
        points = []
        sets = {z: {} for z in I.MODES}
        for x, y, anchor in zip(rows, base, same["rows"], strict=True):
            addr = I.a.addr(x)
            try:
                z = volley(x, y, side)
                if plan == "anchor":
                    ignore = {"style", "trace", "untilRun"}
                    paid = {
                        **anchor,
                        "stands": anchor["stands"]
                        + sum(e["action"] == "stand" for e in y["contact"]["replies"]),
                    }
                    require(all(z[k] == v for k, v in paid.items() if k not in ignore), "unmatched defense")
                points.append(z)
                require(addr[:2] not in sets[addr[2]], "duplicate opening")
                sets[addr[2]][addr[:2]] = x
            except Exception:
                print(key, addr, flush=True)
                raise
        ids = set.union(*(set(g) for g in sets.values()))
        aligned = {mode: {k: g.get(k) for k in sorted(ids)} for mode, g in sets.items()}
        mask = proof.check.ruler.choose(aligned, proof.check.geometry)
        record(
            out,
            key,
            {
                "rows": points,
                "stamp": fingerprint(),
                "authority": authority,
                "codes": codes,
                "grid": mask,
                "raw": [len(rows), digest(rows)],
            },
        )
        print(key, len(points), sum(z["early"] for z in points), mask["primary"], flush=True)


if __name__ == "__main__":
    verify(*(Path(r) for r in sys.argv[1:6]), "--partial" in sys.argv)
