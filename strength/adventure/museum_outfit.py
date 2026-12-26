"""Source-bound V15 staging, V17 skylight and the local wizard's actual ritual."""

import json
import subprocess
from functools import lru_cache
from pathlib import Path

from strength.storage import ROOT

from . import gallery_party
from . import museum_signal as base
from .chain_catalog import read, require
from .continuity_edition import opened
from .live_pilot import sha
from .museum_floor import die
from .validation import digest, encode

HERE = Path(__file__).parent
RULE = "book/book-xphb.json"
CH = "adventure/adventure-kftgv.json"
DATA = "/adventureData/0/data/1/entries"
TEAM = gallery_party.TEAMS
EQUIP = {
    "Rogue": (1, "A"),
    "Artificer": (1, "A"),
    "Fighter": (1, "B"),
    "Wizard": (1, "A"),
    "Cleric": (1, "A"),
    "Bard": (1, "A"),
    "Paladin": (1, "A"),
    "Ranger": (1, "A"),
}


def inputs():
    refs = base_refs()
    return {f + "#" + s: digest(read(f, s)) for f, paths in refs.items() for s in paths}


def base_refs():
    d = {
        CH: [
            DATA + "/" + s
            for s in (
                "5/entries/5",
                "6",
                "7/entries/0",
                "7/entries/1",
                "7/entries/2/entries/1",
                "8",
                "9",
            )
        ]
        + [
            DATA + "/7/entries/2/entries/" + str(i)
            for i in (2, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18)
        ],
        "book/book-xdmg.json": ["/bookData/0/data/2/entries/3"],
        "conditionsdiseases.json": ["/condition/7", "/condition/11"],
        RULE: [
            "/bookData/0/data/" + s
            for s in (
                "1/entries/16",
                "6/entries/5/entries/3",
                "6/entries/6/entries/2",
                "7/entries/3/entries/1/entries/2/entries/1/items/1",
            )
        ],
        "variantrules.json": [
            "/variantrule/" + str(i)
            for i in (19, 24, 29, 34, 53, 55, 114, 115, 117, 225)
        ],
        "spells/spells-xphb.json": ["/spell/135", "/spell/217"],
        "class/class-wizard.json": ["/classFeature/15", "/classFeature/16"],
        "actions.json": ["/action/" + str(i) for i in (2, 6, 9, 23, 35, 46)],
        "items.json": [
            "/item/" + str(i) for i in (167, 364, 668, 764, 958, 1938, 2383)
        ],
        "bestiary/bestiary-mm.json": ["/monster/211"],
        "bestiary/bestiary-xmm.json": ["/monster/332"],
        "backgrounds.json": [
            "/background/137/startingEquipment",
            "/background/150/startingEquipment",
        ],
    }
    for c, (k, choice) in EQUIP.items():
        d.setdefault("class/class-" + c.lower() + ".json", []).append(
            "/class/" + str(k) + "/startingEquipment"
        )
    return d


@lru_cache(None)
def funds(role):
    if role == "Ref":
        return 0
    k, choice = EQUIP[role]
    equipment = read(
        "class/class-" + role.lower() + ".json",
        "/class/" + str(k) + "/startingEquipment/defaultData/0/" + choice,
    )
    return sum(z.get("value", 0) for z in equipment)


def budget(q, stock="class", bird=False):
    require(stock in ("owned", "class", "cash", "short", "no-catch"), "stock")
    names = [q["subject"], *TEAM[q["team"]]]
    cash = sum(map(funds, names))
    # An extra starting option, never a second set of background items.
    if stock == "cash":
        cash += 5000
    kit = names[0] in ("Rogue", "Artificer")
    # Both fixed parties have rope in a class pack, independently of the tested slot.
    require(names[-1] in ("Fighter", "Ranger"), "missing pack")

    def price(index):
        return read("items.json", "/item/" + str(index) + "/value")

    hook = price(958)
    incense = 1000 if bird else 0
    bought = not kit and stock != "owned" and cash >= hook + incense + price(2383)
    tools = kit or bought
    spent = hook + incense + int(bought) * price(2383)
    require(cash >= spent, "borrowed payment")
    return dict(
        cash=cash,
        spent=spent,
        incense=incense,
        native=kit,
        bought=bought,
        kit=tools,
        catch=stock != "no-catch",
        rope=25 if stock == "short" else 50,
    )


def profiles(root):
    path = base.build(root)
    card = json.loads(opened(path)["card.json"])
    native = path.parent / card["native"]
    raw = json.loads(opened(native)["packet.json"])
    table = raw["selections"]
    roles = {}
    for name in (*EQUIP, "Ref"):
        c = raw["control"] if name == "Ref" else table[gallery_party.pick(name)]
        p = c["profile"]
        s = card["roles"][name]
        require(
            p["level"] == 1
            and p["speed"] == 30
            and p["stat"][1] == s["dex"]
            and c["sourceId"] == s["selection"],
            "different runner",
        )
        roles[name] = dict(
            name=name,
            speed=p["speed"],
            hp=p["hp"],
            ac=p["ac"],
            str=p["stat"][0],
            dex=p["stat"][1],
            acrobatics=p["stat"][1] + 2 * int("Acrobatics" in p["trained"]),
            athletics=p["skills"][0],
            perception=p["skills"][5],
            stealth=p["skills"][1],
            sleight=s["sleight"],
            tools=s["tools"],
            con=p["stat"][2],
            conSave=p["save"][2],
            saves=p["save"][:2],
            escape=max(p["skills"][0], p["stat"][1]),
            known=p["known"],
            slots=p["slots"],
            id=s["selection"],
        )
    return roles


