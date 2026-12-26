"""Reconstruct rescue outcomes without granting them from payments or end-of-day HP."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure import stages_report as prior
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import rescue_window as gate
    from . import road_verdict as engine
else:
    import rescue_window as gate
    import road_verdict as engine

PUBLIC = ROOT / "docs/work-notes/road-safety-20261225"
TAPE = "checkpoints.jsonl.xz"
GRIDS = prior.play.MODES


def health(row):
    require(
        len(row) == 10 and all(type(x) is int and x >= 0 for x in row), "invalid board"
    )
    at, up, stable, dead, dying, ongoing, active, hidden, enemies, in_play = row
    require(
        at > 0
        and up | stable | dead | dying == 7
        and sum(t.bit_count() for t in (up, stable, dead, dying)) == 3
        and max(ongoing, hidden, active) <= 7
        and 0 <= in_play <= enemies <= 3,
        "unknown or overlapping lives",
    )


def admit(key, record, trace, delivered, endpoint=None):
    before, (end, after), homes, landed = trace
    health(before)
    health(after)
    tick, up, stable, dead, unstable, burning, active, vanished, foes, _targetable = (
        after
    )
    require(
        before[0] <= tick
        and not before[3] & ~dead
        and not unstable
        and end in ("cleared", "incapacitated", "fallen", "away", "window"),
        "unresolved order",
    )
    require(end != "cleared" or not foes, "unseen enemy is still present")
    sent = record[2]
    require(
        type(sent) is int
        and 0 <= sent <= 7
        and record[5] + record[6] == len(homes) == len(landed) <= 1,
        "travel claim",
    )
    if landed:
        ((p, caster, trip, slot, scroll, arrival),) = landed
        require(
            homes == [["linked", "home", [], 0, 0]]
            and p == sent
            and caster == record[8] in range(1, 5)
            and trip == 1
            and slot == record[5]
            and scroll == record[6]
            and arrival == before
            and not sent & ~before[1]
            and not sent & (burning | vanished | before[5] | before[7])
            and not sent & ~up
            and end != "incapacitated"
            and (end == "away") == (sent == 7)
            and active == (7 if end == "away" else 7 ^ sent)
            and not delivered
            and endpoint is None,
            "unverified journey",
        )
    else:
        require(
            end not in ("away", "fallen") and not sent and active == 7, "unpaid escape"
        )
    require((end == "cleared") == bool(record[10]), "changed road outcome")
    # A portal can certify some people before the original encounter ends.
    # Do not read their health from a compressed, re-indexed list of those left behind.
    cut = gate.Checkpoint(
        key,
        tick,
        prior.CURRENT.targets,
        up,
        stable,
        dead,
        7 ^ sent if end == "cleared" else 0,
        sent,
        ongoing=burning,
        uncertain=vanished,
    )
    claim = gate.Rescue(cut)
    state = claim.accepted()
    require([state.safe, state.dead] == record[:2], "different from original verdict")
    # The checkpoint is closed here. This does not declare the whole day irrecoverable.
    score = prior.CURRENT.read(
        claim.result(closed=state.dead), True if delivered else None
    )
    count = state.safe.bit_count()
    require(12 * score[0] == count + 9 * int(delivered), "overlap")
    earned_later = 0
    if endpoint is not None:
        deployed, _living, _dead, later = endpoint
        require(
            not deployed & ~state.safe
            and not later & ~deployed
            and _dead == later | state.dead
            and not _dead & _living
            and not _living & ~state.safe,
            "mixed patrol",
        )
        earned_later = (later & state.safe).bit_count()
    return Counter(
        n=1,
        first=count,
        dead=dead.bit_count(),
        unknown=state.open.bit_count(),
        passed=int(end == "cleared"),
        stableInDanger=(state.open & stable).bit_count(),
        awakeInDanger=(state.open & up).bit_count(),
        stableSafe=(state.safe & stable).bit_count(),
        neededAid=(state.safe & before[4]).bit_count(),
        transfer=int(bool(landed)),
        carried=sent.bit_count(),
        onlyByTransfer=(sent if end != "cleared" else 0).bit_count(),
        paidEmpty=int(bool(landed) and not sent),
        stillFought=int(bool(landed) and sent != 7),
        securedAfter=int(bool(landed) and bool(state.safe & ~sent)),
        heldTheRoad=(state.safe & ~sent).bit_count() if landed else 0,
        withoutTravel=count if not landed else 0,
        originalFailed=int(end == "incapacitated"),
        stationDeath=earned_later,
        finish=int(delivered),
        low=int(score[0] * 12),
        high=int(score[1] * 12),
        securedAll=int(count == 3),
        stillOpen=int(bool(state.open)),
    )


def run(stream):
    groups = defaultdict(Counter)
    events = []
    with (
        lzma.open(prior.SOURCE / prior.play.archived.TAPE) as ledger,
        lzma.open(prior.OUTPUT / prior.TAPE) as post,
    ):
        for no, case in enumerate(engine.replay.model.fresh()):
            tag, respond, stand, edits = json.loads(next(ledger))
            scene, arrivals, _late, cover = json.loads(next(post))
            seed, records = json.loads(next(stream))
            require(
                tag == seed == scene == case[0]
                and len(records) == 164
                and len(respond) == len(stand) == len(cover) == 82,
                "wrong trial",
            )
            revisions = {(a, i, g): v for a, i, g, v in edits}
            actual = {(a, i, g): (h, v) for a, i, h, g, v in arrivals}
            require(
                len(actual) == len(arrivals) and len(revisions) == len(edits),
                "duplicate receipt",
            )
            for pos, (ix, hand, mode, arm, register, *obs) in enumerate(records):
                ref = (respond if arm == "respond" else stand)[pos // 2]
                require(
                    ix == pos // 4
                    and mode == sorted(GRIDS)[pos // 2 % 2]
                    and arm == engine.ORDERS[pos % 2]
                    and ref[:2] == [hand, mode]
                    and ref[2][0] == register,
                    "changed witness",
                )
                key = (arm, ix, mode)
                s, body = prior.play.archived.apply_guard(
                    Counter(), ref[2], revisions, key
                )
                arrived = bool(body and body[0][prior.play.DETAIL.index("arrived")])
                delivered = bool(body and body[1][prior.play.RESULT.index("delivery")])
                end = None
                if arrived:
                    name, row = actual.pop(key)
                    require(
                        name == hand and row[:2] == [register[:11], body[:2]],
                        "wrong arrival",
                    )
                    end = row[2]
                outcome = admit(str((seed, key)), s, obs, delivered, end)
                if outcome["securedAfter"] or outcome["neededAid"]:
                    events.append(
                        {
                            "seed": seed,
                            "grid": mode,
                            "arm": arm,
                            "index": ix,
                            "begin": obs[0][0],
                            "end": obs[1][1][0],
                            "first": s[0],
                            "sent": s[2],
                            "dying": obs[0][4],
                            "securedAfter": outcome["heldTheRoad"],
                            "newlySafe": outcome["neededAid"],
                        }
                    )
                for batch in ("all", "ab"[no // 286]):
                    groups[mode, batch, arm, ix].update(outcome)
            require(not actual and not revisions, "missed arrival")
        require(
            not ledger.read(1) and not post.read(1) and not stream.read(1), "extra data"
        )
    rows = []
    for row in data(prior.OUTPUT / "groups.csv"):
        if row["arm"] not in engine.ORDERS:
            continue
        k = (row["grid"], row["batch"], row["arm"], int(row["index"]))
        sample = groups[k]
        ordinary = groups[k[:3] + (0,)]
        require(
            all(
                sample[x] == int(row[y])
                for x, y in [
                    ("first", "first"),
                    ("finish", "finish"),
                    ("unknown", "unresolved"),
                    ("dead", "losses"),
                    ("carried", "passengers"),
                    ("transfer", "trip"),
                    ("n", "n"),
                    ("stationDeath", "laterLoss"),
                ]
            )
            and sample["first"]
            == sample["carried"] + sample["withoutTravel"] + sample["heldTheRoad"]
            and sample["low"] * 25 == int(row["score300"])
            and sample["low"] == int(row["lower"])
            and sample["high"] == int(row["upper"]),
            "mismatched accounts",
        )
        rows.append(
            dict(
                grid=k[0],
                batch=k[1],
                arm=k[2],
                index=k[3],
                **sample,
                rescueNet=sample["first"] - ordinary["first"],
                net=sample["low"] - ordinary["low"],
            )
        )
    require(len(rows) == len(groups) == 492, "partial review")
    return {"people": rows, "continuations": events}


def metadata(root):
    return {
        "rankEligible": False,
        "trialShare": "1/4",
        "targets": list(prior.CURRENT.targets),
        "policy": "verified-rescue-v1",
        "schema": 1,
        "distance": prior.measurement(),
        "tape": sha((root / TAPE).read_bytes()),
        "inputs": [
            sha((x / "evidence.json").read_bytes())
            for x in (prior.SOURCE, prior.OUTPUT)
        ],
        "programs": {
            p.name: sha(p.read_bytes())
            for p in map(
                Path,
                (
                    __file__,
                    gate.__file__,
                    engine.__file__,
                    engine.replay.__file__,
                    engine.replay.trip.__file__,
                    engine.replay.road.__file__,
                    prior.__file__,
                    prior.score.__file__,
                ),
            )
        },
    }


def publish(source, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    require(
        {p.name for p in source.iterdir()}
        == {f"{c[0]}.json" for c in engine.replay.model.fresh()},
        "incomplete group",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=5) as f:
        for case in engine.replay.model.fresh():
            f.write((source / f"{case[0]}.json").read_bytes() + b"\n")
    with lzma.open(out / TAPE) as f:
        tables = run(f)
    state = metadata(out)
    state["files"] = [save(out, n, rows) for n, rows in tables.items()]
    (out / "evidence.json").write_bytes(encode(state) + b"\n")


def verify(root=PUBLIC):
    header = json.loads((root / "evidence.json").read_bytes())
    files = header.pop("files")
    require(
        header == metadata(root)
        and {p.name for p in root.iterdir()}
        == {TAPE, "evidence.json", *(k[0] for k in files)},
        "version",
    )
    with lzma.open(root / TAPE) as f:
        tables = run(f)
    for (name, rows), (path, n, h) in zip(tables.items(), files, strict=True):
        require(
            path == name + ".csv"
            and n == len(rows)
            and h == sha((root / path).read_bytes())
            and data(root / path) == [{k: str(v) for k, v in d.items()} for d in rows],
            "different results",
        )
    return len(tables["people"]), len(tables["continuations"])


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
