"""Check initial selection separately from any claim of having deployed a standing rescue."""

import json
import sys
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path

from strength.adventure import fort_cards, volunteer_named
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.inputs import full_vocabulary
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.resources.cold_cards import options

PUBLIC = ROOT / "docs/work-notes/field-aid-20261225"
PARTIES = ROOT / "docs/work-notes/volunteers-20261225/parties.csv"
CANDIDATES = (
    "Regenerate",
    "Contingency",
    "Aura of Life",
    "Death Ward",
    "Reincarnate",
    "Find Steed",
    "Find Familiar",
    "Summon Celestial",
    "Guardian of Faith",
    "Animate Dead",
    "Create Undead",
    "Conjure Minor Elementals",
)


def stamps():
    rules = {}
    for name, i in (
        ("Regenerate", 285),
        ("Contingency", 74),
        ("Aura of Life", 20),
        ("Find Steed", 136),
        ("Death Ward", 91),
    ):
        obj = read("spells/spells-xphb.json", f"/spell/{i}")
        require(obj["name"] == name and obj["source"] == "XPHB", "spell changed")
        rules[name] = digest(obj)
    return {
        "schema": "observed-aid-v1",
        "scope": "13/0/0/same",
        "rules": rules,
        "source": sha(PARTIES.read_bytes()),
        "program": sha(Path(__file__).read_bytes()),
        "rankEligible": False,
    }


def scan(src):
    out = []
    with full_vocabulary():
        for row in data(PARTIES):
            key = row["identity"]
            if key == "Ref":
                continue
            if row["role"] == "build":
                c = volunteer_named.manuscripts.card(
                    src / "hands/cards", key, 13, row["variant"]
                )
                chosen = [
                    (
                        1,
                        (
                            fort_cards.old.base.inputs(c)
                            | {"level": sum(c["levels"].values())},
                        ),
                    )
                ]
            else:
                chosen = options(key, 13, 0, 0)
            shares = Counter()
            total = Q()
            witness = []
            for m, (card,) in chosen:
                require(card["level"] == 13 and m > 0, "misplaced character")
                total += Q(str(m))
                observed = sorted(set(card["known"]) & set(CANDIDATES))
                witness.append([str(m), observed])
                for name in observed:
                    shares[name] += Q(str(m))
            require(abs(total - 1) < Q(1, 10**9), "partial configuration")
            out.append(
                {
                    "index": int(row["index"]),
                    "identity": key,
                    "variant": row["variant"],
                    "amounts": len(chosen),
                    "selections": digest(witness),
                    **{k: str(shares[k] / total) for k in CANDIDATES},
                    "rankEligible": False,
                }
            )
    require(len(out) == 40 and len({x["index"] for x in out}) == 40, "missing career")
    return out


def build(src, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    rows = scan(src)
    out.mkdir()
    m = stamps()
    m["result"] = save(out, "selected", rows)
    (out / "evidence.json").write_bytes(encode(m) + b"\n")


def verify(folder=PUBLIC):
    info = json.loads((folder / "evidence.json").read_bytes())
    k, n, f = info.pop("result")
    require(stamps() == info and f == sha((folder / k).read_bytes()), "changed audit")
    rows = data(folder / k)
    require(
        n == len(rows) == 40 and {int(v["index"]) for v in rows} == set(range(1, 41)),
        "not the fixed roster",
    )
    return {name: sum(Q(v[name]) > 0 for v in rows) for name in CANDIDATES}


if __name__ == "__main__":
    a = list(map(Path, sys.argv[1:]))
    if len(a) == 2:
        build(*a)
    else:
        print(verify(*a))
