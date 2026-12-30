"""A restricted join for the two printed shape features and their level-10 users.

The original party manifest stays immutable. Inherited spell transactions
require the same actual paid choices; additional grants aren't general IO.
"""

import json
from copy import deepcopy
from functools import lru_cache

from . import party_edition as party
from . import wing_trials as bard
from .aid_edition import seal
from .field_profiles import require
from .live_pilot import HERE
from .validation import digest, encode, verify_bundle

AU = "Wizard/Transmuter/AU"
MOON = "Druid/Circle of the Moon/XPHB"
SUFFIX = ":10:0:0:0:0"
GROUP = ("Druid", MOON, AU)
BOOKS = bard.PUBLIC.with_name("school-books-20261213")
PRINTS = {
    "Druid": ("Druid", None, 25),
    MOON: ("Druid", 15, 59),
    AU: ("Wizard", 34, 105),
}


def form_list():
    # One declared, pre-mission generalist loadout. The last two forms
    # are both paid for with the two additions at level eight.
    best = party.document("5etools-src/data/bestiary/bestiary-xmm.json")[1]["monster"]
    roster = {v["name"]: v for v in best}
    learning = {
        2: ["Rat", "Riding Horse", "Spider", "Wolf"],
        4: ["Cat", "Badger"],
        8: ["Owl", "Raven"],
    }
    forms = []
    for level, names in learning.items():
        for name in names:
            body = roster[name]
            require(
                body["type"] == "beast"
                and body["source"] == "XMM"
                and body["cr"] in ("0", "1/4", "1/8")
                and (level >= 8 or "fly" not in body["speed"]),
                "unavailable form",
            )
            forms.append([level, name, digest(body)])
    return forms


def refs(identity):
    cls, index, marker = PRINTS[identity]
    path = f"5etools-src/data/class/class-{cls.lower()}.json"
    doc = party.document(path)[1]

    def bind(group, i):
        return party.source_ref(path, f"/{group}/{i}", doc[group][i])

    if index is None:
        require(
            doc["classFeature"][marker]["name"] == "Wild Shape"
            and doc["class"][1]["classTableGroups"][0]["rows"][9][0] == 3,
            "wrong form availability",
        )
        return None, bind("classFeature", marker)
    sub = doc["subclass"][index]
    short = doc["subclassFeature"][marker]["subclassShortName"]
    require(
        "/".join((sub["className"], sub["name"], sub["source"])) == identity
        and sub["classSource"] == "XPHB"
        and short == sub["shortName"],
        "wrong subclass",
    )
    base = next(
        i
        for i, v in enumerate(doc["class"])
        if v["name"] == cls and v["source"] == "XPHB"
    )
    root = bind("subclass", index)
    enter = next(
        i
        for i, v in enumerate(doc["classFeature"])
        if v["name"] == cls + " Subclass" and v["level"] == 3 and v["source"] == "XPHB"
    )
    signals = {
        int(x["classFeature"].split("|")[3])
        for x in doc["class"][base]["classFeatures"]
        if isinstance(x, dict) and x.get("gainSubclassFeature")
    }
    features = []

    def include(uid, parent):
        n, c, book, k, src, rank, *tail = uid.split("|")
        require(
            [c, book, k, src] == [cls, "XPHB", short, sub["source"]]
            and int(rank) in signals
            and tail in ([], [src]),
            "mixed print",
        )
        if int(rank) > 10:
            return
        hits = [
            i
            for i, v in enumerate(doc["subclassFeature"])
            if [
                v["name"],
                v["className"],
                v["classSource"],
                v["subclassShortName"],
                v["subclassSource"],
                v["source"],
                v["level"],
            ]
            == [n, c, book, k, src, src, int(rank)]
        ]
        require(len(hits) == 1, "unknown grant")
        ref = bind("subclassFeature", hits[0])
        require(not any(x["ref"] == ref for x in features), "duplicate grant")
        features.append({"ref": ref, "level": int(rank), "parentRef": parent})
        for child in party.subclass_casting._entries(
            doc["subclassFeature"][hits[0]]["entries"]
        ):
            include(child, ref)

    for uid in sub["subclassFeatures"]:
        include(uid, root)
    proof = bind("subclassFeature", marker)
    require(
        proof in [f["ref"] for f in features]
        and len(features) == (7 if cls == "Wizard" else 5),
        "incomplete sub-features",
    )
    return {
        "subjectRef": root,
        "baseRef": bind("class", base),
        "acquiredAt": 3,
        "acquisitionRef": bind("classFeature", enter),
        "active": True,
        "activeSubclassLevel": 10,
        "features": features,
        "casting": {"ability": "int" if cls == "Wizard" else "wis", "featureRef": None},
    }, proof


@lru_cache(None)
def actual(identity):
    return party.inputs.produce(
        identity, 10, window=0, stock=0, variant="same", paid=False
    )


def profile(identity, index=0):
    return json.loads(encode(actual(identity)["profiles"][index]["alternatives"][0]))


