"""Compare the actual travel clock and paid effects with each earlier encounter."""

from collections import Counter
from pathlib import Path

from . import advance_runs as run
from . import approach_postcheck as gate
from . import picket_audit as battle
from . import picket_check as verify
from . import picket_report as old
from .chain_catalog import read, require
from .validation import digest

I = run.p.I
HERE = Path(__file__).parent
X = "book/book-xphb.json"
DM = "book/book-xdmg.json"
MOD = gate.SOURCES["entrance"][0]
SOURCES = {
    "Perception and Encounters": (DM, "/bookData/0/data/1/entries/8/entries/5/entries/4"),
    "Rolling Initiative": (DM, "/bookData/0/data/1/entries/9/entries/1"),
    "Verbal (V)": (X, "/bookData/0/data/7/entries/3/entries/6/entries/2"),
    "Duration": (X, "/bookData/0/data/7/entries/3/entries/7"),
    "Arcane Recovery": ("class/class-wizard.json", "/classFeature/14"),
    "Guidance": ("spells/spells-xphb.json", "/spell/171"),
    "Hostile [Attitude]": ("variantrules.json", "/variantrule/129"),
    "Short Rest": ("variantrules.json", "/variantrule/195"),
    "Hide": ("actions.json", "/action/23"),
    "Influence": ("actions.json", "/action/27"),
    "What the Cragmaws Know": (MOD, "/adventureData/0/data/1/entries/6/entries/5"),
    "Goblin Trail": (MOD, "/adventureData/0/data/1/entries/6/entries/6"),
    **{k: gate.SOURCES[k] for k in ("entrance", "guards", "kennel", "passage", "bridge", "features")},
    **{k: gate.crag.REFS[k] for k in ("Light", "Wolf", "Tinderbox")},
    **{
        k: ("spells/spells-xphb.json", f"/spell/{i}")
        for i, k in (
            (1, "Aid"),
            (16, "Armor of Agathys"),
            (35, "Bless"),
            (216, "Mage Armor"),
            (322, "Spirit Guardians"),
        )
    },
}


def sources():
    data = {k: read(*p) for k, p in SOURCES.items()}
    require(all(data[k]["name"] == k for k in data if k not in gate.SOURCES), "different rule")
    require(
        data["Light"]["duration"] == [{"type": "timed", "duration": {"type": "hour", "amount": 1}}]
        and data["Light"]["components"]["v"]
        and data["Hide"]["source"] == "XPHB"
        and data["Wolf"]["str"] == 12
        and data["Wolf"]["source"] == "MM"
        and data["Arcane Recovery"]["level"] == 1
        and [r[1] for r in data["Perception and Encounters"]["entries"][1]["rows"]]
        == [f"{{@dice 2d6 × {n}}} feet" for n in (5, 10, 50)],
        "review sound and duration",
    )
    return {
        label: {"ref": f"5etools-src/data/{path}#{pointer}", "sha256": digest(data[label])}
        for label, (path, pointer) in SOURCES.items()
    }


def knowledge():
    rows = old.read(run.p.first.main.PUBLIC / "routes.csv.gz")
    return {
        (x["side"], x["grid"], int(x["level"]), int(x["seed"])): x for x in rows if x["model"] == "assemble"
    }


def chronology(x, base, source):
    q = x["q"]
    look = x["look"]
    watch = look["watch"]
    march = look["march"]
    plan = q["forethought"]
    told, escort, dragged = [
        bool((look["clues"][k] or {}).get("dragged" if k == "tracks" else "passed"))
        for k in ("location", "escort", "tracks")
    ]
    require(
        told == bool(int(source["informed"]))
        and escort == bool(int(source["guide"]))
        and source["driver"] == q["driver"]
        and int(source["look"]) == base["look"]["at"]
        and all(not t or t.get("end", t["at"]) <= x["start"] for t in look["clues"].values()),
        "information from the future",
    )
    require(
        [t["facts"]["where"] for t in watch] == ["junction", "trail-break", "threshold"]
        and x["start"] <= watch[0]["before"]
        and watch[1]["before"] == march[2]["at"]
        and watch[2]["before"] == look["start"]
        and look["at"] == look["start"] + 60 == x["contact"]["at"],
        "missing checkpoint",
    )
    roster = set(look["crew"])
    require(
        roster == set(I.PEOPLE) - {q["driver"]} and "cleric" in roster and len(march) == 4,
        "driver participated",
    )
    spent = 14400
    for j, (leg, origin, dest, duration) in enumerate(
        zip(
            march,
            ("junction", "snare", "pit", "trail-break"),
            ("snare", "pit", "trail-break", "threshold"),
            (600, 600, 2400, 2400),
            strict=True,
        )
    ):
        spent += duration
        start = watch[0]["after"] if j == 0 else watch[1]["after"] if j == 3 else march[j - 1]["at"]
        result = set(leg["roster"])
        require(
            (leg["from"], leg["to"]) == (origin, dest)
            and leg["seconds"] >= leg["delta"] == duration
            and leg["at"] >= start + leg["seconds"]
            and leg["spent"] == spent
            and result & set(I.PEOPLE) == roster
            and len([i for i in result if i.startswith("road-goblin")]) == int(escort),
            "unpaid movement or remote companion",
        )
    require(
        watch[1]["before"] - watch[0]["after"] >= 3600 and watch[2]["before"] >= march[3]["at"], "teleport"
    )
    expected = told or plan == "habit" or plan == "guide" and escort
    live = 0
    cost = 0
    for i, e in enumerate(watch):
        f = e["facts"]
        require(
            f["mode"] == plan
            and f["told"] == told
            and f["guide"] == escort
            and all(f[n] for n in ("free", "able", "box", "steel", "materials"))
            and live == e["prior"]
            and f["active"] == (live > e["before"]),
            "unavailable source",
        )
        chosen = expected and i < 2 and (i == 0 or plan != "initial")
        if chosen:
            require(
                e["decision"] == "attempt"
                and e["at"] >= e["before"] + 6
                and e["closed"] == e["at"] + 6 == e["after"]
                and e["expires"] == e["at"] + 3600
                and live <= e["before"],
                "unpaid cast or cover",
            )
            live = e["expires"]
            cost += e["after"] - e["before"]
        else:
            require(
                e["at"] is e["closed"] is e["expires"] is None
                and e["after"] == e["before"]
                and e["decision"] != "attempt",
                "unearned light",
            )
    ready = look["at"] < live
    require(
        ready == (expected and plan != "initial")
        and look["light"] == live
        and look["at"] == base["look"]["at"] + cost
        and all(look[k] == base["look"][k] for k in ("body", "sight", "stock", "crew", "who")),
        "late, free or lost preparation",
    )
    return {
        "told": int(told),
        "guide": int(escort),
        "dragged": int(dragged),
        "ready": int(ready),
        "basis": "cave" if told else "escort" if escort else "tracks" if dragged else "trail",
        "casts": sum(t["at"] is not None for t in watch),
        "cost": cost,
        "atFork": watch[0]["at"],
        "firstEnd": watch[0]["expires"],
        "pause": watch[1]["before"],
        "again": watch[1]["at"],
        "arrive": look["at"],
        "remaining": max(0, live - look["at"]),
        "march": spent - 14400,
    }


