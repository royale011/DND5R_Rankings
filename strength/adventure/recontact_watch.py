"""Credit only what the action log proves before the two groups could influence one another."""

import itertools

from . import grid_policy as grid
from . import relief_shop_report as previous
from . import shelter_score as point
from .chain_catalog import require
from .escape_map import GOALS, neighbors
from .outpost_score import bounds

DEFEATED = ("dead-no-vessel", "dead-after-return")
PLANS = ("old", "turn", "door")
MODES = ("legacy", "current")


def access(mode):
    # Previous pressure panel: thirty feet of stair and a protected
    # corner before the slab, not a line of fire into the northern room.
    path = [(-4, y) for y in range(10, 1, -1)]
    grid.consistent(path[-1] == GOALS["11a"] and mode in grid.MODES, "north landing")
    steps = [next((v for v in neighbors(a, -4) if v[0] == b), None) for a, b in itertools.pairwise(path)]
    grid.consistent(len(steps) == 8 and all(e and not e[1] and not e[2] for e in steps), "unpaid door")
    return 5 * len(steps)


def check_lane(mode, key, b):
    previous.geometry(mode, key, b)
    p = b["prefix"]
    # Ordinary movement, same 40 ft slot as the shutter in the exposure trial.
    grid.consistent(access(mode) == p["alert"]["within"] == 40 and p["alert"]["leader"] == 40, "new distance")


def validate(b):
    q = b["q"]
    p = b["prefix"]
    signal = p["alert"]
    resp = p["response"]
    require(
        q["condition"] == "clash"
        and q["compact"]
        and q["coord"] == "direct"
        and not q["blocked"]
        and q["hand"] in MODES
        and signal["first"] == p["shots"][0]["at"],
        "wrong appointment",
    )
    require(
        signal["open"] == resp["at"] == signal["first"] + (12 if q["hand"] == "legacy" else 6),
        "mage hand timing",
    )
    shots = resp["volley"]["log"]
    require(
        [e["i"] for e in shots] == list(range(6))
        and all(e["slotSpent"] == (not (e.get("reply") or {}).get("cancel", False)) for e in shots),
        "seven simultaneous spells",
    )
    if "goal" not in b:
        require(p["reason"] in ("no-screen-caster", "fallen"), "unknown unresolved action")
        return
    require(
        p["reason"] == "entered" and resp["start"] == b["epoch"] and resp["until"] > b["epoch"] + 30,
        "duration",
    )
    if q["gate"] == "two":
        previous.doors(b)
        hold = min(previous.entry(q).values())
    else:
        require(q["gate"] in ("now", "one") and not q.get("arrangement"), "unregistered early entry")
        previous.base.parent.audit.prev.threshold(b)
        hold = q["hold"]
    previous.base.money(b)
    previous.base.parent.audit.clock({**b, "q": {**q, "hold": hold}})
    require(not b["contact"] and not b["reports"] and q["initiative"][0] == "wizard", "new warning")
    if "loss" in resp:
        loss = resp["loss"]
        steps = resp["suffix"]
        first = steps[0]
        require(
            first["at"] == loss["at"]
            and first["places"] == loss["positions"]
            and first["turn"] == loss["initiative"]
            and first["orders"] == len(loss["orders"])
            and b["orders"][: first["orders"]] == loss["orders"],
            "altered before interruption",
        )
        require(
            [v["at"] for v in steps] == sorted(v["at"] for v in steps) and steps[-1]["turn"] is None,
            "missed turn",
        )
        require(all(v["disabled"] is None or v["disabled"] <= v["at"] for v in steps), "later pillar")


def confirmed(point, deadline):
    disabled = point["disabled"] is not None and point["disabled"] < deadline
    return ("Y" if disabled else "?") + "?" + ("Y" if point["world"] in DEFEATED else "?")


def judge(b):
    resp = b["prefix"]["response"]
    if "loss" not in resp:
        mask = point.direct(b)[0]
        return dict.fromkeys(PLANS, mask), [-1] * 4
    origin = b["epoch"]
    end = origin + 30
    steps = resp["suffix"]
    t = steps[0]["at"]
    # All seven acted as a group before the wizard. They cannot act
    # a second time on the turn that ended the spell. If already in the
    # same room or entering it, stop before granting any new passage.
    require(t >= origin and (t - origin) % 6 == 0, "off clock")
    old = confirmed(steps[0], end)
    site = next((i for i, x in enumerate(steps) if "11a" in x["places"].values()), len(steps))
    # A crossing may expose the scout mid-action. Do not count an
    # arrival or any payoff of that action after possible contact.
    stop = max(0, min(site - 1, len(steps) - 1))
    turn = next((i for i, x in enumerate(steps) if x["at"] > t), len(steps) - 1)
    cutoff = next((i for i, x in enumerate(steps) if x["at"] >= end), len(steps) - 1)
    early = min(turn, stop, cutoff)
    patient = min(stop, cutoff)
    require(not any("11a" in s["places"].values() for s in steps[:patient]), "passed occupied room")
    masks = {"old": old, "turn": confirmed(steps[early], end), "door": confirmed(steps[patient], end)}
    require(
        all(bounds(masks[a])[0] <= bounds(masks[z])[0] for a, z in itertools.pairwise(PLANS)),
        "erased success",
    )
    return masks, [
        t - origin,
        steps[early]["at"] - origin,
        steps[patient]["at"] - origin,
        steps[patient]["orders"] - steps[0]["orders"],
    ]
