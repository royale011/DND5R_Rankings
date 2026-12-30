"""Observer for true turn starts. Reopen only actual departures on the original paired rolls."""

import base64
import gzip
import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import responder_exact as runner
from . import slot_report as parent
from . import slot_road as old
from .chain_catalog import require
from .ritual_trials import load, record
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
COMBAT = "runtime/standard/tier-adventure-days/trial/combat.mjs"
CLOCK = "adventure/battle_clock.mjs"
TAG = old.TAG
TURNS = old.road.TURNS
LOG = old.road.LOG
change = old.road.change
ARMS = ("two", "support", "intervene", "ordered", "front")


def clock(files, cave=False):
    files["adventure/turn_tape.mjs"] = (HERE / "turn_tape.mjs").read_bytes()
    files[COMBAT] = (
        b"import {started as beganPC,settled as checkedPC} from '../../../../adventure/turn_tape.mjs';\n"
        + files[COMBAT]
    )
    save = "day.rd[index]" if cave else "o.deathRoll?o.deathRoll(index,r):day.rd[index]"
    change(
        files,
        COMBAT,
        [
            (
                "const a=day.party[index],p=a.p;a.deathSave(" + save + ");",
                """const a=day.party[index],p=a.p;
      beganPC(day,index);
      a.deathSave("""
                + save
                + """);
      checkedPC(day,index);""",
            )
        ],
    )
    files[CLOCK] = (
        b"import {beginStep,finishStep} from './turn_tape.mjs';\n" + files[CLOCK]
    )
    change(
        files,
        CLOCK,
        [
            (
                "          npc?.before(boundary,now,positions);",
                """          beginStep(day,now,boundary);
          npc?.before(boundary,now,positions);""",
            ),
            (
                "          const npcEvents=npc?.after();",
                """          const npcEvents=npc?.after();
          finishStep(day,npcEvents,payments,q.done);""",
            ),
        ],
    )


def watch(files):
    clock(files)
    files[TURNS] = (
        b"import {enter as traceEntry,recordHarm} from './turn_tape.mjs';\n"
        + files[TURNS]
    )
    change(
        files,
        TURNS,
        [
            (
                "  function open(which,zone,now,positions){",
                """  function open(which,zone,now,positions){
    traceEntry(day,which);""",
            ),
            (
                "      harm(i,n,false);emit('injury',",
                "      harm(i,n,false);recordHarm(day,i,why,hp,n);emit('injury',",
            ),
        ],
    )
    files[LOG] = (
        b"import {observe as turnLedger} from './turn_tape.mjs';\n" + files[LOG]
    )
    change(
        files,
        LOG,
        [
            (
                "  return {q,allocation:",
                "  return {q,turnLedger:turnLedger(t.day),allocation:",
            )
        ],
    )


def rotate(files):
    # Decide before the first ascent. Recompute only the conventional march
    # order, with the best remaining scout in front of a ready healer.
    change(
        files,
        TURNS,
        [
            (
                "    const head=pcOrder[0];",
                """    const backup=day.party[1];
    if(!earlier&&pcOrder[0]===1&&able(backup)&&backup.prepared.has('Healing Word')&&backup.slots[0]>0){
      [pcOrder[0],pcOrder[1]]=[pcOrder[1],pcOrder[0]];
    }
    const head=pcOrder[0];""",
            )
        ],
    )


def location(work, arm):
    return (
        work / arm
        if arm in ("intervene", "ordered")
        else work / "road" / ("two" if arm == "support" else arm)
    )


def base(work, arm):
    return work / arm if arm in ("intervene", "ordered") else work / "road"


def ancestry(work, arm):
    header = json.loads((parent.PUBLIC / "evidence.json").read_bytes())["1A"]["blocks"]
    src = base(work, arm)
    case = "two" if arm == "support" else arm
    stamp = header[case + "/" + TAG]
    root = location(work, arm)
    original = load(root, TAG)
    codes = load(src, "links")
    for k, h in codes.items():
        if case + "/" + k in header:
            require(header[case + "/" + k][2] == h, "different source")
        verify_bundle(src / "programs" / h, h)
    require(stamp[1] == digest(original), "foreign roster")
    return original


