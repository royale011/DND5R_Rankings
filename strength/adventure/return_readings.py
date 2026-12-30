"""Check both clocks on the same history. Possession still requires later delivery."""

import json
from collections import defaultdict

from . import aid_checks as aid
from . import course_evidence as inspect
from . import return_clock as clock
from .field_profiles import require
from .live_pilot import ROOT
from .response_value import paired, reading
from .validation import digest

CUTS = ("installed", "departed", "held")


def check_item(item, number, start, limit, arrival):
    log = item["receipt"]
    times = {k: None for k in ("picked", "cove", "home", "mounted")}
    order = last = -1
    for i, (step, at, tag, place, holder) in enumerate(log):
        require(order < step and last <= at < limit, "stale or late custody")
        require(holder == ("rogue" if tag != "install" else None), "changed bearer")
        if i == 0:
            require(
                tag == "take" and place == ("B6-room", "B13-hoard")[number],
                "wrong gem origin",
            )
            times["picked"] = at
        if place == "cove":
            require(
                times["picked"] is not None and tag in ("move", "cast:Dimension Door"),
                "unproven removal",
            )
            times["cove"] = at
        if place == "square":
            require(
                tag == "journey"
                and times["cove"] is not None
                and start is not None
                and times["cove"] <= start
                and start + 7200 == at,
                "travel time",
            )
            times["home"] = at
        if tag == "install":
            require(
                place == "vane"
                and times["home"] is not None
                and i == len(log) - 1
                and at >= times["home"],
                "premature installation",
            )
            times["mounted"] = at
        order, last = step, at
    require(
        times["mounted"] == arrival and item == dict(times, receipt=log),
        "missing transfers",
    )


def compare_pair(early, late, job, arm):
    name = job["label"]
    n = job["world"]["seed"]
    for row, limit in ((early, clock.NIGHT), (late, clock.NIGHT + clock.TAIL)):
        c = row["clock"]
        require(
            (row["label"], row["seed"], c["nightAt"]) == (name, n, limit)
            and not row["gaps"]
            and row["rankEligible"] is False,
            "mixed conditions",
        )
        require(
            len(c["items"]) == len(row["installed"]) == 2
            and row["vane"] is all(t is not None for t in row["installed"]),
            "incomplete assignment",
        )
        for i, item in enumerate(c["items"]):
            check_item(item, i, c["leaving"], limit, row["installed"][i])
        # In this fixture all spell transactions (even the last return) are
        # witnessed by the native checker. No extra rest is added on the road.
        aid.aftermath(row, job)
        if row is early:
            aid.payments(row, arm)
        else:
            before, w = early["witness"], late["witness"]
            require(
                before["spells"] == [t for t in w["spells"] if t[-1] < clock.NIGHT]
                and before["rest"] == w["rest"]
                and before["book"] == w["book"]
                and before["offers"] == w["offers"],
                "past payments or preparation changed",
            )
            balance = {k: list(v) for k, v in before["stocks"].items()}
            for caster, spell, rank, t in w["spells"][len(before["spells"]) :]:
                require(
                    arm == "Warlock"
                    and caster == "warlock"
                    and spell == aid.DOOR
                    and rank == 5
                    and clock.NIGHT <= t < limit
                    and balance[caster][rank - 1] == 1
                    and all(item["cove"] == t for item in c["items"]),
                    "unproved post-cutoff payment",
                )
                balance[caster][rank - 1] -= 1
            require(balance == w["stocks"], "lost post-cutoff payment")
        inspect.preparations(row, job, "wizard")
        inspect.inspect_route(row, job, "wizard")
    a, b = early["clock"], late["clock"]
    require(
        all(a[k] == b[k] for k in ("firstActions", "firstTransfers"))
        and early["arrived"] == late["arrived"]
        and early["lost"] == late["lost"]
        and early["handover"] == late["handover"],
        "different history before night",
    )
    require(
        a["leaving"]
        == (
            b["leaving"]
            if b["leaving"] is not None and b["leaving"] < clock.NIGHT
            else None
        ),
        "retroactive departure",
    )
    for x, y in zip(a["items"], b["items"], strict=True):
        require(
            x["receipt"] == [event for event in y["receipt"] if event[1] < clock.NIGHT],
            "nonmatching custody",
        )
    both = late["vane"]
    strict = both and max(late["installed"]) < clock.NIGHT
    require(
        early["vane"] == strict
        and late["saved"] == (0 if job["policy"]["fire"]["decline"] else 3),
        "new deadline altered rescue or original verdict",
    )
    depart = both and b["leaving"] < clock.NIGHT
    held = both and all(item["picked"] < clock.NIGHT for item in b["items"])
    require(strict <= depart <= held, "invalid history")
    return {"installed": strict, "departed": depart, "held": held}


def comparison(series, index):
    chapter = json.loads((ROOT / aid.prior.BASE).read_bytes())["adventureData"][0][
        "data"
    ][1]["entries"][8]
    require(digest(chapter) == clock.SOURCE, "new deadline language")
    plans = clock.requests()
    require(
        index["plan"] == digest(plans)
        and index["rankEligible"] is False
        and set(index["arms"]) == set(clock.PARENTS),
        "deadline schedule",
    )
    results = defaultdict(lambda: defaultdict(list))
    for arm in clock.PARENTS:
        rows = series["deadline-" + arm]
        require(
            len(rows) == len(plans) and digest(rows) == index["arms"][arm]["records"],
            "unmatched deadlines",
        )
        for q, first, second in zip(plans[::2], rows[::2], rows[1::2], strict=True):
            variants = compare_pair(first, second, q, arm)
            for k, v in variants.items():
                parts = {"rescues/" + str(i): first["saved"] == 3 for i in range(1, 4)}
                results[q["label"], k][arm].append(
                    reading(
                        "2D",
                        10,
                        first["seed"],
                        q["label"] + "/" + k,
                        dict(parts, vane=v),
                    )
                )
    report = {}
    for (label, basis), runs in results.items():
        row = paired(runs["Ref"], runs["Warlock"])
        counts = {
            name: sum(dict(v.values)["vane"] for v in day) for name, day in runs.items()
        }
        report.setdefault(label, {})[basis] = dict(counts, **row["bounds"])
    return report
