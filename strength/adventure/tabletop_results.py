"""Compare the same initial assignments under different policies, without selecting on success."""

from collections import defaultdict

from . import signal_tables, wing_report
from . import tabletop_panel as panel
from .field_profiles import require


def status(mode, m, job, raw):
    roster = job[3]
    seed = job[-1]["world"]["seed"]
    f = panel.opening(raw)
    probe = panel.scout(raw)
    z = raw.get("rescue")
    trip = raw.get("trip")
    visit = raw.get("visit")
    fixed = roster == "fixed"
    own = mode == "bard"
    kind = job[2]
    report = bool(trip and trip["image"]) if own else signal_tables.bearing(raw)
    end = probe["outcome"] if probe else f["stop"]
    stats = wing_report.count("bard" if own else "transfer", raw)[1] if visit else {}
    require(not visit or report and fixed, "unavailable information or courier")
    profile = probe and probe["lookout"]
    watched = bool(
        profile
        and any(t["action"] == "search" for w in profile["windows"] for t in w["turns"])
    )
    deep = (probe or {}).get("join")
    beyond = bool(deep and not own and end == "down")
    return {
        "grid": m,
        "seed": seed,
        "split": "check" if seed >= 350000000 else "prior",
        "team": roster,
        "seat": job[0],
        "plan": job[1],
        "style": kind,
        "first": int(f["stop"] == "returned"),
        "quick": int(panel.quick(f)),
        "inspected": int(watched),
        "flight": int(bool(probe)),
        "inner": int(bool(deep)),
        "deepDown": int(beyond),
        "alert": int(bool(z)),
        "information": int(report) if mode != "plain" else "",
        "contact": stats.get("contact", 0) if fixed else "",
        "installed": stats.get("installed", 0) if fixed else "",
        "stage": visit["after"]["stage"] if stats.get("contact") else end,
        **assistance(z, raw, mode),
    }


def assistance(z, raw, mode):
    if not z:
        return {k: 0 for k in RATES} | {k: "" for k in DETAILS}
    scout, helper = z["people"]
    news = z["news"]
    cue = z["mail"]["cue"]
    signals = news["observations"]
    known = [(e["at"], e["kind"]) for e in signals if not e["public"]]
    response = news["orders"]
    at = response[0]["at"] if response else ""
    fall = next((e for e in signals if e["kind"] == "fall"), None)
    answer = (
        min([t for t, k in known if k == "request"] + [z["mail"]["order"]["limit"] - 6])
        + 6
    )
    call = news["events"][0]
    seen = z["aid"]["bark"]
    located = next((e for e in seen if e["op"] == "sight"), {})
    return {
        "heard": int(call["audible"]),
        "clash": int(any(e["audible"] for e in news["events"][1:])),
        "signal": int(any(k == "request" for t, k in known)),
        "sent": int(bool(cue)),
        "left": int(bool(response)),
        "early": int(bool(response and at < answer)),
        "fall": int(bool(fall)),
        "spotted": int(bool(located)),
        "coverage": int(any(e["op"] == "veil" for e in seen)),
        "healed": int(any(e["op"] == "heal" for e in seen)),
        "paid": len(z["costs"]),
        "exit": int(signal_tables.home(scout)),
        "rescuer": int(signal_tables.home(helper)),
        "lost": int(not signal_tables.home(scout)),
        "risk": int(not signal_tables.home(helper)),
        "died": int(scout["dead"]) + int(helper["dead"]),
        "ownRecovery": int(
            any(
                e["op"] == "save" and e["id"] == scout["id"] and e["face"] == 20
                for e in seen
            )
        ),
        "post": z["status"],
        "notice": min(known)[1] if known else "",
        "limit": z["mail"]["order"]["limit"],
        "alarmAt": call["at"],
        "heardFeet": call["range"],
        "pathFeet": call["feet"],
        "ordered": at,
        "oldDue": answer,
        "sawAt": located.get("at", ""),
        "sawFrom": located.get("from", ""),
        "where": located.get("found", ""),
        "renewed": int(
            bool(
                mode == "scout"
                and raw["visit"]
                and raw["visit"]
                .get("first", raw["visit"])["prior"]["next"]
                .get("renewal")
            )
        ),
    }


RATES = [
    "heard",
    "clash",
    "signal",
    "sent",
    "left",
    "early",
    "fall",
    "spotted",
    "coverage",
    "healed",
    "paid",
    "exit",
    "rescuer",
    "lost",
    "risk",
    "died",
    "ownRecovery",
    "renewed",
]
DETAILS = [
    "post",
    "notice",
    "limit",
    "alarmAt",
    "heardFeet",
    "pathFeet",
    "ordered",
    "oldDue",
    "sawAt",
    "sawFrom",
    "where",
]


def key(row):
    return tuple(row[k] for k in ("grid", "team", "seat", "plan", "seed"))


def count(rows, fields, metrics):
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row[k] for k in fields)].append(row)
    totals = []
    for keys, group in sorted(groups.items()):
        require(len(group) == len({r["seed"] for r in group}), "duplicate opening")
        output = dict(zip(fields, keys, strict=True), n=len(group))
        for col in metrics:
            values = [r[col] for r in group if r[col] != ""]
            require(not values or len(values) == len(group), "mixed scope")
            output[col] = sum(values) if values else ""
        totals.append(output)
    return totals


def cohorts(base, variants):
    paired = []
    rows = []
    for k, x in sorted(base.items()):
        m, team, _role, _plan, seed = k
        ref = (m, team, "Ref", "owl" if team == "fixed" else "plain", seed)
        for arm in panel.ALL:
            row = variants.get((k, arm), x)
            control = variants.get((ref, arm), base[ref])
            y = base[ref]
            scope = "installed" if team == "fixed" else "first"
            delta = row[scope] - control[scope]
            original = x[scope] - y[scope]
            rows.append({**row, "style": arm, "executedAs": row["style"]})
            paired.append(
                {
                    **{
                        n: row[n]
                        for n in ("grid", "team", "split", "seat", "plan", "seed")
                    },
                    "style": arm,
                    "scope": scope,
                    "own": row[scope],
                    "reference": control[scope],
                    "net": delta,
                    "gain": int(delta > 0),
                    "loss": int(delta < 0),
                    "base": original,
                    "shift": delta - original,
                    "improved": int(delta > original),
                    "worse": int(delta < original),
                    "departureShift": row["left"] - x["left"],
                    "costShift": row["paid"] - x["paid"],
                    "lossShift": row["lost"] + row["risk"] - x["lost"] - x["risk"],
                    "different": int(
                        any(
                            row[k] != x[k]
                            for k in (
                                "stage",
                                "ordered",
                                "information",
                                "installed",
                                *RATES[4:],
                            )
                        )
                    ),
                }
            )
    header = ["grid", "team", "split", "seat", "plan", "style"]
    totals = count(
        rows,
        header,
        [
            "first",
            "quick",
            "inspected",
            "flight",
            "inner",
            "deepDown",
            "alert",
            "information",
            "contact",
            "installed",
        ]
        + RATES,
    )
    diff = count(
        paired,
        [*header, "scope"],
        [
            "own",
            "reference",
            "net",
            "gain",
            "loss",
            "base",
            "shift",
            "improved",
            "worse",
            "departureShift",
            "costShift",
            "lossShift",
            "different",
        ],
    )
    require(
        all(
            r["n"] == 64
            and r["own"] - r["reference"] == r["net"] == r["gain"] - r["loss"]
            and r["shift"] == r["net"] - r["base"]
            for r in diff
        ),
        "different trials",
    )
    return rows, paired, totals, diff
