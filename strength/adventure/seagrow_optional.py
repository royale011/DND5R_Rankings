"""Re-check Runara only after resolving the changed battles, never in main scores."""

import csv
import sys
from pathlib import Path

from strength.adventure import aftermath_edition as source
from strength.adventure import (
    chain_catalog,
    seagrow_check,
    seagrow_crossing,
    temple_return,
)
from strength.adventure.aid_edition import seal
from strength.adventure.cove_eye_edition import install
from strength.adventure.departure.routine_runner import load, save
from strength.adventure.field_profiles import require
from strength.adventure.live_pilot import encode, sha
from strength.adventure.seagrow_rescue_report import EXPECTED, NAMES
from strength.adventure.validation import digest
from strength.storage import ROOT

HERE = Path(__file__).parent
DATA = ROOT / "docs/work-notes/seagrow-rescue-20261218"
ROOM = "adventure/fungi.mjs"
DRIVER = "temple_return.mjs"


def parent(folder, dest):
    files = source.files(folder)
    # The historical adapter recognizes B6 and the vent. Apply it to an
    # isolated child, then extend both recovery and pickup to the threshold.
    install(
        files,
        ROOM,
        [
            (
                "if(!clearRoom()||!['b6','vent','threshold'].includes(at(id))",
                "if(!clearRoom()||!['b6','vent'].includes(at(id))",
            )
        ],
    )
    old = seal(dest, files)
    child = temple_return.assemble(old, dest)
    files = source.files(child)
    install(
        files,
        ROOM,
        [
            (
                "for(const from of ['b6','vent'])edges.push",
                "for(const from of ['b6','vent','threshold'])edges.push",
            ),
            (
                "actor(id).hp===0&&['b6','vent'].includes(at(id))",
                "actor(id).hp===0&&['b6','vent','threshold'].includes(at(id))",
            ),
            (
                "||(clearRoom()&&['b6','vent'].includes(at(id)))",
                "||(clearRoom()&&['b6','vent','threshold'].includes(at(id)))",
            ),
        ],
    )
    return seal(dest, files).name


def script():
    files = {DRIVER: (temple_return.HERE / DRIVER).read_bytes()}
    install(
        files,
        DRIVER,
        [
            ("    pursuit: 'active',", "    pursuit: 'active',response:c.response,"),
            (
                "  assert.equal(before.openedAt, c.opened);",
                """  assert.equal(before.openedAt, c.opened);
  assert.ok(before.battle.verifiedFinish);
  assert.deepEqual(before.battle.active,c.active);
  assert.equal(before.at,c.at);
  assert.deepEqual(p.ids.map(id=>t.session.position(id).at),c.positions);
  assert.deepEqual(t.day.party.map(m=>m.hp),c.hp);
  assert.equal(t.session.position('fire-snake').at==='threshold' && c.liveSnake,c.lane);
  // No in-place shortcut: the time and route remain payable in the
  // explicitly conditional return, even when the snake may still be there.
  """,
            ),
            ("['stay', 'return', 'one-before', 'exact']", "['stay','return']"),
        ],
    )
    return files[DRIVER]


def cohorts():
    evidence = chain_catalog.read(
        "adventure/adventure-dosi.json", "/adventureData/0/data" + temple_return.LOC
    )
    require(digest(evidence) == seagrow_check.PINS[temple_return.LOC], "rescue text changed")
    out = []
    files = {}
    for tag, root in [("primary", DATA), ("repeat", DATA / "repeat")]:
        data = root / "trials.json.gz"
        raw = load(data)
        files[tag] = sha(data.read_bytes())
        require(raw["paths"] == EXPECTED and not raw["rankEligible"], "unexpected openings")
        rows = [r for r in raw["rows"] if r["condition"] == "primary"]
        positive = [r for r in rows if r["status"] == "SSSS" and r["endState"] == "SSSS"]
        require(len(positive) == sum(r["status"] == "SSSS" for r in rows), "missing recovery state")
        controls = [
            next(r for r in rows if "D" in r["status"] and "S" in r["status"]),
            next(r for r in rows if r["status"] == "AAAA" and r["released"]),
        ]
        for r in positive + controls:
            require(r["verified"], "cannot call rescue before encounter ends")
            terminal = r["status"] == "SSSS"
            if terminal:
                require(r["opened"] is not None and r["active"], "unreviewed new room condition")
            out.append(
                dict(
                    tag=tag,
                    original=r["index"],
                    **{
                        k: r[k]
                        for k in (
                            "response",
                            "key",
                            "armor",
                            "geometry",
                            "policy",
                            "seed",
                            "opened",
                            "active",
                            "positions",
                            "hp",
                        )
                    },
                    at=r["clock"],
                    delivery=r["delivered"],
                    dead=[role for role, s in zip(("wizard", *NAMES[1:]), r["status"]) if s == "D"],
                    terminal=terminal,
                    remaining=len(r["active"]),
                    liveSnake="fire-snake" in r["active"],
                    lane="fire-snake" in r["active"] and bool(r["snake"] % 2),
                )
            )
    return out, files


def inspect(cases, outcomes):
    keys = {
        (i, m)
        for i, x in enumerate(cases)
        for m in (("stay", "return") if x["terminal"] else ("ineligible",))
    }
    require(
        len(outcomes) == len(keys) and keys == {(z["index"], z["mode"]) for z in outcomes},
        "unmatched follow-up",
    )
    rows = []
    for z in outcomes:
        x = cases[z["index"]]
        if not x["terminal"]:
            require(z["rejected"], "not an eligible unconscious team")
            continue
        require(
            z["origin"] == x["at"] and z["rescuedAt"] == x["at"] + 1800 and z["unchangedSlots"],
            "unpaid recovery",
        )
        if z["mode"] == "stay":
            require(z["received"] is None and z["observed"] == 0, "free gift")
            continue
        require(
            z["ready"] <= z["departed"] < z["returned"] < z["received"] == 64800 < z["tarakAt"]
            and z["observed"] == 32.5,
            "unpaid trip",
        )
        rows.append(
            dict(
                group=x["tag"],
                index=x["original"],
                key=x["key"],
                mode=x["response"],
                at=x["at"],
                liveSnake=x["liveSnake"],
                snakeAtThreshold=x["lane"],
                ready=z["ready"],
                returned=z["returned"],
                conditionalGift=z["received"],
                tarakAt=z["tarakAt"],
            )
        )
    return rows


def run(base, dest, workers):
    require(not dest.is_relative_to(ROOT) and not base.is_relative_to(ROOT), "external scratch only")
    dest.mkdir()
    cases, files = cohorts()
    parents = {k: parent(base / name, dest) for k, name in EXPECTED.items()}
    (dest / "targets.json").write_bytes(encode(dict(parents=parents, cases=cases)))
    js = dest / "temple.mjs"
    js.write_bytes(script())
    results = seagrow_crossing.jobs(js, dest, workers, "party")
    rows = inspect(cases, results)
    path = dest / "optional.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    save(
        dest / "optional.json.gz",
        dict(
            rankEligible=False,
            parents=parents,
            cases=cases,
            inputs=files,
            results=results,
            script=sha(js.read_bytes()),
            producer=sha(Path(__file__).read_bytes()),
            summary=sha(path.read_bytes()),
        ),
    )
    print(len(rows), len(results))


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), int(sys.argv[3]))
