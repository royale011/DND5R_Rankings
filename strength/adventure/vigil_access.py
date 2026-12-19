"""Check the first withdrawal again with the preparation probe and no new action."""

import argparse
import json
from pathlib import Path

from . import vigil_ledger as ledger
from . import vigil_spells as probe
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .receipt_report import csv
from .validation import digest, encode, verify_bundle

PUBLIC = ledger.PUBLIC.with_name("vigil-access-20261216")


def references():
    result = {}
    for lang in ("src", "cn"):
        root = ROOT / f"5etools-{lang}" / "data"
        spells = json.loads((root / "spells/spells-xphb.json").read_bytes())["spell"]
        dragon = json.loads((root / "bestiary/bestiary-xmm.json").read_bytes())[
            "monster"
        ][5]
        if lang == "src":
            require(
                dragon["name"] == "Adult Black Dragon"
                and dragon["save"]["wis"] == "+6"
                and "4/Day in Lair" in dragon["trait"][1]["name"]
                and [spells[k]["name"] for k in (56, 331, 348)]
                == ["Command", "Suggestion", "Telekinesis"]
                and spells[331]["range"]["distance"]["amount"] == 30
                and spells[331]["duration"][0]["concentration"],
                "changed spell or resistance",
            )
        result[lang] = [
            digest(x) for x in (dragon, spells[56], spells[331], spells[348])
        ]
    return result


def read(work):
    tag, heads = json.loads((work / "complete.json").read_bytes())
    files = {}
    items = []
    for header in heads:
        uid, a, b = header[-3:]
        files[uid] = verify_bundle(work / uid, uid)
        x, y, data = json.loads((work / f"{uid}-0.json").read_bytes())
        require((a, b) == (x, y) and digest(data) == y, "probe drift")
        for entry in data:
            exit_state = entry.pop("exit")
            items.append([digest(exit_state), entry])
    return {"code": tag, "heads": heads, "files": files, "items": items}


def render(index):
    meta = json.loads((ledger.PUBLIC / "inputs.json").read_bytes())
    pool = list(
        map(json.loads, (ledger.PUBLIC / "pool.jsonl").read_bytes().splitlines())
    )
    matched = {}
    for phase in ("main", "healed"):
        for m, side, arm, plan, seed, _, ix, jx in map(
            json.loads, (ledger.PUBLIC / (phase + ".jsonl")).read_bytes().splitlines()
        ):
            if arm == "hand" and plan in ("secure", "pair"):
                matched[phase, m, side, seed] = (pool[ix][1], pool[jx])
    require(
        index["code"] == sha((HERE / "vigil_spells.py").read_bytes()),
        "changed observer",
    )
    it = iter(index["items"])
    table = []
    used = set()
    for (phase, m, side, _, jobs), head in zip(
        probe.schedule(), index["heads"], strict=True
    ):
        old, uid, a, b = head[-4:]
        (prev,) = [
            x[-2]
            for x in meta["runs"][phase][1]
            if x[0] == m and (side is None or x[1] == side)
        ]
        files = index["files"][uid]
        original = meta["programs"][old]
        require(
            head[:3] == [phase, m, side]
            and old == prev
            and digest(files) == uid
            and set(files) == set(original)
            and [k for k in files if files[k] != original[k]] == ["perch_day.mjs"]
            and a == digest(jobs),
            "not a read-only probe",
        )
        used.add(uid)
        raw = []
        for q in jobs:
            seed = q["world"]["seed"]
            first, post = matched.pop((phase, m, side, seed))
            key, state = next(it)
            require(
                seed == state["seed"] and key == digest(first), "different withdrawal"
            )
            raw.append({**state, "exit": first})
            roster = state["roster"]
            require(
                [x["cls"] for x in roster]
                == ["Ref" if side else "Wizard", "Guard", "Bard", "Guide"],
                "wrong team",
            )
            bard = roster[2]
            prepared = bard["spells"]
            # The source inventory may include the entire class list for cantrips.
            # Only compare actually prepared levelled spells here.
            require(
                bard["dc"] == 17
                and "Suggestion" in prepared
                and "Dimension Door" in prepared
                and all(
                    not {"Telekinesis", "Command"}.intersection(x["spells"])
                    for x in roster
                ),
                "new spell needs an actual check",
            )
            charges = 4 - sum(
                int(ev[-2])
                for ev in first["record"]["combat"]["tape"]
                if ev[2] == "save" and ev[3] == "Sablewing"
            )
            require(
                state["remaining"] == charges == 4
                and post["defender"]["owner"]
                and post["departed"]["who"] == "warlock"
                and post["end"]["gems"][1][2].startswith("vigil-custody/"),
                "unverified custody or resistance",
            )
            table.append(
                {
                    "phase": phase,
                    "grid": m,
                    "seed": seed,
                    "seat": roster[0]["cls"],
                    "bardDC": bard["dc"],
                    "remaining": charges,
                    "suggestionPrepared": 1,
                    "commandPrepared": 0,
                    "telekinesisPrepared": 0,
                    "secondLevelSlots": first["end"]["people"][2][8][1],
                    "reentryCaster": "Bard",
                    "proof": key,
                }
            )
        require(digest(raw) == b, "unmatched raw read")
    require(
        not matched and next(it, None) is None and used == set(index["files"]),
        "uncovered hand branch",
    )
    files = {"inputs.json": encode(index), "availability.csv": csv(table)}
    files["summary.json"] = encode(
        {
            "rankEligible": False,
            "scope": "hand-preparation-only",
            "probes": len(table),
            "rules": references(),
            "checks": sha((HERE / "vigil_access.py").read_bytes()),
            "parent": sha((ledger.PUBLIC / "summary.json").read_bytes()),
            "files": {k: sha(v) for k, v in files.items()},
        }
    )
    return files


def verify(path=PUBLIC):
    files = render(json.loads((path / "inputs.json").read_bytes()))
    require(
        set(files) == {p.name for p in path.iterdir()}
        and all((path / k).read_bytes() == v for k, v in files.items()),
        "changed conditions",
    )
    return json.loads(files["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path, nargs=2)
    a = p.parse_args()
    if a.generate:
        src, dest = a.generate
        require(
            not dest.exists() and not dest.resolve().is_relative_to(ROOT),
            "new external output",
        )
        files = render(read(src))
        for k, v in files.items():
            write(dest / k, v)
        status = json.loads(files["summary.json"])
    else:
        status = verify()
    print(status["probes"])
