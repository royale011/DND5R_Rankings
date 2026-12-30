"""Bind each measured hand to its original Evocation Adept flag, never infer selection from spells."""

import json
import sys
from collections import defaultdict
from fractions import Fraction as Q
from pathlib import Path
from unittest.mock import patch

from strength.adventure import (
    feat_evidence,
    fort_cards,
    inputs,
    mass_check,
    opening_kit,
    relay_all,
    social_roster,
)
from strength.adventure import flip_report as later
from strength.adventure import growth_report as earlier
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.resources.cold_cards import options

PUBLIC = ROOT / "docs/work-notes/road-feat-20261225"
WILD = "Druid/Circle of Wildfire/TCE"
TEMPEST = "Cleric/Tempest Domain/PHB"


def signature(p):
    h = p.kit.apply().hand
    return p.stats, p.saves, h.hp, h.armor, p.spells


def raw(card):
    return (
        tuple(card["stat"]),
        tuple(card["save"]),
        card["hp"],
        card["ac"],
        tuple(fort_cards.ordinary(card)[8]),
    )


def select(src):
    deck = relay_all.load(
        [src / k for k in opening_kit.forge.base.tr.NAMES], relay_all.SIGNATURE
    )
    starts = json.loads((src / "hands/openings.json").read_bytes())
    available = {(x["key"], x["source"]) for x in starts if x["level"] == 13}
    names = sorted(
        {
            t["identity"]
            for t in data(mass_check.PUBLIC / "integrated.csv")
            if t["role"] in ("base", "subclass")
        }
    )
    rows = []
    with inputs.full_vocabulary() as mods:
        prep = mods[2]
        prep.normal.cache_clear()
        try:
            with patch.dict(prep.inputs.SKILLS, social_roster.EXTRA):
                for key in names:
                    grouped = defaultdict(set)
                    flags = {}
                    for weight, (p,) in options(key, 13, 0, 0):
                        code = digest(p)
                        require(
                            (key, code) in available and weight > 0, "changed opening"
                        )
                        tag = raw(p)
                        require(
                            flags.setdefault(tag, p["evocation"]) == p["evocation"],
                            "multiple feat histories",
                        )
                        grouped[tag].add(code)
                    role = "subclass" if "/" in key else "base"
                    cards = deck[key, role, "", 13]
                    require(
                        {signature(c) for c in cards} == set(flags),
                        "incompatible choices",
                    )
                    for h, (card, weight) in enumerate(cards.items()):
                        match = signature(card)
                        rows.append(
                            {
                                "identity": key,
                                "role": role,
                                "hand": h,
                                "mass": str(weight),
                                "signature": digest(match),
                                "observed": int(flags[match]),
                                "histories": len(grouped[match]),
                                "sources": digest(sorted(grouped[match])),
                            }
                        )
        finally:
            prep.normal.cache_clear()
    return rows


def reservations():
    feat = read("feats.json", "/feat/112")
    require((feat["name"], feat["source"]) == ("Evocation Adept", "AU"), "wrong source")
    price = {}
    for k in (WILD, TEMPEST):
        q = feat_evidence.review(k, 13)
        require(
            q["status"] == "reviewed"
            and all(not a["unresolved"] for a in q["options"]),
            "review payment",
        )
        bound = [x for x in q["options"] if x["accepted"]]
        require(
            bound
            and len(bound) < len(q["options"])
            and all(
                x["accepted"]["Vitriolic Sphere"]["basis"] == "evocation-adept-always"
                for x in bound
            ),
            "missing opportunity",
        )
        price[k] = [len(q["options"]), len(bound), digest(q)]
    return {
        "feat": digest(feat),
        "proofs": price,
        "adoption": sha(
            (ROOT / "dpr/resource_matrix/subclasses/adoption.py").read_bytes()
        ),
    }