def bind(work, out, arm):
    def apply(files):
        watch(files)
        if arm == "support":
            rotate(files)

    return old.road.old.edition(base(work, arm), out, apply)


def read_batch(base, questions, n):
    # A turn ledger can exceed the worker's 64 KiB *stream* cap for three
    # histories. Split a truncated job, never a combat or a d4 block.
    cmd = [
        *runner.source.stone_days.NODE,
        str(base / runner.source.HARNESS),
        str(base),
        "event",
    ]

    def submit(part):
        return Job(
            str(part[0]),
            [*cmd, json.dumps(questions[part[0] : part[1]])],
            timeout=240,
            env={"UV_THREADPOOL_SIZE": "1"},
        )

    done = {}
    pending = {i: min(i + 3, len(questions)) for i in range(0, len(questions), 3)}
    while pending:
        smaller = {}
        for result in run_jobs([submit(pair) for pair in pending.items()], n):
            start = int(result.key)
            stop = pending[start]
            require(
                not result.timed_out and not result.error and result.exitcode == 0,
                f"turn replay {start}: {result.error} {result.stderr.decode(errors='replace')[:1150]}",
            )
            if result.stdout_truncated:
                require(stop > start + 1, "single receipt over cap")
                smaller.update({j: j + 1 for j in range(start, stop)})
                continue
            batch = [
                json.loads(
                    gzip.decompress(base64.b64decode(json.loads(raw), validate=True))
                )
                for raw in result.stdout.splitlines()
            ]
            require(
                [item["q"] for item in batch] == questions[start:stop],
                "unexpected replay",
            )
            for j, row in enumerate(batch, start):
                require(j not in done, "repeated receipt")
                done[j] = row
        pending = smaller
    return [done[j] for j in range(len(questions))]


def panel(out, tag, code, qs, n):
    require(
        1 <= n <= 16 and qs and not out.resolve().is_relative_to(ROOT.resolve()),
        "run outside sync",
    )
    root = out / "programs" / code
    verify_bundle(root, code)
    stamp = {"code": code, "questions": digest(qs)}
    if not (out / (tag + "-inputs.gz")).exists():
        record(out, tag + "-inputs", stamp)
    require(load(out, tag + "-inputs") == stamp, "incompatible resume")
    if not (out / (tag + ".gz")).exists():
        data = []
        for i in range(0, len(qs), 126):
            part = qs[i : i + 126]
            key = tag + "-part" + str(i)
            if not (out / (key + ".gz")).exists():
                record(out, key, read_batch(root, part, n))
            rows = load(out, key)
            require([x["q"] for x in rows] == part, "inconsistent resume")
            data.extend(rows)
            print(tag, i, len(part), flush=True)
        record(out, tag, data)
    verify_bundle(root, code)
    rows = load(out, tag)
    require([x["q"] for x in rows] == qs, "incomplete")
    return rows


def launch(work, out, arm, n, limit=0):
    require(
        arm in ARMS
        and 1 <= n <= 16
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "scope",
    )
    initial = ancestry(work, arm)
    codes = bind(work, out, arm)
    qs = [x["q"] for x in initial[: limit or None]]
    rows = panel(out, TAG, codes[TAG], qs, n)
    print("acted", arm, len(rows), flush=True)
    for phase, requests in old.road.faces(rows).items():
        if requests:
            key = phase + "-main"
            panel(out, key, codes[key], requests, n)
    print("finished", arm, flush=True)


if __name__ == "__main__":
    work, root = map(Path, sys.argv[1:3])
    n, limit = map(int, sys.argv[3:5])
    for arm in sys.argv[5:] or ARMS:
        launch(work, root / arm, arm, n, limit)
