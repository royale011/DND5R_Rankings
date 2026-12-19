"""Fresh class cantrips, then two independently sealed spatial editions."""

import json

from . import grid_report, steading_choices
from . import harbor_matching as guide
from . import party_edition as party
from .aid_edition import seal
from .field_profiles import require
from .grid_policy import MODES
from .live_pilot import HERE, ROOT
from .validation import digest, encode, verify_bundle

REF, WIZARD, _, CLERIC = guide.FOCUS
BARD = guide.pairs.team.BARDS[0]
HAND = "Mage Hand"
PRESETS = {
    WIZARD: steading_choices.CANTRIPS[steading_choices.PICKS[0]],
    BARD: [
        n + "|XPHB"
        for n in ("Vicious Mockery", "Message", "Mage Hand", "Dancing Lights")
    ],
}
OTHER = {WIZARD: "Message", BARD: "Minor Illusion"}


def choice(use_hand):
    require(type(use_hand) is bool, "a fixed build must be selected")
    return {
        pick: [
            v if use_hand or v != "Mage Hand|XPHB" else OTHER[pick] + "|XPHB"
            for v in rows
        ]
        for pick, rows in PRESETS.items()
    }


def packet(work, hand):
    path = party.build(work, list(PRESETS), cantrip_choices=choice(hand))
    verify_bundle(path, path.name)
    return path


def inputs():
    return json.loads((grid_report.PUBLIC / "inputs.json").read_bytes())


def spec_for(source, subject, placement, mode):
    require(
        placement in guide.PLACES
        and mode in MODES
        and subject in (REF, WIZARD, CLERIC),
        "unknown scene",
    )
    choices = []
    for s in inputs()["groups"]:
        if s["mode"] == mode and s["placement"] == placement:
            require(digest(s["manifest"]) == s["edition"], "bad input address")
            base = source / s["edition"]
            verify_bundle(base, s["edition"])
            if subject in json.loads((base / "storm.json").read_bytes())["subjects"]:
                choices.append(s)
    first, *_ = choices
    require(subject == REF or len(choices) == 1, "duplicate subject")
    return first


def load(base):
    return {k: (base / k).read_bytes() for k in verify_bundle(base, base.name)}


PACKS = {
    True: "c3afb56d87fe57f6dee39e2942404b874735ee1c47bf7eec602bba984163d09c",
    False: "df02bfacc8a004447a94fa81351469b36a54349a110eeb92c51cf64ce0faca74",
}
SOURCES = (
    (
        "spells/spells-xphb.json",
        "/spell/217",
        "4fbd882a1a83e36c5ccfaa579f86841bf380603ee358a84d20bc2134bf313c24",
    ),
    (
        "book/book-xdmg.json",
        "/bookData/0/data/1/entries/8/entries/5/entries/4",
        "99d9b03cad3d18ba4a53c6d3cc78811f422fa6fc9dc74316ec81ddd2a336cc65",
    ),
    (
        "bestiary/bestiary-xmm.json",
        "/monster/114",
        "a5de1c2c48a3dfe57315f0cf5a69fb7778c8bb4b17afdef70aec9aa7c455ec22",
    ),
    (
        "bestiary/bestiary-xmm.json",
        "/monster/5",
        "1f5cf64fdd0758f9a6b2d89aba35f762cb3ac6145adee51e03b492b4314c7709",
    ),
)


def sources():
    for path, pointer, want in SOURCES:
        raw = json.loads((ROOT / "5etools-src/data" / path).read_bytes())
        for part in pointer[1:].split("/"):
            raw = raw[int(part) if part.isdecimal() else part]
        require(digest(raw) == want, "review sensing and spell rules")
    return [list(r) for r in SOURCES]


def enroll(work, source, spec, hand):
    require(type(hand) is bool, "explicit selection required")
    base = load(source / spec["native"])
    target = json.loads(base["packet.json"])
    extra = work / PACKS[hand]
    verify_bundle(extra, PACKS[hand])
    p = json.loads((extra / "packet.json").read_bytes())
    require(all(target[k] == p[k] for k in ("index", "world")), "mismatched engine")
    for pick, names in choice(hand).items():
        prior = target["selections"].get(pick)
        if prior is None:
            continue
        row = p["selections"][pick]
        require(
            all(
                row["profile"][k] == v
                for k, v in prior["profile"].items()
                if k != "known"
            )
            and set(row["profile"]["known"])
            == set(prior["profile"]["known"]) | {v.split("|")[0] for v in names}
            and row["access"]["selectedBuild"]["selected"]
            == prior["access"]["selectedBuild"]["selected"],
            "unpaired build",
        )
        target["selections"][pick] = row
    refs = {}
    for r in target["sources"] + p["sources"]:
        label = r["sourceId"], r["path"], r["pointer"]
        require(refs.setdefault(label, r) == r, "mixed sources")
    target["sources"] = list(refs.values())
    base["packet.json"] = encode(target)
    return seal(work, base)


def build(work, source, parent, selected, native):
    from .reach_install import bind

    require(
        not work.resolve().is_relative_to(ROOT)
        and not work.resolve().is_relative_to(source.resolve()),
        "isolated child required",
    )
    require(
        parent in inputs()["groups"] and type(selected) is bool, "unknown grid parent"
    )
    verify_bundle(native, native.name)
    body = load(source / parent["edition"])
    cfg = json.loads(body["storm.json"])
    old = parent["native"]
    require(cfg["native"] == old == cfg["ownTurns"]["parent"], "wrong native")
    people = json.loads((native / "packet.json").read_bytes())["selections"]
    cfg["subjects"] = [n for n in cfg["subjects"] if n in (REF, WIZARD, CLERIC)]
    cfg["partners"] = [BARD, REF]
    require(cfg["subjects"], "missing subject")
    for k in (WIZARD, BARD):
        if k in people:
            sel = people[k]
            require(
                set(sel["access"]["classCantrips"])
                == {v.split("|")[0] for v in choice(selected)[k]},
                "unmatched cantrips",
            )
            cfg["growth"][k]["profileRef"] = sel["sourceId"]
    cfg["native"] = cfg["ownTurns"]["parent"] = native.name
    body["storm.json"] = encode(cfg)
    body["own-turn-binding.mjs"] = body["own-turn-binding.mjs"].replace(
        old.encode(), native.name.encode()
    )
    for k in (
        "reach_scene.mjs",
        "reach_policy.mjs",
        "reach_witness.mjs",
        "reach_contact.mjs",
    ):
        body[k] = (HERE / k).read_bytes()
    bind(body)
    return seal(work, body)
