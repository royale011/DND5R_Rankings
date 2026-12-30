"""A distinct fifth-level control. Restore a legal whole class list, never infer it from a task flag."""

import json
from pathlib import Path

from strength.adventure import lily_people, opening_checks
from strength.adventure import opening_index as idx
from strength.adventure.chain_catalog import read, require
from strength.adventure.live_pilot import sha
from strength.adventure.validation import digest

HERE = Path(__file__).parent
PROFILES = {
    "Cleric": ("Guidance", "Sacred Flame", "Thaumaturgy", "Light"),
    "Druid": ("Produce Flame", "Starry Wisp", "Guidance"),
    "Artificer": ("Fire Bolt", "Guidance"),
}
CARRIED = {
    "Druid/Circle of the Moon/XPHB": {"Starry Wisp"},
    "Druid/Circle of the Sea/XPHB": {"Ray of Frost"},
    "Druid/Circle of the Land/XPHB": {
        "Acid Splash",
        "Fire Bolt",
        "Ray of Frost",
        "Shocking Grasp",
    },
    "Druid/Circle of Spores/TCE": {"Chill Touch"},
    "Cleric/Grave Domain/RHW": {"Spare the Dying"},
    "Artificer/Reanimator/RHW": {"Spare the Dying"},
}


ATTACK = {"Artificer": "Fire Bolt", "Cleric": "Sacred Flame", "Druid": "Starry Wisp"}
MOON = "Druid/Circle of the Moon/XPHB"


def selected(identity, cls):
    if identity == MOON:
        return ("Druidcraft", "Produce Flame", "Guidance")
    return PROFILES[cls]


def rules():
    sources = json.loads((HERE / "lily_tricks.json").read_bytes())
    require(len(sources) == 63, "changed spells")
    pool = set()
    for k, h in sources.items():
        v = read(*k.split("#"))
        require(digest(v) == h, "check source: " + k)
        if k.startswith("spells/"):
            require(v["level"] == 0 and v["source"] == "XPHB", "invalid spell")
            pool.add(v["name"])
    for cls, choices in PROFILES.items():
        book = "EFA" if cls == "Artificer" else "XPHB"
        row = read("class/class-" + cls.lower() + ".json", "/class/1")
        cap = row["cantripProgression"][:5]
        columns = [
            (t, i)
            for t in row["classTableGroups"]
            for i, label in enumerate(t["colLabels"])
            if label.lower()
            == "{@filter cantrips|spells|level=0|class=" + cls.lower() + "}"
        ]
        require(
            len(columns) == 1
            and row["source"] == book
            and len(set(choices)) == len(choices) == cap[-1]
            and set(choices) <= pool,
            "extra position",
        )
        tab, i = columns[0]
        require([data[i] for data in tab["rows"][:5]] == cap, "position mismatch")
        for name in set(choices) | (
            set(selected(MOON, cls)) if cls == "Druid" else set()
        ):
            require(
                read(
                    "generated/gendata-spell-source-lookup.json",
                    "/xphb/" + name.lower(),
                )["class"][book][cls]
                is True,
                "not on this list",
            )
    return digest(sources), pool


def consent(identity, role, known, pool, cls):
    if role == "build" or cls not in PROFILES or "Guidance" in known:
        return None
    require(identity == cls or identity.startswith(cls + "/"), "wrong base")
    spells = set(known) & pool
    if not spells <= CARRIED.get(identity, set()):
        return None
    menu = selected(identity, cls)
    require(
        not spells & set(menu) and len(set(menu)) == len(PROFILES[cls]),
        "collision with granted cantrip",
    )
    require(ATTACK[cls] in set(menu) | spells, "missing previous attack")
    if identity == MOON:
        require("Starry Wisp" in spells, "unverified lunar grant")
    return cls


def menu(source, people):
    stamp, pool = rules()
    require(
        opening_checks.verify()["raw"]
        == json.loads((source / "manifest.json").read_bytes()),
        "changed cards",
    )
    packet = {(k, v): t for k, v, r, t in lily_people.load(people)}
    grants = []
    summary = []
    for k, role, n, v, g in idx.records(source):
        if n != 5:
            continue
        hits = set()
        prior = set()
        for (p, (c,)), (w, a) in zip(g, packet[k, v], strict=True):
            if role == "build":
                require(len(g) == 1, "wrong build")
                continue
            require(c["proof"] == a["proof"], "different selection")
            known = c["known"]
            choice = consent(k, role, known, pool, c["cls"])
            if "Guidance" in a["access"]:
                prior.add(a["proof"])
            if choice:
                require("Guidance" not in a["access"], "duplicate cantrip")
                hits.add(a["proof"])
                grants.append([k, v, a["proof"], choice])
        if role == "build":
            prior = {a["proof"] for w, a in packet[k, v] if "Guidance" in a["access"]}
        require(len(hits) in (0, len(g)), "partial explanation")
        cls = g[0][1][0]["cls"]
        summary.append(
            {
                "identity": k,
                "variant": v,
                "role": role,
                "profiles": len(g),
                "reported": len(prior),
                "add": len(hits),
                "cls": cls,
                "menu": " / ".join(selected(k, cls)) if hits else "",
                "combat": ATTACK[cls] if hits else "",
                "rankEligible": False,
            }
        )
    require(len(summary) == 570, "missing cohort")
    return {
        "sources": stamp,
        "index": sha((people / "party.json").read_bytes()),
        "grants": grants,
        "menus": digest(summary),
    }, summary
