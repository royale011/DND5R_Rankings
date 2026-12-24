"""Reopen the original four PCs. The duty schedule and midnight observer remain authoritative."""

from pathlib import Path

from . import reacquire_replay as run
from . import watchhouse_gate as duty
from . import watchhouse_street as street
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .watchhouse_audit import CODE

HERE = Path(__file__).parent


def build(root, music):
    parent = duty.build(root, music)
    require(parent.name == CODE["grasp" if music else "none"], "wrong duty edition")
    source = opened(parent)
    extra = (HERE / "reacquire_account.js.inc").read_text()
    if not music:
        extra = "  const gift=null;\n" + extra
    change(
        source,
        "museum.mjs",
        [
            ("  const room=cases(", extra + "\n  const room=cases("),
            (
                "watchDuty:{dutyLog,detainedAt",
                "foot:balance(),watchDuty:{dutyLog,detainedAt",
            ),
        ],
    )
    return seal(root / "museum-code", source)


def driver(music):
    return duty.driver(music).replace(
        "watchDuty:r.watchDuty,", "foot:r.foot,watchDuty:r.watchDuty,"
    )


def bind(q, x, r):
    fresh = street.extend(q, r)
    wear, rush, _ = run.carry_in(x)
    events = [e for e in r["actions"] if e[1] in ("dash", "give", "spend", "found")]
    fresh["expedition"]["effort"] = {"start": [*rush, *wear], "events": events}
    return fresh


def verify(r, q, body, address, stamp):
    require(
        body["edition"] == address
        and body["driver"] == stamp
        and not body["rankEligible"]
        and not body["dead"],
        "foreign activity",
    )
    now = q["expedition"]
    foot = body["foot"]
    orders = now["effort"]["events"]
    require(
        len(orders) == foot["eventNumber"]
        and foot["counts"] == r["rush"] + r["wear"]
        and r["regained"] == foot["resumed"]
        and foot["speed"] == [30 - 5 * a for a in r["wear"]],
        "lost effort",
    )
    earlier = body.get("gift")
    late = foot["streetGift"]
    require(
        bool(earlier) == ("song" in now)
        and bool(late) == bool(r["grants"])
        and foot["remaining"] == 3 - bool(earlier) - r["grants"],
        "wrong stock",
    )
    for j, token in enumerate([earlier, late], 1):
        if token:
            initial = now["song"]["roll"] if j == 1 else None
            paid = [e for e in r["help"] if e[2] == j]
            require(
                len(paid) + bool(initial) <= 1
                and token["spent"] == (paid[0] if paid else initial),
                "reused d6",
            )
    events = body["transitions"]

    def rows(verb):
        return [e for e in events if e[2] == verb]

    egg = "murkmire-egg"
    delivered = r["release"] + 54
    require(
        rows("recover-egg")
        == [[r["release"] + 6, "two", "recover-egg", [[egg, "street", "two"]]]]
        and rows("receipt")
        == [[delivered, "two", "receipt", [[egg, "quill-room", "recipient"]]]]
        and body["stone"]["holder"] == body["box"]["holder"] == "recipient"
        and body["stone"]["at"] == body["receiver"]["at"] == "quill-room",
        "lost handoff",
    )
    award = body["award"]
    clear = r["stop"] == "clear"
    require(
        not award["rankEligible"]
        and award["event"]
        and award["handoff"] == 75
        and award["free"] == (25 if clear else None)
        and award["total"] == (100 if clear else None)
        and body["at"] == (21600 if clear else max(delivered, r["at"]))
        and body["night"]["terminal"] == clear
        and not body["night"]["held"],
        "unverified exit",
    )
    for row in body["body"]:
        require(
            row[2] > 0 and (not clear or row[1] in ("street", "side", "quill-room")),
            "unaccounted participant",
        )
    return [body["body"][-1], foot, body["at"], award["handoff"], award["free"]]
