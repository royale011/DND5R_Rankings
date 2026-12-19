"""Count possible follow-up decisions without inventing an extra payment or recovery."""

from .field_profiles import require


def observe(row, r):
    f = r["route"]
    q = f["deep"]
    calls = q["call"]
    records = q["records"]
    exhausted = [
        a
        for a in records
        if not a["view"]["charges"]
        and not a["view"]["buffer"]
        and a["view"]["hp"] <= a["view"]["peak"]
    ]
    window = exhausted[0] if exhausted else None
    more = []
    if window:
        when = window["at"]
        more = [
            v
            for v in f["watch"]
            if v["hit"] and (v["at"] > when or v["at"] == when and f["join"]["first"])
        ]
        require(
            f["before"]["identity"].startswith("Druid") and f["after"][0] > 0,
            "no first-level slot",
        )
    fatal = next(
        (item for item in f["watch"] if item["hit"] and not item["hit"]["after"]), None
    )
    if fatal:
        require(
            f["outcome"] == "down"
            and all(
                item["at"] < fatal["at"]
                or item["at"] == fatal["at"]
                and f["join"]["first"]
                for item in records
            ),
            "act after collapse",
        )
    if calls:
        require(
            not f["hides"]
            or all(a["at"] >= calls["at"] for a in f["hides"] if a["i"] == 45),
            "cry after re-hiding",
        )
    return {
        **{k: row[k] for k in ("grid", "batch", "team", "seat", "plan", "seed", "arm")},
        "turns": len(records),
        "maxLoss": max((a["view"]["peak"] for a in records), default=0),
        "sawPost": int(any(a["view"]["seen"] is not None for a in records)),
        "urgentNoUses": int(bool(window)),
        "firstWindow": window["from"] if window else "",
        "slotOne": f["after"][0] if window else "",
        "furtherHits": len(more) if window else "",
        "laterAlert": row["alert"] if window else "",
        "cry": int(bool(calls)),
        "shore": row["heard"],
        "vaultOnly": row["vaultOnly"],
        "down": row["down"],
        "drop": f["i"] if fatal else "",
        "lastViewHP": records[-1]["view"]["hp"] if fatal and records else "",
        "calledBeforeDown": int(bool(calls and fatal)),
        "heardBeforeDown": int(bool(fatal and row["heard"])),
        "alreadyOut": int(bool(fatal and row["early"])),
        "holdsReport": int(bool(f["course"]["book"]["stamp"] and fatal)),
    }