def summon(root):
    path = base.build(root)
    native = path.parent / json.loads(opened(path)["card.json"])["native"]
    selection = "Wizard:1:0:0:0:0"
    text = (ROOT / "strength/adventure/departure/familiar_departure.mjs").read_text()
    require(text.count("Rogue:2:0:0:0:0") == 1, "actor selection drift")
    # Same tested wizard, L1 fighter as the inert second participant in the cost check.
    text = text.replace("Rogue:2:0:0:0:0", "Fighter:1:0:0:0:0")
    require(not root.resolve().is_relative_to(ROOT.resolve()), "work external")
    dst = root / "v17-summon.mjs"
    dst.write_text(text)
    src = "spells/spells-xphb.json"
    req = dict(
        pick=selection,
        rules={
            "Find Familiar": dict(
                ptr="/spell/135",
                document=sha((ROOT / "5etools-src/data" / src).read_bytes()),
            )
        },
        expected=sorted(profiles(root)["Wizard"]["known"]),
    )
    res = subprocess.run(
        ["node", str(dst), str(native)],
        input=encode(req),
        capture_output=True,
        timeout=180,
    )
    require(not res.returncode, res.stderr[-550:])
    result = dict(
        native=native.name,
        driver=digest(text),
        request=req,
        rows=json.loads(res.stdout),
    )
    ritual(result)
    return result


def ritual(x):
    rows = {r["key"]: r for r in x["rows"]}
    require(
        len(rows) == 9 and "Find Familiar" in x["request"]["expected"], "wizard spell"
    )
    for key, r in rows.items():
        legal = key in ("hour", "before-ritual", "ritual", "book-left")
        require(
            r["consumed"] == int(legal)
            and r["pet"] == (legal or key == "already-serves"),
            "free familiar",
        )
        if legal:
            require(
                r["turns"] * 6
                == r["elapsed"]
                == (4200 if r["route"] == "ritual" else 3600)
                and r["slots"] == [2, 2 - int(r["route"] == "slot")]
                and not r["remaining"],
                "spell cost",
            )
    return rows["ritual"]


def roster(q):
    return dict(zip(gallery_party.SEATS, (q["subject"], *TEAM[q["team"]]), strict=True))


def roles(q, bird, cards):
    team = TEAM[q["team"]]
    require(not bird or team[0] == "Wizard", "no caster")
    carrier = "one" if bird else "three"
    helper = "examined" if q["subject"] != "Ref" else ("three" if bird else "two")
    if q.get("rotate"):
        seats = roster(q)
        if not bird:

            def speed(i):
                r = cards[seats[i]]
                return max(r["saves"]), r["athletics"], r["escape"], r["stealth"]

            carrier = max(("three", "examined", "two", "one"), key=speed)

        def support(i):
            r = cards[seats[i]]
            return (
                r["sleight"]
                + r["acrobatics"]
                + r["athletics"]
                + r["dex"]
                + 2 * int(r["tools"])
            )

        helper = max(
            (i for i in ("examined", "three", "two", "one") if i != carrier),
            key=support,
        )
    outside = next(
        i for i in ("two", "one", "three", "examined") if i not in (helper, carrier)
    )
    return carrier, helper, outside


def prepare(q, repeat, cards, stock="class", bird=False, attempts=None, adv=False):
    # V15 is explicitly not swept successfully. The support member comes
    # out only after closing; the route itself must have been surveyed.
    carrier, helper, outside = roles(q, bird, cards)
    names = dict(
        zip(gallery_party.SEATS, (q["subject"], *TEAM[q["team"]]), strict=True)
    )
    person = cards[names[helper]]
    pay = budget(q, stock, bird)
    t = 7200
    ready = []

    def action(what, seconds=6, *args):
        nonlocal t
        t += seconds
        ready.append([t, what, *args])

    def check(tag, mod, dc, both=False):
        # Stop on the first observed success. The coordinated launch,
        # not a hidden die or an arbitrary retry count, limits this shift.
        reserve = {"tie": 30, "hook": 24, "pick": 12, "lift": 6}[tag]
        for j in range(51 if attempts is None else attempts):
            if t + 6 + reserve > 7506:
                break
            faces = [
                die(q["seed"], repeat, "attic/" + tag + "/" + str(j) + "/" + str(i))
                for i in range(1 + int(both))
            ]
            action(tag, 6, mod, dc, faces)
            if max(faces) + mod >= dc:
                return True
        return False

    def done(status):
        return dict(
            status=status,
            at=t,
            actions=ready,
            agent=helper,
            runner=carrier,
            street=outside,
            resources=pay,
        )

    action("unpack-rope")
    action("unpack-hook")
    action("walk-to-stairs")
    action("ascend", 12, 30, 60)
    action("inspect-skylight")
    if not pay["kit"]:
        return done("no-tools")
    if not pay["catch"]:
        return done("no-catch")
    if pay["rope"] < 30:
        return done("short-line")
    if not check("tie", person["sleight"], 10):
        return done("knot")
    if not check("hook", person["acrobatics"], 13):
        return done("missed-hook")
    action("climb", 12, 30, 60)
    if not check(
        "pick", person["dex"] + 2 * int(person["tools"]), 14, adv and person["tools"]
    ):
        return done("locked")
    if not check("lift", person["athletics"], 12):
        return done("closed")
    action("prop")
    return done("open")
