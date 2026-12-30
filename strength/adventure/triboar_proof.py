"""Independent geometry, payment and effect checks for the town only."""

import gzip
import json
import math
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

from strength.adventure import grid_policy as grid
from strength.adventure import slot_evidence as evidence
from strength.adventure import slot_excavation as site
from strength.adventure.chain_catalog import require
from strength.adventure.ritual_trials import record
from strength.adventure.validation import digest, encode

from . import triboar_trials as run


@lru_cache(256)
def circle(x, y):
    # Integrate horizontal slices of the occupied square at creature-cell
    # height. The horizontal origin is an intersection, not a tile centre.
    if math.hypot(x - 2.5, y - 2.5) > 20:
        return False
    n = 400
    sections = 0.0
    for j in range(n):
        dy = y - 2.5 + 5 * (j + 0.5) / n
        dx = math.sqrt(max(0, 400 - 2.5**2 - dy**2))
        sections += min(5, max(0, dx - x + 2.5))
    return sections / n >= 2.5


def covers(area, r):
    a, b = area["centre"]
    check = grid.consistent
    check(r.get("z", 0) in (0, 5) and r["width"] in (5, 10, 15), "unknown footprint")
    offset = (r["width"] - 5) / 2
    x, y = r["xy"]
    check((x - offset) % 5 == 0 and (y - offset) % 5 == 0, "off-centre grid")
    for i in range(0, r["width"], 5):
        for j in range(0, r["width"], 5):
            dx = abs(x - offset + i - a)
            dy = abs(y - offset + j - b)
            if area["kind"] == "fire" and circle(dx, dy):
                return True
            if area["kind"] == "pattern" and max(dx, dy) < 15:
                return True
    return False


