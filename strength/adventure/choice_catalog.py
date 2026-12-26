"""Fixed ordinary XPHB growth histories, chosen without seeing a mission.

A clause in a catalogue, unlike a condition or an alias, refers to a
material decision with a fixed share. Authenticate each level using the
native book and preparation checks.
"""

import json
import sys
from functools import lru_cache
from pathlib import Path

from ..physical_workers import Job, run_jobs
from ..storage import ROOT
from . import bard_growth, bard_selection, inputs, preparation_study, wizard_growth
from .chain_catalog import read, require
from .live_pilot import sha
from .validation import digest

BOOKS = {
    "pressure": "control_for_martials",
    "damage": "damage_with_other_control",
    "safety": "defence_and_utility",
}
BARD = {"recover": "low_coverage", "control": "control_shared_support"}
GATE = "Teleport"
CAGE = "Forcecage"
PRINT = "|XPHB"


def careers():
    for role in BARD:
        yield ("Bard", role, "cage")
        yield ("Bard", role, "travel")
    yield ("Bard", "control", "both")
    for role in BOOKS:
        for spell in ("cage", "travel"):
            yield ("Wizard", role, spell)


def branch(k):
    _cls, style, spell = k
    require(k in set(careers()), "unregistered growth")
    return style, ("without" if spell == "cage" else "with"), spell


def bard(role, selection, level):
    row = bard_selection.request(BARD[role], level)
    growth = row["growth"]
    if level >= 13:
        learned = growth[12]
        if role == "recover" and selection == "cage":
            require(learned["add"] == [GATE + PRINT], "changed support choice")
            learned["add"] = [CAGE + PRINT]
            if level >= 19:
                require(growth[18]["add"] == [CAGE + PRINT], "changed late position")
                growth[18]["add"] = [GATE + PRINT]
        if role == "control" and selection != "both":
            require(
                learned["replace"] == [{"remove": "Faerie Fire" + PRINT, "add": GATE + PRINT}],
                "different exchange",
            )
            learned["replace"] = []
            learned["add"] = [(GATE if selection == "travel" else CAGE) + PRINT]
    known = set()
    for year, item in enumerate(growth, 1):
        for replacement in item["replace"]:
            known.remove(replacement["remove"])
            known.add(replacement["add"])
        known.update(item["add"])
        require(len(known) == bard_growth.PREPARED[year - 1], "unpaid spell")
    return {"growth": growth, "prepared": sorted(uid.split("|")[0] for uid in known)}


@lru_cache(None)
def seed_books():
    data = (ROOT / preparation_study.WIZARD_FILE).read_bytes()
    require(sha(data) == preparation_study.WIZARD_SHA, "revisit book sources")
    return json.loads(data)["examples"]


