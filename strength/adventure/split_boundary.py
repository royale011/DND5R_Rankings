"""What the retained party can demonstrate without choosing an enemy disposition."""

from . import contest_report as parent
from . import grid_audit as grid
from . import split_audit as audit
from .field_profiles import require
from .grid_policy import consistent
from .validation import digest

SHELTER = {"cove", "square", "vane"}
SPELL = "Dimension Door"
SCREEN_COLUMNS = [
    "rule",
    "policy",
    "seed",
    "stoppedAt",
    "latestWakeIfUndisturbed",
    "stable",
    "wizardSlots",
    "bardSlots",
    "eligible",
    "wizardFeet",
    "bardFeet",
    "latestCastWithinDay",
    "ifVoiceless",
]


def external(row):
    return {u[0] for u in row["slots"] if u[2] > 0 and not u[3] and u[6] in SHELTER}


def split(row):
    return len(row["travel"]) == 3 and len(external(row)) == 2 and row["vane"] is None


def packets(index, mode, control, watch):
    e = parent.edition
    root = e.get(parent.REF if control else parent.trials.WIZARD, mode)["edition"]
    base = next(g for g in index["base"]["groups"] if g["parent"] == root)
    if control:
        packet = next(
            g
            for g in index["substitute"]["groups"]
            if g["mode"] == mode and g["watch"] == watch
        )
    elif watch:
        packet = next(g for g in index["late"]["groups"] if g["mode"] == mode)
    else:
        packet = base
    return packet, base["native"]


def tracks(index, series, mode, control, watch):
    packet, _ = packets(index, mode, control, watch)
    rows = series[packet["edition"] + "-" + packet["plan"]]
    require(
        digest(rows) == packet["records"]
        and digest(packet["manifest"]) == packet["edition"],
        "modified preceding encounter",
    )
    result = {}
    for r in rows:
        if r["label"] != "replication":
            continue
        k = (r["battle"]["strategy"], r["seed"])
        require(
            r["mode"] == mode and k not in result and r["rankEligible"] is False,
            "not a paired opening",
        )
        result[k] = r
    return result


def screen(row, mode):
    """A conditional solo spell, not a rescue, confirmed escape or extra score."""
    b = row["battle"]
    if parent.outcome(row) != "stable" or external(row) or len(row["travel"]) != 2:
        return None
    require(
        all(p[2] == 0 and p[6] == audit.ROOM for p in row["slots"])
        and len(row["slots"]) == 4,
        "not four down",
    )
    finish = b["ending"]["at"]
    latest = finish + 4 * 3600
    left = {p[0]: p for p in row["slots"] if not p[3]}
    known = {p[1] for p in row["paid"] if p[2] == SPELL and p[3] >= 4 and p[0] < finish}
    final = {p[0]: p for p in b["combat"]["final"]}
    ready = []
    distances = []
    for actor in ("wizard", "warlock"):
        slots = sum(left[actor][5][3:]) if actor in left and actor in known else 0
        ready.append(slots)
        if slots:
            p = final[actor]
            require(not p[1] and not p[3] and not p[4], "unconfirmed survivor")
            feet = grid.span(grid.diff(p[-1], audit.HOME[actor]), mode)
            consistent(
                tuple(p[-1]) == audit.PADS[actor] and feet <= 500,
                "unproven hypothetical exit",
            )
            distances.append(feet)
        else:
            distances.append(None)
    return [
        mode,
        b["strategy"],
        row["seed"],
        finish,
        latest,
        len(left),
        *ready,
        sum(n > 0 for n in ready),
        *distances,
        bool(any(ready) and latest + 6 < audit.raid.NIGHT),
        0,
    ]


def same_history(row, origin, *, courier=False):
    require(
        all(
            row[k] == origin[k]
            for k in (
                "knowledge",
                "opening",
                "checks",
                "reach",
                "approach",
                "ready",
                "roster",
                "victims",
                "peer",
                "fire",
                "reference",
                "touch",
                "mode",
                "label",
                "seed",
            )
        )
        and row["travel"][:3] == origin["travel"][:3],
        "different route to the first return",
    )
    if "rally" in origin:
        require(
            row["rally"]["first"] == origin["rally"]["first"], "different rendezvous"
        )
    if courier:
        require(
            all(
                row["battle"][k] == origin["battle"][k]
                for k in ("combat", "ending", "status")
            )
            and row["travel"] == origin["travel"]
            and all(
                x[:6] == y[:6]
                for x, y in zip(row["slots"], origin["slots"], strict=True)
            ),
            "courier changed the fighting",
        )
        require(
            row["vane"] is origin["vane"]
            or (split(origin) and row["vane"] is True and row["rally"]["trips"]),
            "unrelated outcome changed",
        )


def conditional(first):
    """A descriptive restriction using only the very first local observation."""
    return bool(
        first
        and len(first["objects"]) == 1
        and first["remaining"] >= 2
        and first["ability"]["doors"]
    )