def spatial(mode, _, t):
    if not t:
        return
    check = grid.consistent
    a = t["area"]
    view = t["observed"]
    origin = a["point"]
    target = a["centre"]
    check(all((v - 2.5) % 5 == 0 for v in origin + target), "not at an intersection")
    x, y = sorted(
        math.ceil(abs(p - q) / 5) for p, q in zip(view["origin"], origin, strict=True)
    )
    fee = 5 * (y + (x // 2 if mode == "alternating" else 0))
    fire = a["kind"] == "fire"
    check(fee == a["cost"] <= (150 if fire else 120), "point beyond range")
    if fire:
        check(origin == target, "shifted sphere")
    else:
        check(
            sorted(abs(p - q) for p, q in zip(origin, target, strict=True)) == [0, 15],
            "cube face",
        )
    visible = sorted(r["id"] for r in view["foes"] if covers(a, r))
    actual = sorted(r["id"] for r in t["snapshot"])
    check(
        visible == a["expected"]
        and set(visible) <= set(actual)
        and all(covers(a, r) for r in t["snapshot"]),
        "different affected squares",
    )
    check(
        not any(covers(a, r) for r in view["allies"] + view["tents"]),
        "avoidable collateral",
    )
    check(all(r["team"] == "raiders" for r in t["snapshot"]), "friendly fire")
    if not fire:
        check(not any(r["mounted"] for r in t["snapshot"]), "unsupported control")
    for w in view["tents"]:
        # 2D slab test from the wizard to the chosen point. Here the
        # casting and origin heights are below either opaque roof.
        u, v = 0.0, 1.0
        for p, z, o in zip(view["origin"], origin, w["xy"], strict=True):
            lo = o - w["width"] / 2
            hi = o + w["width"] / 2
            if p == z:
                if p <= lo or p >= hi:
                    u, v = 1, 0
                continue
            start, end = sorted(((lo - p) / (z - p), (hi - p) / (z - p)))
            u = max(u, start)
            v = min(v, end)
        check(u >= v - 1e-7, "blocked origin")


def words(q, x):
    area = [(k, v) for k, v in x["words"] if k[4] == "area"]
    known = evidence.town.archive.verify_words(
        q, "separate", [t for t in x["words"] if t[0][4] != "area"]
    )
    for key, values in area:
        require(
            key[0] == "turn"
            and key[2:] == [0, 1, "area", "Fireball", 0]
            and len(values) == 8
            and tuple(key) not in known,
            "wrong damage draw",
        )
        for j, value in enumerate(values):
            buf = encode(
                ["adventure/draw-v1", "2A", q["seed"], encode(key).decode(), j]
            )
            require(
                value == int.from_bytes(sha256(buf).digest()[:4], "little"),
                "changed roll",
            )
        known[tuple(key)] = values
    return known


def check_cast(q, t, raw, model, x):
    fire = t["name"] == "Fireball"
    one = t["prior"].copy()
    one[2] -= 1
    require(
        one == t["after"]
        and t["dc"] == 15
        and t["seat"] == 0
        and t["name"] in x["begin"]["prepared"][0]
        and t["con"] == ("" if fire else t["name"]),
        "unfunded casting",
    )
    require(
        ((t["area"]["kind"] == "fire") == fire)
        and len(t["snapshot"]) == len(t["rolls"]) > 0,
        "target count",
    )
    if fire:
        values = raw["turn", t["rd"], 0, 1, "area", "Fireball", 0]
        require(t["dice"] == [1 + 6 * n // 2**32 for n in values], "not one shared 8d6")
    else:
        require(not t["dice"], "unexpected damage")
    for r, d in zip(t["snapshot"], t["rolls"], strict=True):
        i = 1 if fire else 4
        mod = model[r["kind"]]["save"][i] + d["cover"]
        key = ("turn", t["rd"], 0, 0, "save", r["id"], i, 0)
        require(
            r["id"] == d["id"]
            and d["faces"] == [1 + 20 * n // 2**32 for n in raw[key]]
            and d["modifier"] == mod
            and d["passed"] == (d["face"] + mod >= t["dc"])
            and d["face"] in d["faces"],
            "different save",
        )


def actions(q, x, policy, models):
    events = x["spells"]["events"]
    cast = [t for t in events if t["action"] == "cast"]
    fees = [
        (at, spell, cost)
        for at, _, spells in x["paid"]
        for actor, spell, cost in spells
        if actor == "wizard" and spell in ("Hypnotic Pattern", "Fireball")
    ]
    require(
        len(cast) <= 1 and fees == [(t["at"], t["name"], 3) for t in cast],
        "payment outside this turn",
    )
    raw = words(q, x)
    evidence.verify_cost(q, "spend", x)
    if not cast:
        return None
    t = cast[0]
    check_cast(q, t, raw, models, x)
    if policy == "fire":
        damage = [e for e in events if e["action"] == "fire"]
        for e, save, r in zip(damage, t["rolls"], t["snapshot"], strict=True):
            n = sum(t["dice"]) // (2 if save["passed"] else 1)
            require(
                e["id"] == r["id"]
                and e["raw"] == n
                and e["amount"] == (0 if "fire" in models[r["kind"]]["immune"] else n),
                "immunity or damage",
            )
    else:
        require(t["name"] == "Hypnotic Pattern", "different control")
        held = {}
        waiting = set()
        require(
            {d["id"] for d in t["rolls"] if not d["passed"]}
            == {d["id"] for d in events if d["action"] == "hold"},
            "uncounted controls",
        )
        for e in events:
            step = e["action"]
            if step == "hold":
                held[e["id"]] = e["deadline"]
            if step == "miss":
                require(
                    e["id"] in held and e["at"] < held[e["id"]] == t["at"] + 60,
                    "late loss",
                )
                waiting.update((k, e["id"]) for k in e["seen"])
            if step == "shake":
                require(
                    policy in ("pattern", "team", "focus")
                    and (e["id"], e["target"]) in waiting
                    and e["target"] in held
                    and e["range"] <= 5,
                    "omniscient intervention",
                )
            if step == "avoid":
                require(
                    policy in ("team", "focus")
                    and all((e["id"], k) in waiting and k in held for k in e["avoid"]),
                    "blind team",
                )
            if step == "wake":
                require(
                    e["id"] in held
                    and e["why"]
                    in ("damage", "time", "ally", "concentration", "caster down"),
                    "unearned wake",
                )
                del held[e["id"]]
            if step == "con-check":
                require(
                    e["dc"] == min(30, max(10, e["amount"] // 2))
                    and (not e["maintained"] or e["hp"] > 0),
                    "duration",
                )
    return t


def tally(q, observations, x, policy, model, profile):
    require(
        observations["begin"] == x["begin"]
        and observations["initialHP"] == x["initialHP"],
        "different starting resources",
    )
    if policy == "same":
        require(all(x[k] == v for k, v in observations.items()), "changed old battle")
    t = actions(q, x, policy, model)
    require(profile["save"][2] == 2 and profile["dc"] == 15, "caster changes")
    if t:
        # Use the same declaration, movement, reactions and action price
        # through the first opportunity. Only then may the plan diverge.
        old = next(v for v in observations["budget"]["offers"] if v["at"] == t["at"])
        require(
            old["slots"] == t["prior"]
            and old["free"]
            and t["after"][2] == old["slots"][2] - 1,
            "changed cast opportunity",
        )
        for k in ["turnLedger"]:

            def earlier(z, k=k):
                return [
                    m
                    for m in z[k][-1]["turns"]
                    if m["rd"] < t["rd"] or (m["rd"] == t["rd"] and m["at"] < t["at"])
                ]

            require(earlier(x) == earlier(observations), "moved before activation")
    else:
        require(all(x[k] == v for k, v in observations.items()), "phantom spell change")
    site.verify(q["mode"], x)
    state, v = evidence.outcome(q, x)
    counters = Counter()
    con = defaultdict(int)
    draws = {tuple(k): r for k, r in x["words"]}
    details = x["spells"]["events"]
    for i, m in enumerate(details):
        act = m["action"]
        if act == "con-check":
            key = "turn", m["rd"], m["seat"], 1, "other"
            word = draws[key][con[key]]
            con[key] += 1
            value = 1 + 20 * word // 2**32
            require(
                bool(m["maintained"])
                == (m["hp"] > 0 and value + profile["save"][2] >= m["dc"]),
                "unpaid concentration save",
            )
            counters["failed"] += not m["maintained"]
        if act == "shake":
            n = details[i + 1]
            require(
                n["action"] == "wake"
                and n["why"] == "ally"
                and n["id"] == m["target"]
                and n["at"] == m["at"],
                "unpaid shake",
            )
            receipts = [
                r
                for r in x["turnLedger"][-1]["turns"]
                if r["rd"] == m["rd"]
                and r["seat"] == m["seat"]
                and r["phase"] == "turn"
            ]
            require(
                len(receipts) == 1
                and [m["id"], "shake-awake"] in receipts[0]["actions"],
                "enemy acted twice",
            )
            counters["shakes"] += 1
        if act == "hold":
            counters["affected"] += 1
            counters["giantHeld"] += m["id"] in ("ildmane", "okssort")
        if act == "wake":
            counters["broken"] += m["why"] == "damage"
            counters["wizardHit"] += m["cause"] == "wizard"
            counters["allyHit"] += m["cause"] in ("warlock", "rogue", "cleric")
            counters["expired"] += m["why"] == "time"
            counters["lostConcentration"] += m["why"] == "concentration"
        if act == "miss":
            counters["skips"] += 1
            counters["giantSkips"] += m["id"] in ("ildmane", "okssort")
        if act == "fire":
            counters["damage"] += m["amount"]
            counters["immune"] += m["amount"] == 0
            counters["kills"] += m["hp"] == 0
        if act == "avoid":
            counters["redirects"] += 1
        if act == "lost-rod":
            counters["rod"] += 1
    result = {
        "part": q["block"],
        "grid": q["mode"],
        "seed": q["seed"],
        "side": "ref" if q["control"] else "party",
        "trial": policy,
        "life": state,
        "cast": int(bool(t)),
        "hits": len(t["rolls"]) if t else 0,
        "paidAt": t["at"] if t else "",
        "before": digest(observations),
        "stamp": digest(x),
        "gapReason": " | ".join(x["gap"]),
        "fragment": x["fragment"],
        "slot3": x["end"][0][7][2],
        "stillOpen": 1 - v["kept"] - v["escaped"],
        **v,
        **evidence.life(state, 1),
        **{
            k: counters[k]
            for k in (
                "affected",
                "giantHeld",
                "shakes",
                "skips",
                "giantSkips",
                "broken",
                "wizardHit",
                "allyHit",
                "expired",
                "lostConcentration",
                "failed",
                "redirects",
                "rod",
                "damage",
                "immune",
                "kills",
            )
        },
    }
    require(result["stillOpen"] >= 0, "overlapping objective")
    return result, t


def inspect(source, work, partial=False):
    from strength.adventure import turn_report

    registered = {
        (int(t["seed"]), t["site"], t["config"]): t["receipt"]
        for t in turn_report.rows("2A-records")
        if t["role"] == "now"
    }
    physical = []
    positions = {m: {} for m in grid.MODES}
    rows = []
    traces = []
    packets = {}
    for q, folder, old, where in run.cases(source, work, False):
        if partial and not where.exists():
            continue
        s = "ref" if q["control"] else "party"
        p = q["mode"] + "/regular"
        require(
            digest([q, {"site": p, "config": s}, "now", digest(old)])
            == registered[q["seed"], p, s],
            "different town baseline",
        )
        code = folder.name
        if code not in packets:
            table = json.loads((folder / "adventure/giants-binding.json").read_bytes())
            profile = json.loads((folder / "packet.json").read_bytes())["selections"][
                table["picks"][0]
            ]["profile"]
            packets[code] = table["models"], profile
        raw = json.loads(gzip.decompress(where.read_bytes()))
        require(
            raw["rankEligible"] is False
            and set(raw["choices"]) == set(run.MODES)
            and raw["input"] == q,
            "missing town arm",
        )
        for label in run.MODES:
            x = raw["choices"][label]
            result, t = tally(q, old, x, label, *packets[code])
            physical.append({"input": q, "arm": label, "observation": x})
            key = q["seed"], s, label
            positions[q["mode"]][key] = t
            rows.append(result | {"program": code})
            traces.append(
                {k: result[k] for k in ("grid", "part", "side", "trial", "seed")}
                | {
                    "events": json.dumps(
                        x["spells"], sort_keys=True, separators=(",", ":")
                    )
                }
            )
        # The control and both levels of cooperation must begin by
        # targeting and rolling against exactly the same group.
        require(
            positions[q["mode"]][q["seed"], s, "pattern"]
            == positions[q["mode"]][q["seed"], s, "still"]
            == positions[q["mode"]][q["seed"], s, "team"],
            "different original pattern",
        )
    require(len(rows) == 960 or partial, "incomplete cohort")
    if partial:
        return rows
    return {
        "cases": rows,
        "spells": traces,
        "geometry": evidence.grid(physical),
        "areas": grid.choose(positions, spatial),
    }


def extra(source, base, work):
    from strength.adventure import turn_report

    from . import triboar_focus as supplement

    registry = {
        (int(t["seed"]), t["site"], t["config"]): t["receipt"]
        for t in turn_report.rows("2A-records")
        if t["role"] == "now"
    }
    physical = []
    positions = {m: {} for m in grid.MODES}
    output = []
    notes = []
    for q, original, prior, folder, path in supplement.packets(source, base, work):
        main = json.loads(gzip.decompress(prior.read_bytes()))
        old = main["choices"]["same"]
        baseline = {key: v for key, v in old.items() if key != "spells"}
        tag = {
            "site": q["mode"] + "/regular",
            "config": "ref" if q["control"] else "party",
        }
        require(
            registry[q["seed"], tag["site"], tag["config"]]
            == digest([q, tag, "now", digest(baseline)]),
            "unmatched order",
        )
        bind = json.loads((folder / "adventure/giants-binding.json").read_bytes())
        profile = json.loads((folder / "packet.json").read_bytes())["selections"][
            bind["picks"][0]
        ]["profile"]
        raw = json.loads(gzip.decompress(path.read_bytes()))
        require(
            raw["input"] == q
            and list(raw["choices"]) == ["focus"]
            and raw["rankEligible"] is False,
            "unauthorized variant",
        )
        x = raw["choices"]["focus"]
        row, cast = tally(q, old, x, "focus", bind["models"], profile)
        compare = next(
            (
                t
                for t in main["choices"]["pattern"]["spells"]["events"]
                if t["action"] == "cast"
            ),
            None,
        )
        require(cast == compare, "different activation")
        signal = next(
            (t for t in x["spells"]["events"] if t["action"] == "signal"), None
        )
        if cast:
            require(
                signal
                and signal["at"] == cast["at"]
                and any(
                    u["id"] == signal["id"] and u["kind"] == "Fire Giant"
                    for u in cast["observed"]["foes"]
                ),
                "invisible order",
            )
        for e in x["spells"]["events"]:
            if e["action"] == "avoid":
                require(
                    e["id"] in signal["participants"]
                    and e["focus"] == signal["id"]
                    and e["focus"] not in e["avoid"],
                    "unseen instruction",
                )
        physical.append({"input": q, "arm": "focus", "observation": x})
        positions[q["mode"]][q["seed"], q["control"]] = cast
        output.append(row | {"program": folder.name})
        notes.append(
            {k: row[k] for k in ("grid", "part", "side", "trial", "seed")}
            | {"events": json.dumps(x["spells"], sort_keys=True, separators=(",", ":"))}
        )
    require(len(output) == 192, "no additional data")
    return {
        "cases": output,
        "spells": notes,
        "geometry": evidence.grid(physical),
        "areas": grid.choose(positions, spatial),
    }


if __name__ == "__main__":
    source, work = map(Path, sys.argv[1:3])
    if len(sys.argv) == 3:
        d = inspect(source, work)
    else:
        base = work
        work = Path(sys.argv[3])
        d = extra(source, base, work)
    record(work, "checked", d)
    print(len(d["cases"]), d["geometry"], d["areas"])