@lru_cache(None)
def transmuter():
    opts = [
        x
        for x in map(json.loads, (BOOKS / "options.jsonl").read_bytes().splitlines())
        if x["level"] == 10 and x["identity"] == AU
    ]
    require(
        len(opts) == 12 and len({(q["family"], q["alternative"]) for q in opts}) == 12,
        "missing family",
    )
    info = json.loads((BOOKS / "books.json").read_bytes())["books"]
    books = {v["sha256"]: v["path"] for v in info}
    require(all(digest(v) == k for k, v in books.items()), "different history")
    out = []
    for opt in opts:
        row = profile(AU, opt["family"])
        require(opt["alternative"] == 0 and opt["histories"], "ordinary selection")
        for history in opt["histories"]:
            journal = books[history["journal"]]
            owned = {
                n
                for x in journal["journal"]
                if x["level"] <= 10
                for n in x["class"] + x["school"]
            }
            extra = set(history["alwaysFromFeat"]) | set(history["fixedByClass"])
            require(
                journal["identity"] == AU
                and set(history["ordinary"])
                == set(row["known"]) - extra
                == set(opt["historical"])
                and set(history["ordinary"]) <= owned
                and ("Arcane Eye" in row["shortBook"])
                == ("Arcane Eye" in owned - set(row["known"])),
                "unknown prepared choices",
            )
            require(
                set(history["fixedByClass"]) == {"Alter Self", "Polymorph"},
                "unverified free casting",
            )
        out.append(
            [
                opt["family"],
                row["mode"],
                digest(row),
                digest(opt),
                "Dimension Door" in row["known"],
                "Arcane Eye" in row["known"],
                "Arcane Eye" in row["shortBook"],
            ]
        )
    require(info, "no book")
    return out


def records():
    return {
        "forms": form_list(),
        "school": transmuter(),
        "actors": {
            k: [digest(profile(k, i)) for i in range(len(actual(k)["profiles"]))]
            for k in GROUP
        },
        "features": {k: refs(k) for k in GROUP},
    }


def school(original, identity):
    sub, feature = refs(identity)
    old = original["profile"]
    selected = profile(identity)
    expected = {
        "hp",
        "pb",
        "ac",
        "stat",
        "slots",
        "skills",
        "trained",
        "gear",
        "level",
        "dc",
        "prime",
        "cls",
    }
    require(
        all(encode(selected[x]) == encode(old[x]) for x in expected)
        and set(selected["releasable"]) == set(old["releasable"]),
        "incompatible caster",
    )
    s = deepcopy(original)
    if identity == AU:
        require(
            transmuter()[0][0] == 0
            and selected["mode"] == "速度"
            and selected["speed"] == 40
            and selected["save"][2] == 6
            and set(old["shortBook"]) <= set(selected["shortBook"])
            and set(selected["known"]) - set(old["known"])
            == {"Polymorph", "Alter Self"},
            "book mismatch",
        )
    else:
        require(
            selected["save"] == old["save"]
            and selected["speed"] == old["speed"]
            and "Circle Forms" in [v["ref"]["name"] for v in sub["features"]],
            "wrong circle",
        )
    # Keep only the independently proved intersection for ordinary spell
    # transactions. The subclass features have their own counters below.
    selected["known"] = sorted(
        set(selected["known"]) | set(original["access"]["selectedBuild"]["cantrips"])
    )
    s["wingSource"] = {
        "subject": identity,
        "feature": feature,
        "profile": digest(profile(identity)),
        "parent": original["sourceId"],
        "scope": "common-ordinary-and-declared-feature-only",
    }
    s.update(
        identity=identity,
        profile=selected,
        sourceId="project:wing/" + digest(s["wingSource"]),
        subclass=sub,
        familyWeight=actual(identity)["profiles"][0]["weight"],
    )
    s["access"]["subjectRef"] = sub["subjectRef"]
    s.pop("wizardScribing", None)
    return s


def bundle(src, out, native):
    files = {
        k: (src / native / k).read_bytes() for k in verify_bundle(src / native, native)
    }
    packet = json.loads(files["packet.json"])
    prepared = actual("Druid")
    require(
        digest(prepared["world"]) == digest(packet["world"]), "different party world"
    )
    druid = "Druid" + SUFFIX
    x = party.source_access.build(
        "Druid", 10, window=0, stock=0, variant="same", paid=False
    )
    sel = party.join(druid, prepared, x)
    party.qualify(
        sel, packet["index"]["spells"], packet["index"]["features"], packet["world"]
    )
    packet["sources"].extend(x["sources"])
    choices = packet["selections"]
    choices[druid] = sel
    for subject in (AU, MOON):
        child = school(choices[PRINTS[subject][0] + SUFFIX], subject)
        choices[subject + SUFFIX] = child
        sub = child["subclass"]
        for ref in [
            sub["subjectRef"],
            sub["baseRef"],
            sub["acquisitionRef"],
            *[v["ref"] for v in sub["features"]],
        ]:
            require(ref["visibility"] == "public", "private print")
            party.read_ref(ref)
            packet["sources"].append(ref)
    runtime = "adventure/native_payments.mjs"
    pref = b"const subclassProfiles=new Map("
    # Rebuild the same transaction registry, preserving every prior
    # admission and adding only the separately joined print identities.
    old = files[runtime]
    new = party._subclass_payments((HERE / "native_payments.mjs").read_bytes(), choices)

    def admissions(data):
        return {key: v for key, v in json.loads(data.split(pref)[1].split(b");\n")[0])}

    a, b = admissions(old), admissions(new)
    require(
        all(a[k] == b[k] for k in a.keys() & b.keys())
        and b.keys() - a.keys()
        == {choices[s + SUFFIX]["sourceId"] for s in [MOON, AU]},
        "changed prior admission",
    )
    quote = encode(list({**a, **b}.items()))
    files[runtime] = old.replace(old.split(pref)[1].split(b");\n")[0], quote)
    files["packet.json"] = party.packed(packet).encode()
    return seal(out, files)