def weights(rows):
    values = defaultdict(dict)
    expected = {
        (x["identity"], int(x["hand"])): Q(x["source"])
        for x in data(mass_check.PUBLIC / "source.csv.gz")
        if x["role"] in ("base", "subclass")
    }
    for x in rows:
        name = x["identity"]
        i = int(x["hand"])
        mark = int(x["observed"])
        amount = Q(x["mass"])
        require(
            mark in (0, 1)
            and amount == expected[name, i]
            and i == len(values[name])
            and int(x["histories"]) > 0,
            "unknown card",
        )
        values[name][i] = mark, amount
    require(
        len(values) == 123
        and all(sum(m for _, m in v.values()) == 1 for v in values.values()),
        "partial source mass",
    )
    return dict(values)


def mix(w, result):
    require(set(w) == set(result), "missing outcomes")
    a = [Q(0), Q(0)]
    b = [Q(0), Q(0)]
    for i, (tag, amount) in w.items():
        a[tag] += amount
        b[tag] += amount * result[i]
    return a[1], b[0] / a[0] if a[0] else None, b[1] / a[1] if a[1] else None, sum(b)


def contrast(parent, child):
    parent_share, none, feat, base = parent
    own_share, alternate, adopt, current = child
    delta = current - base
    row = {
        "baseShare": str(parent_share),
        "ownShare": str(own_share),
        "base": str(base),
        "observed": str(current),
        "net": str(delta),
        "without": "",
        "with": "",
        "matched": "",
        "fromWeights": "",
    }
    if None not in (none, feat, alternate, adopt):
        no = alternate - none
        yes = adopt - feat
        common = (1 - parent_share) * no + parent_share * yes
        influence = (own_share - parent_share) * (adopt - alternate)
        require(common + influence == delta, "overlapping effect")
        row.update(without=str(no), matched=str(common), fromWeights=str(influence))
        row["with"] = str(yes)
    return row


def tables(folder):
    refs = weights(data(folder / "paths.csv.gz"))
    actual = defaultdict(dict)
    for area in (earlier.PUBLIC, later.PUBLIC):
        for x in data(area / "hands.csv.gz"):
            if x["identity"] not in refs:
                continue
            t = actual[x["identity"], x["grid"], x["batch"]]
            require(
                t.setdefault(int(x["hand"]), int(x["first"])) == int(x["first"]),
                "inconsistent trial",
            )
    known = {
        (t["identity"], t["grid"], t["batch"]): Q(t["original"])
        for t in data(mass_check.PUBLIC / "integrated.csv")
        if t["role"] in ("base", "subclass")
    }
    outputs = []
    for (key, grid, batch), a in sorted(actual.items()):
        w = mix(refs[key], a)
        require(w[3] == known[key, grid, batch], "rounding in original reading")
        if "/" not in key:
            continue
        name = key.split("/")[0]
        parent = mix(refs[name], actual[name, grid, batch])
        outputs.append(
            dict(
                identity=key,
                grid=grid,
                batch=batch,
                **contrast(parent, w),
                rankEligible=False,
            )
        )
    require(len(outputs) == 660, "incomplete groups")
    return outputs


def info(folder):
    return {
        "schema": "feat-groups-v1",
        "rankEligible": False,
        "proof": reservations(),
        "code": sha(Path(__file__).read_bytes()),
        "cards": sha((folder / "paths.csv.gz").read_bytes()),
        "inputs": [
            sha((x / "evidence.json").read_bytes())
            for x in (earlier.PUBLIC, later.PUBLIC, mass_check.PUBLIC)
        ],
    }


def publish(src, folder):
    require(
        not folder.exists() and not folder.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    folder.mkdir()
    save(folder, "paths", select(src), compress=True)
    report = info(folder)
    report["file"] = save(folder, "change", tables(folder))
    (folder / "evidence.json").write_bytes(encode(report) + b"\n")


def verify(folder=PUBLIC):
    doc = json.loads((folder / "evidence.json").read_bytes())
    f, n, code = doc.pop("file")
    require(
        doc == info(folder)
        and f == "change.csv"
        and sha((folder / f).read_bytes()) == code,
        "wrong edition",
    )
    results = tables(folder)
    require(
        [{k: str(v) for k, v in t.items()} for t in results] == data(folder / f)
        and len(results) == n,
        "unmatched comparison",
    )
    return n


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
