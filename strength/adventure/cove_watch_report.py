"""Comparable checkpoints, not scores. A recovered first gem belongs to one carrier."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import cove_check_odds
from . import cove_focus as new
from . import cove_warnings as warnings
from . import cove_watch as study
from . import cove_watch_audit as audit
from . import cove_watch_store as store
from . import grid_policy as grid
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .receipt_report import csv
from .validation import digest, encode

PUBLIC = store.cove_routes.PUBLIC.parent / "cove-watch-20261215"


def label(k):
    _phase, _ref, _seed, table, spell, dash, pause, alcove, gift, door, donation = k
    if donation is not None:
        return f"common-{donation}-{gift}"
    return "-".join(
        [
            ((door + "-") if door else ("haze-" if _phase == "song" else ""))
            + (table if not gift else table + "-" + gift),
            *[
                name
                for key, name in (
                    (spell, "veil"),
                    (dash, "dash"),
                    (pause, "wait"),
                    (alcove, "screen"),
                )
                if key
            ],
        ]
    )


def cohort(seed):
    for start, name in zip(
        (*study.SAMPLES, new.FRESH), ("initial", "repeat", "confirmation"), strict=True
    ):
        if start <= seed < start + 32:
            return name
    raise ValueError("seed not in this comparison")


def facts(r):
    log = r["log"]
    alarm = log["alarm"] or {}
    hides = [z for z in r["receipts"] if z[3] == "hide"]
    locks = [z for z in r["receipts"] if z[3] == "unlock"]
    reached = any(z[2] == "west-open" for z in log["mapLog"])
    sounds = [z["who"] for z in log["signals"]]
    source = r.get("gift")
    boost = (source or {}).get("spent")
    return {
        "n": 1,
        "granted": int(bool(source)),
        "unspent": int(bool(source) and not boost),
        "onHide": int(bool(boost) and boost["skill"] == "Stealth"),
        "onPick": int(bool(boost) and boost["skill"] == "Tools"),
        "changedCheck": int(bool(boost) and boost["total"] >= boost["dc"]),
        "noHide": int(r["stop"] == "hide-window"),
        "hideAgain": int(len(hides) > 1),
        "outer": int(r["stop"] == "B2"),
        "west": int(reached),
        "cue": int(bool(sounds)),
        "active": len(log["looks"]),
        "search": sum(z["die"] is not None for z in log["looks"]),
        "lock": int(bool(locks)),
        "retry": int(len(locks) > 1),
        "picks": len(locks),
        "opened": int(log["opened"]),
        "held": int(r["gem"]["holder"] == audit.G),
        "returned": int(r["stop"] == "returned"),
        "alarm": int(r["stop"] == "B6"),
        "noticedWest": int(alarm.get("area") == "west"),
        "direct": int(alarm.get("method") in ("observed", "focused")),
        "searchFound": int(alarm.get("method") == "search"),
        "passive": int(str(alarm.get("method")).startswith("passive-")),
        "spent": len(r["paid"]),
        "sightSearch": sum(bool(v.get("fog", {}).get("other")) for v in log["looks"]),
        "bonusLostAtSea": int(
            bool(
                boost
                and boost["skill"] == "Stealth"
                and boost["total"] == 15
                and r["stop"] == "B2"
            )
        ),
        "spentBeforeWest": int(bool(r["paid"]) and not reached),
        "travel": sum(t[1] for t in r["stats"]),
        "elapsed": r["end"] - r["initial"]["start"],
    }


def same_actor(rows):
    # A different sealed executable can have a different prefix hash.
    # Before any decision, compare the material facts separately.
    states = {}
    programs = {}
    evidence = {}
    for k, (q, r) in rows.items():
        phase, ref, seed, *_ = k
        p = r["initial"]
        v = {t: x for t, x in p.items() if t != "prior"}
        if phase in ("song", "door", "credit"):
            v["start"] -= 1200
        require(
            states.setdefault((ref, seed), v) == v
            and programs.setdefault((phase, ref, seed), p["prior"]) == p["prior"],
            "unrelated prehistory",
        )
        for _, _, _, act, _, _, d, _ in r["receipts"]:
            if act in ("hide", "unlock"):
                require(d is not None, "unpaid roll")
        signature = (seed, ref, label(k))
        require(signature not in evidence, "same arm counted twice")
        evidence[signature] = r
    return evidence


def aggregate(mode, rows):
    detail = []
    stats = defaultdict(Counter)
    pairs = defaultdict(Counter)
    climate = defaultdict(Counter)
    locations = defaultdict(Counter)
    effects = defaultdict(Counter)
    dice = defaultdict(Counter)
    decisions = []
    common = []
    later = []
    arms = same_actor(rows)
    for k, (_, r) in rows.items():
        (
            _phase,
            ref,
            seed,
            _table,
            magic,
            _dash,
            _wait,
            _screen,
            gift,
            door,
            donation,
        ) = k
        key = label(k)
        co = cohort(seed)
        s = facts(r)
        log = r["log"]
        out = log["alarm"] or {}
        if _phase == "credit":
            value = donation or audit.die(seed, "first-gift", 1, 10)
            match = arms[seed, ref, f"common-{donation}-first"]
            other = arms[seed, ref, "haze-working-" + gift]
            common.append(
                {
                    "grid": mode,
                    "role": "substitute" if ref else "wizard",
                    "seed": seed,
                    "group": "example" if donation else "confirmation",
                    "order": gift,
                    "face": value,
                    "spent": (r["gift"]["spent"] or {}).get("skill"),
                    "returned": s["returned"],
                    "reason": r["stop"],
                    "gainVsFirst": s["returned"] - int(match["stop"] == "returned"),
                    "old": int(other["stop"] == "returned"),
                    "trace": digest(r),
                }
            )
            continue
        stats[co, ref, key].update(s)
        role = "substitute" if ref else "wizard"
        opened = next((e for e in log["contacts"] if e["key"] == "west"), None)
        look = next((e for e in log["looks"] if e["cue"]["feature"] == "west"), None)
        detail.append(
            dict(
                grid=mode,
                cohort=co,
                seed=seed,
                role=role,
                arm=key,
                **s,
                reason=r["stop"],
                event=out.get("event"),
                area=out.get("area"),
                cause=out.get("method"),
                who=out.get("who"),
                effective=next((z["dc"] for z in log["contacts"]), None),
                firstRawTotal=next(t[6] + 7 for t in r["receipts"] if t[3] == "hide"),
                heardFeet=opened["audible"] if opened else None,
                checkedAt=",".join(map(str, look["point"])) if look else None,
                decisionAt=out.get("at"),
                trace=digest(r),
            )
        )
        if not ref:
            other = arms[seed, True, key]
            a, b = s["returned"], int(other["stop"] == "returned")
            pairs[co, key].update(
                n=1,
                wizard=a,
                substitute=b,
                delta=a - b,
                wizardOnly=a > b,
                substituteOnly=b > a,
                differentStop=r["stop"] != other["stop"],
                differentPay=len(r["paid"]) != len(other["paid"]),
            )
        if door == "cue":
            question = warnings.question(r)
            if question:
                later.append(dict(grid=mode, role=role, arm=key, seed=seed, **question))
        if door:
            prior = arms[seed, ref, key.replace(door + "-", "haze-", 1)]
            delta = s["returned"] - int(prior["stop"] == "returned")
            locations[co, role, key].update(
                n=1,
                body=prior["stop"] == "returned",
                door=s["returned"],
                gains=delta > 0,
                losses=delta < 0,
                changedListener=[e["who"] for e in prior["log"]["signals"]]
                != [e["who"] for e in log["signals"]],
            )
        if _phase == "song" and not gift:
            old = arms[seed, ref, key.removeprefix("haze-")]
            current = s["returned"]
            before = int(old["stop"] == "returned")
            climate[co, role, key].update(
                n=1,
                before=before,
                now=current,
                newlyBack=current > before,
                lost=current < before,
                changedAlarm=(
                    out.get("method") != (old["log"]["alarm"] or {}).get("method")
                ),
                sightOnly=sum(z["fog"]["other"] is not None for z in log["looks"]),
                addedOutboundSeconds=r["initial"]["start"] - old["initial"]["start"],
            )
        if gift:
            other = arms[seed, ref, key.replace("-" + gift, "", 1)]
            delta = s["returned"] - int(other["stop"] == "returned")
            grant = r["gift"]
            t = grant["spent"] or {}
            decisions.append(
                {
                    "grid": mode,
                    "role": role,
                    "cohort": co,
                    "seed": seed,
                    "arm": key,
                    "spentOn": t.get("skill"),
                    "roll": t.get("die"),
                    "original": t.get("original"),
                    "total": t.get("total"),
                    "dc": t.get("dc"),
                    "before": other["stop"],
                    "after": r["stop"],
                    "delta": delta,
                    "unused": int(not t),
                }
            )
            dice[co, role, key].update(
                n=1,
                without=other["stop"] == "returned",
                withGift=s["returned"],
                more=delta > 0,
                less=delta < 0,
                converted=s["changedCheck"],
                held=s["unspent"],
                early=s["onHide"],
                pick=s["onPick"],
            )
        if magic:
            other = arms[seed, ref, key.replace("-veil", "")]
            a, b = s["returned"], int(other["stop"] == "returned")
            effects[co, role, key].update(
                n=1,
                ordinary=b,
                invisible=a,
                more=a > b,
                less=a < b,
                paid=s["spent"],
                unusedApproach=s["spentBeforeWest"],
                bothReached=bool(log["west"] and other["log"]["west"]),
            )
    summary = [
        dict(
            grid=mode,
            cohort=group,
            role="substitute" if ref else "wizard",
            arm=key,
            **v,
        )
        for (group, ref, key), v in sorted(stats.items())
    ]
    return {
        "cases": detail,
        "later": later,
        "common": common,
        "spending": decisions,
        "sounds": [
            dict(grid=mode, cohort=co, role=role, arm=arm, **v)
            for (co, role, arm), v in sorted(locations.items())
        ],
        "haze": [
            dict(grid=mode, cohort=co, role=role, arm=arm, **v)
            for (co, role, arm), v in sorted(climate.items())
        ],
        "summary": summary,
        "teams": [
            dict(grid=mode, cohort=co, arm=arm, **v)
            for (co, arm), v in sorted(pairs.items())
        ],
        "inspiration": [
            dict(grid=mode, cohort=co, role=role, arm=arm, **v)
            for (co, role, arm), v in sorted(dice.items())
        ],
        "spell": [
            dict(grid=mode, cohort=co, role=role, arm=arm, **v)
            for (co, role, arm), v in sorted(effects.items())
        ],
    }


def render(index, series):
    batches = store.pairs(index, series)

    def review(mode, key, values):
        audit.replay(mode, key[1], *values)

    select = grid.choose(batches, review)
    data = defaultdict(list)
    for m, v in batches.items():
        if m in select["quarantined"]:
            continue
        for group, table in aggregate(m, v).items():
            data[group].extend(table)
    result = {
        "inputs.json": encode(index),
        "odds.csv": csv(cove_check_odds.exact()),
        **store.pack(series),
        **{n + ".csv": csv(rows) for n, rows in data.items()},
    }
    result["summary.json"] = encode(
        {
            "rankEligible": False,
            "scope": "B6-to-cove-or-contact",
            "grid": select,
            "episodes": {
                k: sum(len(v) for t, v in series.items() if t[0] == k)
                for k in store.PHASES
            },
            "openings": len({r["seed"] for group in series.values() for r in group}),
            "programs": {
                n: sha((HERE / n).read_bytes())
                for n in (
                    "cove_watch_store.py",
                    "cove_watch_report.py",
                    "cove_watch_audit.py",
                    "cove_detection.py",
                    "cove_check_odds.py",
                    "cove_warnings.py",
                    "cove_routes.py",
                    "grid_policy.py",
                    "grid_audit.py",
                    "harbor_matching.py",
                )
            },
            "files": {n: sha(v) for n, v in result.items()},
        }
    )
    return result


def verify(path=PUBLIC):
    out = render(json.loads((path / "inputs.json").read_bytes()), store.restore(path))
    require(
        set(out) == {v.name for v in path.iterdir()}
        and all((path / n).read_bytes() == v for n, v in out.items()),
        "changed report",
    )
    return json.loads(out["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path, nargs=6)
    args = p.parse_args()
    if args.generate:
        a, b, c, d, e, path = args.generate
        require(
            not path.exists() and not path.resolve().is_relative_to(ROOT),
            "new external folder required",
        )
        result = render(*store.read(a, b, c, d, e))
        for key, value in result.items():
            write(path / key, value)
        meta = json.loads(result["summary.json"])
    else:
        meta = verify()
    print(meta["grid"], meta["openings"], meta["episodes"])
