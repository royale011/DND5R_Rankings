"""1C. Count actual witnesses. A worker does not automatically invoke the guard's check."""

import json
import lzma
import sys
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

from . import bayvisit_report as source
from . import museum_outfit as gear
from . import watchhouse_batch as watch
from .chain_catalog import read, require
from .continuity_edition import opened
from .live_pilot import sha
from .validation import digest

PACKAGE = "aadaeb54041a74dab13048ebe9cabe8203a9f2ece757bb78c5fdb4fa0bb7dfec"
SKILLS = ("Deception", "Intimidation", "Persuasion")
VALUES = {
    "Bard": (3, ("Deception", "Persuasion")),
    "Ref": (2, ()),
    "Wizard": (-1, ()),
    "Ranger": (-1, ()),
}


def cold(root):
    page = gear.base.build(root)
    ref = json.loads(opened(page)["card.json"])["native"]
    require(ref == PACKAGE, "changed museum party")
    raw = json.loads(opened(page.parent / ref)["packet.json"])
    for name, expected in VALUES.items():
        select = (
            raw["control"]
            if name == "Ref"
            else raw["selections"][gear.gallery_party.pick(name)]
        )
        p = select["profile"]
        require(
            select["sourceId"] == watch.party()[name]["id"]
            and p["level"] == 1
            and (p["stat"][5], tuple(k for k in SKILLS if k in p["trained"]))
            == expected,
            "different speaker",
        )
    return ref


def chance(name):
    cha, trained = VALUES[name]
    modifier = cha + 2 * bool(trained)
    return F(sum(i + modifier >= 10 for i in range(1, 21)), 20)


def window(at, elapsed=0):
    require(type(at) is int and type(elapsed) is int and elapsed >= 0, "bad clock")
    if at >= 7200:
        return "closed"
    end = at + elapsed + 6
    return "ends-at-close" if end == 7200 else "gala" if end < 7200 else "too-late"


def offer(
    *, on_site, at, guard=False, trigger=False, alarm=False, refused=False, elapsed=0
):
    if (
        not guard
        or not trigger
        or alarm
        or refused
        or window(at, elapsed) != "gala"
        or not on_site
    ):
        return None
    best = max(on_site, key=chance)
    return (best, chance(best))


def references():
    evidence = json.loads((source.PUBLIC / "evidence.json").read_bytes())
    tape = source.PUBLIC / source.TAPE
    rows = source.PUBLIC / "episodes.csv.gz"
    require(
        evidence["tape"] == sha(tape.read_bytes())
        and [rows.name, 25024, sha(rows.read_bytes())] in evidence["tables"],
        "changed museum evidence",
    )
    p = gear.DATA + "/6/entries/4"
    return {
        "version": PACKAGE,
        "roles": VALUES,
        "source": sha((source.PUBLIC / "evidence.json").read_bytes()),
        "book": {
            ptr: digest(read(gear.CH, ptr))
            for ptr in (
                p,
                gear.DATA + "/7/entries/0",
                gear.DATA + "/7/entries/2/entries/14",
            )
        },
    }


def collect():
    refs = references()
    index = {
        e["stamp"]: e
        for e in source.data(source.PUBLIC / "episodes.csv.gz")
        if e["outcome"] == "contact"
    }
    require(len(index) == 2016, "wrong contacts")
    seen = Counter()
    with lzma.open(source.PUBLIC / source.TAPE) as f:
        for line in f:
            if b"staff-contact" not in line:
                continue
            _, k, v = json.loads(line)
            x = index.pop(k)
            t = v["at"]
            b = v["storage"]
            require(
                v["dead"]["status"] == "staff-contact"
                and v["award"]["free"] is None
                and not x["delivery"]
                and not x["free"]
                and int(x["identified"]) == t
                and b["contact"]["at"] == t,
                "invented outcome",
            )
            present = {i for n, _, i in b["contacts"] if n == t}
            names = gear.roster(
                {
                    "team": "patrol",
                    "subject": "Ref" if x["arm"].startswith("base") else "Wizard",
                }
            )
            require(
                "three" in present
                and present <= {"one", "examined", "three"}
                and len(present) <= 2
                and names["three"] == "Ranger",
                "unseen helper",
            )
            # A guide interrupted in the six-second exit is only a potential
            # speaker if the GM permits them to stop and remain in earshot.
            team = tuple(names[i] for i in sorted(present))
            free = offer(on_site=team, at=t, guard=True, trigger=True)
            solo = offer(on_site=["Ranger"], at=t, guard=True, trigger=True)
            require(
                offer(on_site=team, at=t, trigger=True) is None, "worker became guard"
            )
            seen[
                (
                    x["mode"],
                    x["case"],
                    x["arm"],
                    t,
                    window(t),
                    ",".join(team),
                    b["at"]["holder"] or "floor",
                    b["fitted"],
                    solo[1] if solo else "",
                    free[0] if free else "",
                    free[1] if free else "",
                )
            ] += 1
    require(not index and sum(seen.values()) == 2016, "unmatched people")
    fields = (
        "mode",
        "case",
        "arm",
        "at",
        "window",
        "who",
        "held",
        "fitted",
        "ifRanger",
        "ifSpeaker",
        "ifAllowed",
    )
    return refs, [
        dict(zip(fields, k, strict=True)) | {"n": n, "delivery": None}
        for k, n in sorted(seen.items())
    ]


if __name__ == "__main__":
    print(cold(Path(sys.argv[1])))
    print(len(collect()[1]))
