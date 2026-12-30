"""Compare both rulers at the identical H2 arrival, separately for each upstream day."""

from . import picket_distance as study
from . import picket_shadecheck as audit
from .chain_catalog import require
from .ritual_trials import load
from .validation import digest

p = study.p


def divergence(a, b):
    """Ignore a different number of feet until it changes a choice or a roll."""
    for t, u in zip(a["operation"]["log"], b["operation"]["log"], strict=False):
        if {k: v for k, v in u.items() if k not in ("reach", "d")} == {
            k: v for k, v in t.items() if k not in ("reach", "d")
        }:
            continue
        if t["type"] == u["type"] == "attack" and t["id"] == u["id"]:
            if t["target"] != u["target"]:
                why = "target"
            elif (
                t["edge"] != u["edge"]
                and t["weapon"] == u["weapon"] == "Javelin"
                and t["reach"] <= 30 < u["reach"]
            ):
                why = "javelin"
            else:
                why = "attack"
        else:
            why = "other"
        return {
            "first": why,
            "round": t["round"],
            "actor": t.get("id"),
            "squareTarget": t.get("target"),
            "alternatingTarget": u.get("target"),
            "squareFeet": t.get("reach"),
            "alternatingFeet": u.get("reach"),
        }
    return {
        "first": "same",
        "round": None,
        "actor": None,
        "squareTarget": None,
        "alternatingTarget": None,
        "squareFeet": None,
        "alternatingFeet": None,
    }


def compare(root, ix, old):
    folder = root / "onlyH2"
    codes = {k: study.codes(root, k, folder) for k in study.PLANS.values()}
    history = p.first.public()
    result = []
    strikes = []
    checks = {}
    meta = {}
    for name, place, side in study.batches():
        key = f"{name}-{place}-{side}"
        first = f"{place}-{side}-aid"
        control = load(root / study.PLANS[name], key)
        variant = load(folder, key)
        roster = load(old, first)
        require(
            history["raw"][first] == [len(roster), digest(roster)]
            and [r["q"] for r in variant] == study.select(name, place, side),
            "wrong earlier conditions",
        )
        items = {k: {} for k in p.I.MODES}
        for a, b, prior in zip(control, variant, roster, strict=True):
            u, v = a["contact"], b["contact"]
            q = a["q"]
            upstream = q["grid"]
            pair = (q["level"], q["seed"], upstream)
            z = ix[name, upstream, place, side][
                ("archive" if q["seed"] < p.I.BLOCKS["repeat"][0] else "repeat", *pair[:2])
            ]
            require(
                z["trace"] == digest(a)
                and b["q"] == dict(q, measure=study.opposite(upstream))
                and a["look"] == b["look"]
                and all(u[f] == v[f] for f in ("party", "guards", "at", "dc"))
                and u["actors"][:6] == v["actors"][:6],
                "input not held constant",
            )
            clean = dict(b, q=q)
            t = (audit.check_lamp if name == "covered" else audit.earlier.volley)(clean, prior, side)
            items[upstream][pair] = a
            items[study.opposite(upstream)][pair] = dict(b, q=dict(q, grid=study.opposite(upstream)))
            ordered = {upstream: z, study.opposite(upstream): t}
            entry = {
                "style": name,
                "case": place,
                "side": side,
                "before": upstream,
                "level": q["level"],
                "seed": q["seed"],
                "driver": q["driver"],
                "arrival": digest([a["look"], u["party"], u["guards"], u["actors"][:6]]),
                "trace": digest(b),
            }
            for g in p.I.MODES:
                for m in ("control", "out", "wolf", "dead", "open", "shot", "kill", "rally", "stop"):
                    entry[g + "_" + m] = ordered[g][m]
            entry.update(divergence(u, v) if upstream == "square" else divergence(v, u))
            result.append(entry)
            for event in u["operation"]["log"]:
                if event.get("chase"):
                    strikes.append(
                        {k: entry[k] for k in ("style", "case", "side", "before", "level", "seed", "driver")}
                        | {
                            "who": "replacement"
                            if side == "ref" and event["id"] == "wizard"
                            else event["id"],
                            "x": event["from"][0],
                            "y": event["from"][1],
                            "round": event["round"],
                            "target": event["target"],
                            "distance": event["d"],
                            "weapon": event["weapon"],
                            "damage": event["amount"],
                            "hp": event["before"],
                            "down": int(event["amount"] >= event["before"]),
                            "released": z["wolf"],
                            "sourceRunner": z["sourceRunner"],
                        }
                    )
        checks[key] = audit.check.ruler.choose(items, audit.check.geometry)
        meta[key] = [len(variant), digest(variant)]
    return result, strikes, {"programs": codes, "cases": meta, "geometry": checks}
