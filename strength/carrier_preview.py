"""Publish only the independent diagnostic panels. Never read or change a release score."""

import json
import sys
from fractions import Fraction
from itertools import product
from pathlib import Path

from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT

BASE = ROOT / "docs/work-notes/rope-check-20261226"
SOURCE = ROOT / "strength/weight-preview/ropes.html"
PAGE = ROOT / "docs/weight-preview/ropes.html"
NAMES = {
    "Artificer": "奇械师",
    "Barbarian": "野蛮人",
    "Bard": "吟游诗人",
    "Cleric": "牧师",
    "Druid": "德鲁伊",
    "Fighter": "战士",
    "Monk": "武僧",
    "Paladin": "圣武士",
    "Ranger": "游侠",
    "Rogue": "游荡者",
    "Sorcerer": "术士",
    "Warlock": "魔契师",
    "Wizard": "法师",
    "Ref": "普通替补",
}
PLANS = ("base", "give", "hold", "share")
CONTEXT = (("square", "alternating"), ("same", "fast"), ("a", "b", "all"))
FIELDS = [
    "finish",
    "safe",
    "dead",
    "unknown",
    "me",
    "friends",
    "try",
    "passed",
    "front",
]


def panel(folder):
    roles = {}
    for r in data(folder / "totals.csv"):
        k = tuple(r[i] for i in ("name", "grid", "task", "batch", "plan"))
        require(
            k not in roles and r["rankEligible"] == "False", "duplicate or published"
        )
        roles[k] = r
    require(set(roles) == set(product(NAMES, *CONTEXT, PLANS)), "missing test")
    result = {}
    for args in product(NAMES, *CONTEXT):
        n = 572 if args[-1] == "all" else 286
        items = []
        for plan in PLANS:
            r = roles[*args, plan]
            ref = roles["Ref", *args[1:], plan]
            values = [int(r[k]) for k in FIELDS]
            finish, safe, dead, unknown, me, friends, rolls, passed, front = values
            baseline = int(ref["finish"])
            require(
                int(r["n"]) == n
                and 0 <= finish <= int(r["acquired"]) <= n
                and me + friends == safe
                and me <= n
                and friends <= 3 * n
                and safe + dead + unknown == 4 * n
                and min(values) >= 0
                and passed <= rolls
                and front <= 1
                and Fraction(finish - baseline, n) == Fraction(r["net"]),
                "wrong policy or survival",
            )
            items.append(values)
        result["/".join(args)] = items
    return result


def payload():
    lower = BASE.with_name("rope-aftermath-20261226")
    original = panel(BASE)
    extended = panel(lower)
    extra = {}
    for t in data(lower / "additional.csv"):
        k = "/".join(t[j] for j in ("name", "grid", "task", "batch"))
        i = PLANS.index(t["plan"])
        past = original[k][i]
        now = extended[k][i]
        require(
            t["rankEligible"] == "False"
            and now[0] - past[0] == int(t["complete"])
            and now[2] - past[2] == int(t["additionalDeath"])
            and past[6:8] == now[6:8],
            "wrong recovery",
        )
        v = extra.setdefault(k, [None] * len(PLANS))
        require(v[i] is None, "duplicate extension")
        v[i] = [int(t[a]) for a in ("upper", "descent", "blocked")]
    require(
        extra.keys() == original.keys()
        and all(all(x is not None for x in v) for v in extra.values()),
        "missing evidence",
    )
    return {"names": NAMES, "cases": original, "extended": extended, "extra": extra}


def render():
    t = SOURCE.read_text(encoding="utf-8")
    require(t.count("@@DATA@@") == 1, "bad page")
    body = json.dumps(payload(), ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    return t.replace("@@DATA@@", body).encode()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        require(PAGE.read_bytes() == render(), "check preview")
    else:
        Path(sys.argv[1]).write_bytes(render())