def wizard(role, selection, level):
    name = BOOKS[role]
    prior = seed_books()[preparation_study.WIZARDS[name]]
    require(prior["profile"] == name and prior["level"] == 10, "unknown journal")
    book = [list(e["ordinary"]) for e in prior["events"] if "wizard_level" in e]
    original = [s.split("|")[0] for page in book for s in page]
    missing = {"pressure": "Dispel Magic", "damage": "Cone of Cold", "safety": "Counterspell"}[role]
    # The two 13th-level arrivals occupy BOTH ordinary new book entries.
    # Neither one is an assumed scroll, a school grant or free preparation.
    extra = [
        ("Disintegrate", "Globe of Invulnerability"),
        ("Fireball", missing),
        (GATE, CAGE),
        ("Chain Lightning", "True Seeing"),
        ("Mind Blank", "Maze"),
        ("Sunburst", "Antimagic Field"),
        ("Wish", "True Polymorph"),
        ("Foresight", "Meteor Swarm"),
        ("Gate", "Time Stop"),
        ("Shapechange", "Prismatic Wall"),
    ]
    book.extend([[s + PRINT for s in pair] for pair in extra])
    growth = book[:level]
    owned = [s.split("|")[0] for pair in growth for s in pair]
    fixed = []
    params = {}
    for need, field, names in (
        (18, "mastery", ["Mage Armor", "Web"]),
        (20, "signature", ["Fly", "Counterspell"]),
    ):
        if level >= need:
            fixed.extend(names)
            params[field] = [s + PRINT for s in names]
    preferred = GATE if selection == "travel" else CAGE
    reserve = CAGE if selection == "travel" else GATE
    favoured = [
        "Shield",
        "Mage Armor",
        "Misty Step",
        "Counterspell",
        "Dispel Magic",
        preferred,
        "Wall of Force",
        "Dimension Door",
        "Fly",
        "Feather Fall",
    ]
    high = ["Wish", "Maze", "Mind Blank", "Foresight", "True Polymorph", "Meteor Swarm", "Disintegrate"]
    usual = [s.split("|")[0] for s in prior["prepared"] if s.split("|")[0] in original]
    target = read("class/class-wizard.json", "/class/1/preparedSpellsProgression")[level - 1]
    # A low-level priority cannot bring in a spell until it is actually in the book.
    order = dict.fromkeys(
        [*favoured, *high, *(["Fireball", "Synaptic Static"] if role == "damage" else []), *usual, *owned]
    )
    prepared = [s for s in order if s in owned and s not in fixed and s != reserve][:target]
    require(
        len(set(owned)) == 4 + 2 * level
        and len(prepared) == target
        and (level < 13 or preferred in prepared),
        "missing book or preparation",
    )
    return dict(growth=growth, prepared=sorted(prepared), **params)


def request(key, level):
    branch(key)
    require(type(level) == int and 1 <= level <= 20, "bad level")
    cls, role, selection = key
    return (bard if cls == "Bard" else wizard)(role, selection, level)


def compile_level(level):
    out = {}
    for cls, source in (("Bard", bard_growth), ("Wizard", wizard_growth)):
        packet = inputs.produce(cls, level)
        select = source.select_base(packet, 0, 0)
        for k in careers():
            if k[0] != cls:
                continue
            wanted = request(k, level)
            certified = select(**wanted)
            src = certified["sourcePacket"]
            p = src["profile"]
            require(
                set(src["ordinaryPrepared"]) == set(wanted["prepared"]) <= set(p["known"]),
                "missing ordinary preparation",
            )
            if cls == "Bard":
                require(
                    sorted(p["releasable"]) == wanted["prepared"]
                    and src["parent"]["pick"].startswith(f"Bard:{level}:0:0:0:"),
                    "unpaid ordinary exchange",
                )
                # The source sheet lists level-up choices. The daily
                # controller has no right to reopen one of these positions.
                p = dict(p, flex=[], shortBook=[], longBook=[], releasable=[], prepCapacity=0, trackBard=True)
            out["/".join(k)] = {
                "profile": p,
                "source": certified["sourcePacketSha256"],
                "request": wanted,
                "journal": digest(src["journal"]),
                "active": digest(p),
            }
    return out


def prepare(dest, workers):
    require(not dest.resolve().is_relative_to(ROOT.resolve()) and 1 <= workers <= 16, "use a fresh cache")
    dest.mkdir()
    jobs = [
        Job(
            str(lv),
            (sys.executable, "-B", "-m", "strength.adventure.choice_catalog", "part", str(dest), str(lv)),
            timeout=600,
        )
        for lv in (13, 20, 1, *[j for j in range(2, 20) if j != 13])
    ]
    for result in run_jobs(jobs, workers):
        require(
            result.exitcode == 0 and not result.error and not result.timed_out, str(result.stderr[-1000:])
        )
        print(result.key, flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "part":
        path = Path(sys.argv[2])
        level = int(sys.argv[3])
        (path / f"{level}.json").write_text(
            json.dumps(compile_level(level), sort_keys=True, separators=(",", ":"))
        )
    else:
        prepare(Path(sys.argv[1]), int(sys.argv[2]))
