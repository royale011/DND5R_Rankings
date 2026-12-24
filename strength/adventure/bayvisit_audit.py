"""Reconcile knowledge, occupancy and custody with independently computed deadlines."""

from . import bayvisit_window as schedule
from .chain_catalog import require


def timings(method, case, q, b):
    visit = schedule.CASES[case]
    e = q["expedition"]
    guide = e["prep"]["agent"]
    record = b["storage"]
    events = record["events"]
    holder = record["at"]["holder"]
    require(
        guide in ("examined", "one") and e["prep"]["runner"] == "three",
        "different assignment",
    )

    def times(verb):
        return [x[0] for x in events if x[1] == verb]

    def once(verb):
        entries = times(verb)
        require(len(entries) <= 1, "duplicate " + verb)
        return entries[0] if entries else None

    def ownership(verb):
        return [t for t in b["transitions"] if t[2] == verb]

    label, ac, incident = schedule.predict(method, visit)
    expect = schedule.schedule(method, visit)
    require(
        e["storage"]
        == {
            "visit": visit.packet() if visit else None,
            "notice": visit.report() if visit else None,
            "method": method,
        },
        "changed outside input",
    )
    require(
        once("check-shift") == 6906
        and record["heard"] == ((visit.report() if visit else None) or {"until": None}),
        "unearned schedule",
    )
    looks = [(t, k == "occupied") for t, k, _ in events if k in ("occupied", "quiet")]
    require(
        looks == list(expect.looks) and times("examine-bay") == [t for t, _ in looks],
        "read the future",
    )
    require(
        record["lastLook"] == {"at": looks[-1][0], "busy": looks[-1][1]},
        "wrong disclosure",
    )
    if visit:
        require(
            once("fetch") == visit.arrival or once("threshold") == visit.arrival,
            "invisible visitor",
        )
        if once("threshold"):
            require(not once("collected") and not once("supplies"), "third occupant")
        if once("departed"):
            require(once("departed") == visit.end, "early clearance")
    else:
        require(
            not record["contacts"] and not times("fetch") and not times("threshold"),
            "invented worker",
        )
    if method == "cache":
        drop = once("stage-suit")
        require(
            drop
            == once("fetch-suit") + 6
            == once("leave-bay") - 6
            == once("tell-site") - 12
            and drop < 3600,
            "not a paid stash",
        )
        require(
            ownership("stage-suit")
            == [[drop, guide, "stage-suit", [["studded", "bay", None]]]],
            "armor not left",
        )
    else:
        require(not times("stage-suit"), "loose armor created")
    if once("collected"):
        require(
            method == "cache"
            and visit
            and visit.notices != "supplies"
            and once("collected") == visit.arrival + 6
            and holder == "supply-worker"
            and (not expect.entered or once("collected") <= expect.entered),
            "stole worn gear",
        )
    if label in ("blocked", "contact"):
        require(
            b["route"]["why"] == label
            and not any(ownership(op) for op in ("receipt", "roof-step", "recover-egg"))
            and all(
                b["award"][k] is None for k in ("handoff", "free", "total", "event")
            ),
            "late credit",
        )
        if label == "contact":
            require(
                record["contact"]["at"] == incident == b["at"]
                and b["dead"]["status"] == "staff-contact"
                and not b["night"]["held"],
                "notice treated as arrest",
            )
        else:
            require(
                record["contact"] is None
                and not times("enter-bay")[int(method == "cache") :]
                and b["at"] < 7200,
                "locked route continued",
            )
    else:
        require(
            record["contact"] is None
            and b["route"]["why"] == "route observation"
            and once("take-post") == expect.posted < 7200
            and record["armor"] == e["actualArmor"] == ac
            and b["gate"]["fixed"]
            and b["gate"]["clearance"],
            "invalid handoff time",
        )
        if ac == 15 and method == "exchange":
            h = expect.handed
            require(
                times("enter-bay") == [h - 18, h - 12]
                and once("fetch-suit") == h - 6
                and once("hand-suit") == h
                and once("leave-bay")
                == h + 6
                == expect.guide_exit
                == expect.posted - 60,
                "late transfer",
            )
            require(
                ownership("hand-suit")
                == [[h, guide, "hand-suit", [["studded", "bay", "three"]]]],
                "armor left unattended",
            )
        elif ac == 15:
            require(
                method == "cache"
                and once("recovered") == 7206
                and not times("collected"),
                "missing armor",
            )
        else:
            require(not once("fit-suit"), "two AC formulas")
        if ac == 15:
            require(
                once("fit-suit") == (7266 if method == "cache" else 7260)
                and record["fitted"]
                and holder == "three"
                and record["at"]["at"] == b["body"][-1][1],
                "unworn armor",
            )
        elif method == "cache":
            require(
                once("absent") == 7206 and holder == "supply-worker",
                "missing kit was copied",
            )
        else:
            require(holder == "loan-bag", "unavailable gear used")
    if method == "spell":
        require(
            b["ward"]["remaining"] == 1
            and b["ward"]["payment"] == [["three", 6, 1]]
            and b["body"][0][3][0] == 1,
            "unpaid spell",
        )
    elif q["subject"] == "Wizard":
        require(b["body"][0][3][0] == 2, "retroactive armor")
    return {
        "outcome": label,
        "armor": record["armor"],
        "enters": expect.entered,
        "look": looks[0][0],
        "checks": len(looks),
        "vacant": next((t for t, busy in looks if not busy), None),
        "left": once("leave-bay"),
        "dropped": once("stage-suit"),
        "given": once("hand-suit"),
        "post": once("take-post"),
        "worn": once("fit-suit"),
        "identified": incident,
        "found": once("collected"),
        "threshold": once("threshold"),
        "soldier": int(bool(b["night"]["held"])),
    }