def aligned(x):
    w = x["contact"]
    origin = w["at"]
    o = w["operation"]
    return [
        w["party"],
        w["guards"],
        w["actors"],
        w["end"],
        x["crew"],
        o["end"],
        o["stop"],
        [dict(e, at=e["at"] - origin) for e in o["log"]],
        [[t - origin, *s] for t, *s in x["spent"]],
    ]


def inspect(x, unlit, lit, prior, side, source):
    timers = chronology(x, unlit, source)
    q = x["q"]
    w = x["contact"]
    op = w["operation"]
    log = op["log"]
    # Check the actual new clock separately, and retain only battle inputs for
    # the older audit, which deliberately admits no planning fields.
    clean = dict(x, q={k: v for k, v in q.items() if k not in ("forethought", "entry", "shaded")})
    battle.actor_state(clean, dict(prior, look=x["look"]), side)
    base = lit if timers["ready"] else unlit
    same = aligned(x) == aligned(base)
    require(same or (q["forethought"] == "delayed" and timers["ready"]), "change outside light treatment")
    hands = [t for t in log if t["type"] == "uncover"]
    require(
        len(hands) <= timers["ready"] and not (hands and any(t["type"] == "lit" for t in log)),
        "duplicate light",
    )
    for h in hands:
        require(
            h["id"] == "cleric"
            and h["item"] == "priest-fire-steel"
            and h["at"] < x["look"]["light"]
            and h["interaction"] == 1
            and any(
                t["at"] == h["at"]
                and t.get("id") == "cleric"
                and t["type"] in ("counter", "dodge", "disengage", "aid")
                for t in log
            ),
            "late interaction",
        )
        if q["forethought"] == "delayed":
            require(
                any(
                    e["type"] == "move"
                    and e.get("why") == "run"
                    and e["at"] < h["at"]
                    and "cleric" in e["viewers"]
                    for e in log
                ),
                "unseen chase",
            )
    ammo = Counter(t["id"] for t in log if t["type"] == "counter" and t["weapon"] == "Shortbow")
    for actor, key in (("wizard", "reserve"), ("rogue", "arrows")):
        if op["end"][key] is not None:
            require(x["look"]["stock"][key] - op["end"][key] == ammo[actor], "unpaid flight shot")
    check = verify.projection(clean, side)
    fields = [
        "source",
        "side",
        "level",
        "grid",
        "case",
        "seed",
        "driver",
        "stop",
        "control",
        "wolf",
        "rally",
        "lost",
        "open",
        "dead",
        "zero",
        "standing",
        "slots",
        "paidSpells",
        "spentKit",
        "out",
        "runners",
        "follow",
        "choice",
        "shot",
        "kill",
        "killed",
        "stillReleased",
        "lighting",
        "revealed",
    ]
    last = op.get("stopAt", x["now"])
    first = next((t["at"] for t in log if t["type"] in ("lit", "uncover")), None)
    end = op["end"]
    return (
        {k: check[k] for k in fields}
        | timers
        | {
            "plan": q["forethought"],
            "end": last,
            "exposed": first,
            "heldOpen": int(first is not None and check["control"]),
            "idleLight": int(bool(hands and not op["runner"])),
            "equivalent": int(same),
            "unlit": int(unlit["contact"]["operation"]["stop"] == "controlled"),
            "covered": int(lit["contact"]["operation"]["stop"] == "controlled"),
            "positions": digest(end),
            "clues": digest(x["look"]["clues"]),
            "trace": digest(x),
        }
    )
