"""Paired timing checks. An announced duty, a local observation and a paid return are distinct."""

import sys
from pathlib import Path

from . import duty_gear as kit
from . import duty_run as trial
from . import fork_audit as audit
from .chain_catalog import require
from .ritual_trials import load, record
from .validation import digest, verify_bundle

f = trial.f
v = trial.old.c.v
CLOCKS = ("plain", "handover", "late", "quarter", "carried")


def key(x):
    return audit.addr(x)


def tag_for(label, side, level, plan):
    suffix = label.rsplit("-", 1)[-1]
    return label if plan == "night" else f"split-scout-{side}-{level}-{suffix}"


def pairs(home, root):
    for tag, s, l, plan, k, cohort in trial.old.tasks(home):
        updated = load(root / "gear", tag_for(tag, s, l, plan))
        require(
            len(updated) == len(cohort)
            and all(y["q"] == dict(x["q"], duty="plain") for x, y in zip(cohort, updated, strict=True)),
            "missing pickup",
        )
        yield tag, s, l, plan, k, cohort, updated


def additional(rows):
    return [x for x in rows if kit.double(x)]


def run(home, root, n):
    require(1 <= n <= 16, "physical")
    out = root / "renewed"
    out.mkdir(exist_ok=True, parents=True)
    codes = load(root / "gear", "links")
    for tag, s, l, plan, k, cohort, updated in pairs(home, root):
        code = codes["times-" + k]
        folder = root / "gear" / "programs" / code
        verify_bundle(folder, code)
        for mode in ("handover", "late", "quarter"):
            old = additional(trial.choose(updated, mode))
            qs = [dict(x["q"], duty=mode) for x in old]
            item = mode + "-" + tag
            if not (out / (item + ".gz")).exists():
                record(out, item, f.engine.run_block(folder, qs, n) if qs else [])
            rows = load(out, item)
            require([x["q"] for x in rows] == qs, "different equipment")
            if rows:
                print(item, len(rows), digest(rows), flush=True)
        verify_bundle(folder, code)


def verify_order(mode, base, y):
    q = y["q"]
    require(q["duty"] == mode and y["rankEligible"] is False and q == dict(base["q"], duty=mode), "branch")
    desk = y.get("open")
    events = desk["evidence"] if desk else y["checks"]
    require((desk["contact"] if desk else y["contact"]) == base["contact"], "anticipation")
    if mode == "plain":
        require(not events, "no roster")
        return
    w = v.wave(base)
    if mode == "handover":
        due = [11 * 3600] if q["route"] == "split" else [11 * 3600, 35 * 3600]
        require(len(events) == len(due), "missing negative watch")
    else:
        require(len(events) == 1 and w["asked"], "no mission")
        order = events[0]["order"]
        who = "guard-a" if w["asked"] == 4 else "pool-b"
        stationed = "guard-b" if who == "guard-a" else "courier"
        given = next(t["at"] for t in w["movement"] if t["id"] == who)
        require(
            order["expected"] == who
            and order["observer"] == stationed
            and order["issued"] == given
            and all(t["id"] != stationed for t in w["plan"]),
            "nobody remained to take a report",
        )
        require(
            order["kind"] == "missing" and order["post"] == "h3" and order["grace"] == 0, "check-in contract"
        )
        due = [given + (900 if mode == "quarter" else 21600)]
    for i, (tick, event) in enumerate(zip(due, events, strict=True)):
        order = event["order"]
        require(
            event["allowed"] and event["reason"]["at"] == order["due"] == tick and order["issued"] <= tick,
            "start",
        )
        if mode == "handover":
            require(
                order["observer"] == "guard-b" and order["kind"] == "handover" and order["issued"] == 0,
                "not preannounced",
            )
        origin = event["from"]
        require(origin == ("h8" if order["observer"] == "guard-b" else "h7"), "off site")
        route = [
            ("h8", "h7", 12),
            ("h7", "threshold", 60),
            ("threshold", "threshold", 60),
            ("threshold", "h7", 60),
            ("h7", "h8", 12),
            ("h8", "h8", 6),
        ]
        if origin == "h7":
            route = route[1:] + [route[0]]
        elapsed = tick
        expected = []
        for a, b, seconds in route:
            elapsed += seconds
            expected.append((a, b, elapsed))
        steps = event["actions"]
        actual = [(z["from"], z["to"], z["at"]) for z in steps]
        if event["status"] == "contact-open":
            require(
                desk
                and not event.get("reported")
                and steps[-1]["blocked"]
                and desk["at"] == steps[-1]["at"]
                and actual == expected[: len(actual)]
                and "threshold" in desk["site"]
                and "objectives" not in y,
                "continued past encounter",
            )
            return
        require(actual == expected and not any(t.get("blocked") for t in steps), "cost")
        report = next(when for a, b, when in actual if a == b == "h8")
        require(event["reported"] == report and event["checked"] == report - 78, "unpaid warning")
        if i + 1 < len(events):
            require(
                not event["vacant"]
                and event["status"] == "unconfirmed"
                and event["checked"] < base["contact"]["at"],
                "inferred breach from time",
            )
        else:
            require(
                base["exit"]["at"] < event["checked"] < base["west"]["at"]
                and event["vacant"]
                and not any(r["hp"] for r in v.op(base)["end"]["enemies"])
                and y["chiefState"]["warned"]
                and event["status"] == ("already-warned" if base["chiefState"]["warned"] else "new-warning")
                and (event["first"] < report) == base["chiefState"]["warned"]
                and event["first"] <= report,
                "unconfirmed inspection",
            )
    if not desk:
        for _, e in y["roomLog"]:
            if e.get("action") == "inner-entry":
                require(e["warned"] and e["active"].count("guard-b") == 1, "wrong defense")


def same_terms(x, y):
    return all(
        x.get(k) == y.get(k)
        for k in (
            "cargo",
            "cut",
            "exit",
            "h6",
            "parley",
            "guide",
            "delivered",
            "chiefState",
            "crew",
            "roomLog",
            "cost",
            "move",
            "legs",
            "obstacles",
            "contact",
            "marks",
            "road",
            "roadFacts",
        )
    )


def observe(y):
    if "open" in y:
        return ("contact-open", None, None)
    return (audit.outcome(y), y["delivered"], audit.status(y))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
