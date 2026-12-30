"""ICC Safe Haven controls. Use the project's existing rest receipt authority."""

import json
import subprocess
import sys
from itertools import product
from pathlib import Path

from strength.adventure import frost_response as aid
from strength.adventure import frost_transit as history
from strength.adventure import opening_checks as verified
from strength.adventure import opening_index as idx
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/haven-20261226"
GROUP = (
    "Wizard",
    "Warlock/Celestial Patron/XPHB",
    "Paladin",
    "Monk/Warrior of Mercy/XPHB",
)
HOUR = 3600


def proof():
    pins = json.loads((HERE / "spire_rest.json").read_bytes())
    require(len(pins) == 20, "rest references missing")
    for k, h in pins.items():
        require(digest(read(*k.split("#"))) == h, "safety conditions changed")
    history.run()
    return {
        "rankEligible": False,
        "sources": digest(pins),
        "program": {
            p.name: sha(p.read_bytes())
            for p in (Path(__file__), HERE / "rest.mjs", HERE / "spire_rest.mjs")
        },
        "previous": sha((history.PUBLIC / "evidence.json").read_bytes()),
    }


def chosen(root):
    require(
        verified.verify()["raw"] == json.loads((root / "manifest.json").read_bytes()),
        "wrong roster",
    )
    profile = {
        k: g[0][1][0] for k, t, lv, v, g in idx.records(root) if lv == 16 and k in GROUP
    }
    with idx.full_vocabulary():
        cards = [idx.options(k, 16, 0, 0)[0][1][0] for k in GROUP]
    require(
        [digest(c) for c in cards] == [profile[k]["proof"] for k in GROUP]
        and [v["hp"] for v in cards] == [130, 147, 132, 115]
        and all(v["level"] == 16 for v in cards)
        and "Maze" in cards[0]["known"]
        and "Dimension Door" in cards[1]["known"]
        and "Death Ward" in cards[2]["known"]
        and cards[3]["speed"] == 55,
        "initial state",
    )
    return [profile[k]["proof"] for k in GROUP]


def initial(*, valid=True, ready=False, hp=45):
    # Deliberately exhausted tracked pools, not an estimate of what the
    # characters spent crossing the preceding rooms.
    return {
        "now": 2 * HOUR,
        "goldCP": 5000,
        "healing": 1,
        "wardUntil": 8 * HOUR,
        "team": [
            {
                "id": k,
                "max": v,
                "hp": hp,
                "dead": False,
                "act": hp > 0,
                "last": 0,
                "h1": valid,
                "l6": ready,
            }
            for k, v in zip(GROUP, (130, 147, 132, 115), strict=True)
        ],
        "pool": {
            "fourth": 0,
            "eighth": 0,
            "pact": 0,
            "light": 0,
            "hands": 0,
            "focus": 0,
            "book": True,
            "cunning": False,
            "arcaneRecovery": True,
        },
    }


def request(kind):
    return {
        "kind": kind,
        "deathwhisper": True,
        "clearPath": True,
        "deadline": None,
        "wait": True,
        "recoverFours": 2 if kind == "short" else 0,
    }


def replay(pairs):
    cmd = ["node", "--v8-pool-size=1", str(HERE / "spire_rest.mjs")]
    return json.loads(subprocess.check_output(cmd, input=encode(pairs)))


def scenarios():
    for kind, (ready, home, healthy, safe), deadline in product(
        ("direct", "short", "long"),
        (
            (False, True, True, True),
            (True, True, True, True),
            (False, False, True, True),
            (False, True, False, True),
            (False, True, True, False),
        ),
        (0, 3600, 3671, 3672, 14400, 79224, None),
    ):
        state = initial(valid=home, ready=ready, hp=45 if healthy else 0)
        q = request(kind) | {
            "deathwhisper": safe,
            "deadline": state["now"] + deadline if deadline is not None else None,
        }
        yield state, q


def trials():
    pairs = list(scenarios())
    meetings = replay(pairs)
    for (s, q), result in zip(pairs, meetings, strict=True):
        st = result["state"]
        resources = st["pool"]
        returned = result["status"] == "returned"
        p = s["team"][0]
        if q["kind"] == "direct" or not returned:
            require(
                s == st and not result["events"], "free recovery or changed inventory"
            )
        elif q["kind"] == "short":
            require(
                result["elapsed"] == 3600 + (48 if p["l6"] else 72)
                and (
                    resources["fourth"],
                    resources["eighth"],
                    resources["pact"],
                    resources["light"],
                    resources["hands"],
                    resources["focus"],
                )
                == (2, 0, 3, 0, 0, 16),
                "wrong short rest",
            )
        else:
            require(
                st["now"] == 24 * HOUR + 24
                and resources["fourth"] == 3
                and resources["eighth"] == 1
                and resources["hands"] == 80
                and resources["light"] == 17
                and not result["wardActive"],
                "wrong long rest",
            )
        # Verify the action window, not healing by definition.
        w = aid.Window(30)
        pair = aid.Tools(door=bool(resources["pact"]), light=bool(resources["light"]))
        mercy = aid.Tools(55, focus=resources["focus"], mercy=True)
        pal = aid.Tools(lay=bool(resources["hands"]))

        def can(t, h, w=w):
            return bool(aid.methods(t, h, w))

        yield dict(
            plan=q["kind"],
            activeH1=p["h1"],
            activeL6=p["l6"],
            conscious=p["act"],
            safe=q["deathwhisper"],
            available=None if q["deadline"] is None else q["deadline"] - s["now"],
            status=result["status"],
            elapsed=result["elapsed"],
            ward=result["wardActive"],
            **resources,
            monkAlone=can(mercy, aid.Tools()),
            celestialAlone=can(pair, aid.Tools()),
            wizardAndPaladin=can(aid.Tools(maze=bool(resources["eighth"])), pal),
            trace=digest(result),
            rankEligible=False,
        )


def run(root=None, out=None):
    m = proof()
    if out is not None:
        require(
            not out.exists()
            and all(
                not t.resolve().is_relative_to(ROOT.resolve()) for t in (out, root)
            ),
            "external workspace",
        )
        m["choices"] = chosen(root)
        out.mkdir()
        m["table"] = save(out, "rest", list(trials()))
        (out / "evidence.json").write_bytes(encode(m))
        return
    meta = json.loads((PUBLIC / "evidence.json").read_bytes())
    file, n, h = meta.pop("table")
    choices = meta.pop("choices")
    require(
        meta == m
        and len(choices) == 4
        and file == "rest.csv"
        and n == 105
        and sha((PUBLIC / file).read_bytes()) == h,
        "changed inputs",
    )
    require(
        data(PUBLIC / file)
        == [
            {k: str(v) if v is not None else "" for k, v in row.items()}
            for row in trials()
        ],
        "replay changed",
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
