"""Evidence and independent settlement for the end of the 2A street mission."""

import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import (
    giants_sources,
    grid_policy,
)
from . import raiders_recovery as old
from . import raiders_report as previous
from . import town_handoff as transfer
from . import town_heat as heat
from . import town_result as results
from . import town_watch as watch
from .captive_report import data
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import sha
from .validation import digest, encode

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/town-departure-20261223"
FILES = ("endings", "exits", "clock", "totals", "pairs", "shifts", "history")


def file(k):
    require(k in FILES, "unknown exhibit")
    return k + ".csv" + (".gz" if k in ("endings", "exits", "clock", "pairs") else "")


def pins():
    programs = [
        "town_" + k + ".py"
        for k in ("watch", "handoff", "heat", "clock", "result", "departure")
    ]
    return {
        f.relative_to(ROOT).as_posix(): sha(f.read_bytes())
        for f in [
            *[HERE / k for k in programs],
            previous.PUBLIC / "evidence.json",
            old.PUBLIC / "evidence.json",
            previous.HERE / "raiders_tables.py",
            previous.HERE / "grid_policy.py",
            previous.HERE / "passage_targets.json",
        ]
    }


def rules():
    items = {
        k: v[:2]
        for k, v in giants_sources.RECORDS.items()
        if k in ("life", "movement", "attack", "T2", "turn", "Commoner", "Magmin")
    }
    items.update(
        {
            "burning": ("trapshazards.json", "/hazard/7"),
            "inferno": ("trapshazards.json", "/hazard/42"),
            "order": ("variantrules.json", "/variantrule/199"),
            "prone": ("conditionsdiseases.json", "/condition/23"),
            "return": (
                "adventure/adventure-skt.json",
                "/adventureData/0/data/2/entries/5/entries/5/entries/9",
            ),
        }
    )
    return {f + "#" + ptr: digest(read(f, ptr)) for f, ptr in items.values()}


def rows(k, folder=PUBLIC):
    return data(folder / file(k))


def verify(folder=PUBLIC):
    h = json.loads((folder / "evidence.json").read_bytes())
    require(
        h["schema"] == "local-departure-v1"
        and h["rankEligible"] is h["scoresWritten"] is False
        and h["files"] == pins()
        and h["sources"] == rules()
        and [k for k, n, s in h["tables"]] == [file(k) for k in FILES],
        "stale terminal report",
    )
    parent = previous.verify()
    old.verify()
    require(
        not set(h["distance"]["quarantined"]) - {"square"}
        and h["distance"]["primary"]
        == ("alternating" if h["distance"]["quarantined"] else "square")
        and h["primary"]
        == (
            "alternating"
            if "alternating" in (parent["primary"], h["distance"]["primary"])
            else "square"
        ),
        "two valid grids required",
    )
    for filename, n, check in h["tables"]:
        f = folder / filename
        require(
            sha(f.read_bytes()) == check and len(data(f)) == n > 0,
            "wrong trace " + filename,
        )
    require(
        len(rows("exits", folder))
        == 96 * (2 - len(h["distance"]["quarantined"])) * len(results.ARMS) * 3,
        "incomplete terminal matrix",
    )
    expected = set(grid_policy.MODES) - set(h["distance"]["quarantined"])
    require(
        h["primary"] == h["distance"]["primary"]
        and all(
            {r["grid"] for r in rows(k, folder)} == expected
            for k in ("exits", "totals", "pairs", "shifts")
        )
        and all(r["grid"] in expected for r in rows("clock", folder)),
        "reintroduced rejected grid",
    )
    return h


def restore(evidence):
    records = {v["key"]: v for v in evidence}
    require(len(records) == len(evidence), "repeated evidence")
    needed = set()
    for row in previous.rows("battles"):
        if row["trial"] == "previous":
            continue
        key = watch.key(row)
        src = records[key]
        s = json.loads(src["state"])
        last = json.loads(src["party"])
        require(src["receipt"] == digest([key, s, last]), "mismatched local scene")
        needed.add(key)
        yield row, s, last
    require(needed == set(records), "unreachable input")


def measure(episodes, *, ancestor=None):
    if ancestor is None:
        ancestor = previous.verify()["primary"]
    require(ancestor in grid_policy.MODES, "unknown prior ruler")
    observations = []
    timelines = []
    evidence = {}
    audits = {k: {} for k in grid_policy.MODES}
    for row, x, last in episodes:
        require(row["trial"] != "previous", "old cutoff")
        stamp = watch.key(row)
        seal = digest([stamp, x, last])
        if stamp not in evidence:
            evidence[stamp] = {
                "key": stamp,
                "state": encode(x).decode(),
                "party": encode(last).decode(),
                "receipt": seal,
            }
        else:
            require(
                seal == evidence[stamp]["receipt"], "same history, different property"
            )
        who = results.identity(row)
        for w in heat.MODES:
            mark = who[1:] + (w,)
            require(mark not in audits[who[0]], "duplicate")
            try:
                reading, events = results.close(row, x, last, w)
                audits[who[0]][mark] = None
            except grid_policy.RangeConflict as exc:
                audits[who[0]][mark] = str(exc)
                continue
            observations.append(reading)
            timelines.extend(events)

    def check(mode, key, error):
        if error is not None:
            raise grid_policy.RangeConflict(error)

    choice = grid_policy.choose(audits, check)
    if ancestor == "alternating" and choice["primary"] == "square":
        choice = {
            "primary": "alternating",
            "quarantined": {"square": [["prior", "earlier encounter geometry"]]},
        }
    # A quarantined reading cannot be replaced with a zero. Withdraw the
    # entire grid, including both sides, from its summaries.
    accepted = [r for r in observations if r["grid"] not in choice["quarantined"]]
    timelines = [r for r in timelines if r["grid"] not in choice["quarantined"]]
    g, summaries, pairs = results.totals(
        accepted, tuple(k for k in grid_policy.MODES if k not in choice["quarantined"])
    )
    changes, history = results.compare(
        g, tuple(k for k in grid_policy.MODES if k not in choice["quarantined"])
    )
    return {
        "endings": list(evidence.values()),
        "exits": accepted,
        "clock": timelines,
        "totals": summaries,
        "pairs": pairs,
        "shifts": changes,
        "history": history,
    }, choice


def emit(raw, work, folder):
    require(
        all(
            not p.resolve().is_relative_to(ROOT.resolve()) for p in (raw, work, folder)
        ),
        "external output",
    )
    payload, decision = measure(transfer.handoff(raw, work))
    require(len(payload["endings"]) > 0, "empty study")
    ancestor = previous.verify()["primary"]
    folder.mkdir(parents=True)
    meta = {
        "schema": "local-departure-v1",
        "rankEligible": False,
        "scoresWritten": False,
        "files": pins(),
        "sources": rules(),
        "distance": decision,
        "primary": "alternating"
        if "alternating" in (ancestor, decision["primary"])
        else "square",
        "tables": [
            save(folder, k, payload[k], compress=file(k).endswith(".gz")) for k in FILES
        ],
    }
    (folder / "evidence.json").write_text(
        json.dumps(meta, sort_keys=True, indent=2) + "\n"
    )
    verify(folder)
    print(meta["primary"], [(k, n) for k, n, _ in meta["tables"]])


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        emit(*map(Path, sys.argv[1:4]))
