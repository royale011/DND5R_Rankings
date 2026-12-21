"""Audit actual spell, custody, elapsed time, reveal and effects on combat."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import picket_firstcheck as earlier
from . import picket_shade as shade
from .chain_catalog import require
from .live_pilot import sha
from .ritual_trials import load, record
from .validation import digest

p = shade.p
I = p.I
check = earlier.proof.check


def check_lamp(x, old, side):
    w = x["contact"]
    r = x["look"]
    prior = old["look"]
    stamp = r["preparation"]
    exposure = x["q"]["shaded"] == "alarm"
    started = prior["start"]
    require(
        stamp
        == {
            "who": "cleric",
            "item": "priest-fire-steel",
            "before": started,
            "castAt": started + 6,
            "covered": None if exposure else started + 12,
            "expires": started + 3606,
        }
        and r["light"] == stamp["expires"] > x["now"]
        and w["at"] == r["at"] == started + (6 if exposure else 72)
        and r["start"] == started + (0 if exposure else 12)
        and x["q"]["driver"] != "cleric"
        and all(r[k] == prior[k] for k in ("sight", "body", "stock", "crew")),
        "wrong clock, alert or equipment",
    )
    events = w["operation"]["log"]
    calls = [ev for ev in events if ev["type"] == "uncover"]
    require(len(calls) <= 1 and not any(ev["type"] == "lit" for ev in events), "duplicate light")
    for ev in calls:
        require(
            not exposure
            and ev["id"] == "cleric"
            and ev["interaction"] == 1
            and ev["item"] == stamp["item"]
            and ev["at"] < stamp["expires"]
            and w["actors"][ev["at"] - w["at"]] == "cleric"
            and any(
                e["at"] == ev["at"]
                and e.get("id") == "cleric"
                and e["type"] in ("dodge", "aid", "disengage", "counter")
                for e in events
            ),
            "wrong interaction",
        )
    # The first-volley control and resource ledger are unchanged apart from
    # the independently verified inspection and spell times.
    shifted = {**old, "look": r}
    if exposure:
        require(
            r["who"] == "cleric" and r["sight"]["event"] == "bows" and not r["sight"]["guardsSeen"],
            "early sight",
        )
        delta = w["at"] - prior["at"]
        past = old["contact"]
        shifted.update(
            now=old["now"] + delta,
            spent=[[at + delta, *rest] for at, *rest in old["spent"]],
            contact={
                **past,
                **{k: [{**v, "at": v["at"] + delta} for v in past[k]] for k in ("shots", "replies")},
            },
        )
        check.actor_state({**x, "q": {k: v for k, v in x["q"].items() if k != "shaded"}}, shifted, side)
        result = earlier.proof.projection(x, side)
    else:
        require(r["who"] == prior["who"] and r["sight"]["guardsSeen"], "different scout")
        result = earlier.volley(x, shifted, side)
    result.update(style=x["q"]["shaded"])
    return result


def compute(old, parent, raw, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external only")
    out.mkdir(parents=True, exist_ok=True)
    prev = p.first.public()
    codes = shade.programs(parent, raw)
    for name, place, side in shade.batches():
        key = f"{name}-{place}-{side}"
        first = place + "-" + side + "-aid"
        data = load(raw, key)
        base = load(old, first)
        require(
            [r["q"] for r in data] == shade.select(name, place, side)
            and prev["raw"][first] == [len(base), digest(base)],
            "unmatched preparation",
        )
        rows = []
        grid = {k: {} for k in I.MODES}
        for x, y in zip(data, base, strict=True):
            addr = I.a.addr(x)
            try:
                rows.append(check_lamp(x, y, side))
                grid[addr[2]][addr[:2]] = x
            except Exception:
                print(key, addr, flush=True)
                raise
        ids = set.union(*(set(k) for k in grid.values()))
        mask = check.ruler.choose(
            {m: {k: g.get(k) for k in sorted(ids)} for m, g in grid.items()}, check.geometry
        )
        record(
            out,
            key,
            {
                "rows": rows,
                "codes": codes,
                "stamp": earlier.fingerprint() | {Path(__file__).name: sha(Path(__file__).read_bytes())},
                "authority": [sha((raw / (key + ".gz")).read_bytes())],
                "grid": mask,
                "raw": [len(data), digest(data)],
            },
        )
        print(key, len(rows), mask["primary"], flush=True)


if __name__ == "__main__":
    compute(*(Path(k) for k in sys.argv[1:5]))
