"""Retain the native ledger through wizard preparation, physical loss and receipt."""

from pathlib import Path

from . import museum_attic as att
from . import museum_credit as credit
from . import museum_outfit as gear
from . import ruling_flight as air
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

HERE = Path(__file__).parent


def build(root):
    f = opened(att.build(root))
    old = f["museum.mjs"].decode()
    begin = old.index("  party=openParty(")
    end = old.index("  need(party.actors.every", begin)
    change(
        f,
        "museum.mjs",
        [
            (
                "const {openParty}=await",
                """const {createCastingInventory}=await load('casting_inventory');
const {endTurn}=await import(pathToFileURL(resolve(nativeDir,'runtime/standard/tier-adventure-days/trial/healing.mjs')).href);
const {openParty}=await""",
            ),
            (old[begin:end], (HERE / "ruling_camp.js.inc").read_text() + "\n"),
            (
                "rr.casting.slots[1]===member(traveler).actor.slots[0]",
                "admission.remaining===member(traveler).actor.slots[0]",
            ),
            ("gate:{progress,", "gate:{admission,watch:sentries.map(pos),progress,"),
            (
                "  const actualDoor=",
                (HERE / "ruling_posts.js.inc").read_text() + "\n  const actualDoor=",
            ),
            (
                "    }else if(key==='release'){",
                (HERE / "ruling_secure.js.inc").read_text()
                + "    }else if(key==='release'){",
            ),
        ],
    )
    return seal(root / "museum-code", f)


def party(cards, q):
    require(
        q["team"] == "learned"
        and gear.roster(q)["one"] == "Wizard"
        and {"Mage Armor", "Find Familiar"}.issubset(cards["Wizard"]["known"])
        and cards["Wizard"]["slots"][0] == 2,
        "wrong party",
    )
    return True


def recover(trial, alt):
    # After a witnessed loss and with no other character at the drop,
    # allow one full turn to secure the item, also for a readied attack.
    if not trial["stop"].startswith("dropped-"):
        return None
    (shot,) = [e for e in trial["events"] if e[1] == "spear" and e[8]]
    point = shot[4]
    floor = point[:2] + (0,)
    if shot[2] == "west":
        # Eastern guard beside the stand has stowed the spear to grab.
        require(point == air.grid.INSIDE, "unseen gallery drop")
        who = "wing-partner"
        origin = (*air.face.EAST, 0)
        steps = []
    else:
        who = "predators-guard" if shot[2] == "aisle" else "predators-partner"
        origin = shot[3]
        require(point[0] == -1 and 0 <= point[1] <= 6, "outside the east aisle")
        p = (-1, origin[1], 0)
        # Walk along the same clear aisle to within 5 ft of the drop.
        line = [
            v
            for a, b in ((origin, p), (p, floor))
            if a != b
            for v in air.grid.segment(a, b)
        ]
        steps = line[:-1]
    reach = air.grid.span(steps[-1] if steps else origin, floor, alt)
    air.policy.consistent(reach <= 5 and len(steps) * 5 <= 30, "out of reach")
    return dict(
        who=who,
        at=trial["at"] + 6,
        feet=len(steps) * 5,
        ground=list(floor),
        start=list(origin),
        walk=[list(p) for p in steps],
    )


def route(q, n, cards, spell, name, alt, stock="cash", trial=None):
    plan = air.PLANS[name]
    require(plan.grab != "blocked", "not a playable carrier")
    if q["team"] == "learned":
        party(cards, q)
        prep = gear.prepare(q, n, cards, stock, True)
    else:
        # The Ranger would carry this on foot. Sending the Wizard instead
        # leaves the same Bard at the skylight and the Paladin on the street.
        require(
            q["team"] == "patrol"
            and q["subject"] == "Wizard"
            and q["rotate"]
            and stock == "class"
            and gear.roster(q)["examined"] == "Wizard"
            and {"Find Familiar", "Mage Armor"}.issubset(cards["Wizard"]["known"]),
            "unmatched wizard",
        )
        prep = gear.prepare(q, n, cards, stock, False)
        require(
            (prep["runner"], prep["agent"], prep["street"]) == ("three", "one", "two"),
            "support changed",
        )
        prep["runner"] = "examined"
        prep["resources"] = gear.budget(q, stock, True)
        require(prep["resources"]["bought"], "missing kit or incense")
    require(prep["status"] == "open" and prep["at"] <= 7506, "no confirmed skylight")
    result = trial or air.contest(q["seed"], n, plan, alt)
    path = []
    edges = air.path(plan.climb)
    for at, verb, *args in result["events"]:
        if verb in ("magic-return", "return-in-passage"):
            path.append([at, "launch", "gallery" if verb == "magic-return" else "bay"])
        elif verb == "fly-in":
            path.append([at, "step", "gallery"])
        elif verb == "take":
            path.append([at, "take", "gallery"])
        elif verb == "move":
            for i in range(args[0], args[1]):
                part = edges[i].part
                if part in att.PLACES and edges[i - 1].part != part:
                    path.append([at, "step", att.PLACES[part]])
    if result["stop"] == "street":
        path.append([result["at"], "release", "street"])
    if result["stop"].startswith("dropped-"):
        path.append([result["at"], "lose", None])
    recovery = recover(result, alt)
    if recovery:
        path.append([recovery["at"], "secure", recovery["who"]])
    out = dict(
        recovery=recovery,
        prep=prep,
        path=path,
        bird=True,
        stop=result["stop"],
        trace=digest(result),
        cut=path[-1][0] if recovery else result["at"],
        casting=gear.ritual(spell),
        rules=spell["request"]["rules"]["Find Familiar"]["document"],
        targets=plan.targets,
    )
    return q | dict(repeat=n, method=name, alternate=alt, stock=stock, expedition=out)


def run(root, workers, requests):
    credit.execute(root, workers, build(root), "carry", att.driver(), requests)
