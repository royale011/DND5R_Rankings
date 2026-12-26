"""A crew can lose a traveller without losing custody of either jewel."""

import json

from . import attempt_coast as coast
from . import attempt_delivery as delivery
from . import attempt_follow as follow
from . import grid_policy as grid
from .field_profiles import require
from .validation import digest, verify_bundle


def name(mode, ref):
    return f"{mode}-{int(ref)}-village"


def read(path, groups, series):
    signature, records = json.loads((path / "sealed.json").read_bytes())
    require(signature == digest(delivery.label()), "unverified delivery plan")
    traces = []
    for (m, ref, uid, *_), spec in zip(groups, records, strict=True):
        mode, control, parent, program, queries, answers = spec
        require((m, ref, uid) == (mode, control, parent), "different source")
        verify_bundle(path / program, program)
        data = json.loads((path / (program + ".json")).read_bytes())
        require(digest(data) == answers, "different final journey")
        series[name(m, ref)] = data
        files = json.loads((path / program / "manifest.json").read_bytes())
        updates = {k: v for k, v in files.items() if groups[len(traces)][6].get(k) != v}
        traces.append([program, queries, answers, updates])
    return {"plan": delivery.label(), "runs": traces}


def roster(index, base, series):
    records = index["village"]
    require(records["plan"] == delivery.label(), "different victory policy")
    expected = {
        follow.identifier(x)
        for group, rows in series.items()
        if group.endswith(("-first", "-after"))
        for x in rows
        if delivery.won(x)
    }
    result = {}
    for (m, ref), spec, control in zip(
        base, index["groups"], records["runs"], strict=True
    ):
        key, queries, answers, changed = control
        _, _, jobs, rows = base[m, ref]
        subset = [
            q
            for q, r in zip(jobs, rows, strict=True)
            if follow.identifier(r) in expected
        ]
        data = series[name(m, ref)]
        require(
            digest(subset) == queries
            and digest(data) == answers
            and len(data) == len(subset) == len(expected)
            and set(changed)
            == {
                "contest_rounds.mjs",
                "contest_observer.mjs",
                "contest_day.mjs",
                "reach_scene.mjs",
                "storm_cove_policy.mjs",
            }
            and changed["contest_rounds.mjs"] == spec[-1]["contest_rounds.mjs"]
            and digest({**spec[6], **changed}) == key,
            "unpaired victory",
        )
        paths = {follow.identifier(r): r for r in data}
        require(set(paths) == expected, "changed victory selection")
        result[m, ref] = paths
    return result


def inspect(mode, before, r):
    # Each earlier event, including all unsuccessful Medicine checks, all
    # death saves, and the recovery clock is still part of the same action.
    x = r["stopEvidence"]
    extra = {"extended", "partial", "offers", "returners"}
    a = before["stopEvidence"]

    def strip(receipt):
        return {k: v for k, v in receipt.items() if k not in extra}

    if not x["partial"]:
        require(
            {**before, "stopEvidence": strip(a)} == {**r, "stopEvidence": strip(x)},
            "unrelated branch changed",
        )
        return
    b = before["battle"]
    raid = coast.scene.raid
    previous = b["ending"]
    require(
        delivery.won(before)
        and previous["reason"] == "victory, unconfirmed casualty recovery"
        and a["boundaries"][0] == x["boundaries"][0]
        and len(x["boundaries"]) == 1
        and r["battle"]
        == {
            **b,
            "ending": {
                "at": x["boundaries"][0]["at"],
                "reason": "all defenders defeated",
            },
            "status": "cleared",
        }
        and a["examined"] == x["examined"],
        "unverified combat prefix",
    )
    fixed = set(before) - {
        "battle",
        "gap",
        "paid",
        "port",
        "reach",
        "road",
        "slots",
        "stopEvidence",
        "travel",
        "vane",
        "worldAt",
    }
    require(
        set(r) == set(before)
        and all(r[k] == before[k] for k in fixed)
        and not r["gap"]
        and r["vane"] is True
        and r["paid"][: len(before["paid"])] == before["paid"]
        and all(t[2] == "Dimension Door" for t in r["paid"][len(before["paid"]) :])
        and r["travel"][:2] == before["travel"]
        and len(before["travel"]) == 2
        and all(
            p[:6] == z[:6] and p[7:] == z[7:]
            for p, z in zip(x["people"], a["people"], strict=True)
        ),
        "new run lost costs or victims",
    )
    at = previous["at"]
    healthy = {p[0] for p in a["people"] if p[1] and not p[2]}
    require(
        all(p[6] == "B13-entry" and bool(p[2] or p[1]) for p in a["people"])
        and len(healthy) == 3
        and {"rogue", "wizard"} <= healthy
        and b["pilot"] == "warlock"
        and b["extra"] == "wizard",
        "missing carrier or wounded traveller",
    )
    c = b["combat"]
    positions = {e[0]: e[6] for e in c["final"]}
    crossed = set()
    carrier = None
    moved = None
    for t, payer, passenger, to, rank, feet, offset in r["travel"][2:]:
        grid.consistent(
            offset == [215, 380, 0]
            and coast.scene.grid.span(offset, mode) == feet <= 500,
            "unsupported return range",
        )
        require(
            to == "cove"
            and at < t < raid.NIGHT
            and payer in healthy - crossed
            and payer in ("warlock", "wizard")
            and rank >= 4,
            "wrong return",
        )
        crossed.add(payer)
        if passenger:
            require(
                passenger == "rogue"
                and passenger in healthy - crossed
                and payer == ("warlock" if "warlock" in healthy else "wizard"),
                "unfunded passenger",
            )
            offers = [z for z in x["offers"] if z[1] == "rogue" and z[0] <= t]
            require(
                offers
                and offers[-1][2] == payer
                and offers[-1][0] > r["travel"][0][0]
                and (payer == "warlock" or at + 6 <= offers[-1][0] <= t),
                "no new consent after loss",
            )
            grid.consistent(
                raid.distance(positions[payer], positions[passenger], mode) == 5,
                "unsupported passenger range",
            )
            crossed.add(passenger)
            carrier = payer
            moved = t
        else:
            require(
                payer == "wizard" and "cleric" not in healthy, "unproved solo return"
            )
    require(
        crossed == healthy - {"cleric"}
        and set(x["returners"]) == crossed
        and {p[0] for p in x["people"] if p[6] in ("square", "vane")} == crossed
        and len(r["road"]) == len(crossed)
        and {p[0] for p in r["road"]} == crossed
        and all(moved <= s < raid.NIGHT and u == s + 7200 for _, s, u, _ in r["road"]),
        "passenger left behind or free travel",
    )
    change = {"departedBy": carrier} if carrier != b["pilot"] else {}
    require(
        r["reach"]
        == {
            **before["reach"],
            "closed": True,
            "alert": {**before["reach"]["alert"], "departed": moved, **change},
        },
        "rewritten alert",
    )
    _, start, finish, _ = next(p for p in r["road"] if p[0] == "rogue")
    for i, item in enumerate(r["port"]["items"]):
        history = before["port"]["items"][i]["custody"]
        require(
            item["custody"][: len(history)] == history
            and item["by"] == "rogue"
            and (item["departure"], item["completed"]) == (start, finish)
            and finish <= item["mounted"] <= r["worldAt"]
            and any(
                e[1:] == [moved, "cast:Dimension Door", "cove", "rogue"]
                for e in item["custody"]
            ),
            "changed delivery",
        )
    raid.check_payment(r)
    proof = coast.scene.field_proof(r)
    raid.check_items(r, relief={**proof, "delivered": True, "couriers": {"rogue"}})
    coast.medical(r)
