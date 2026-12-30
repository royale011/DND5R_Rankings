"""Re-run 1E with the new physical entry goal and two precommitted stopping rules."""

from __future__ import annotations
import argparse
from collections import Counter
import json
import multiprocessing
import shutil
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import exit_checks as exits, mountain_entry
from .field_profiles import _pin, physical_set, require
from .live_pilot import HERE, ROOT, encode, sha, tree, write
from .validation import digest, verify_bundle

POLICY = HERE / "mountain_feedback.mjs"


POLICIES = ("repeat", "maximum", "once", "wait")


def install(work, base, mode):
    require(mode in POLICIES, "unknown policy")
    verify_bundle(base, base.name)
    child = work / "child"
    shutil.copytree(base, child, ignore=shutil.ignore_patterns("manifest.json"))
    adv = child / "adventure"
    (adv / exits.LABEL).rename(adv / "before_feedback.mjs")
    shutil.copyfile(POLICY, adv / exits.LABEL)
    f = adv / "mountain_turns.mjs"
    code = f.read_text()

    def once(old, new):
        nonlocal code
        require(code.count(old) == 1, "changed door policy seam")
        code = code.replace(old, new)

    # The same boundary governs native arrival, personal awareness and
    # direct observation by a companion. Do not share the referee's roster.
    require(code.count("pc[j]===100") == 3, "different hall checkpoints")
    code = code.replace("pc[j]===100", "pc[j]>=92.5&&pc[j]<=100&&!day.party[j].dead")
    gate = {
        "repeat": "false",
        "maximum": "fields.face===20",
        "once": "Number.isInteger(fields.face)",
        "wait": "Number.isInteger(fields.face)",
    }[mode]
    once(
        "  function recordMain(i,name,sourceRef,fields){",
        """  const failedPush=new Map();
  function recordMain(i,name,sourceRef,fields){
    if(name==='force-door'&&fields.passed===false&&TRIGGER)failedPush.set(i,{modifier:fields.modifier,at:frame.now});""".replace(
            "TRIGGER", gate
        ),
    )
    once(
        "    const v=view(i),choice=chooseMountainAction(v);",
        """    const observed=view(i);
    if(observed.point>=75&&observed.point<90&&!observed.door.blocked)failedPush.delete(i);
    const prior=failedPush.get(i);
    const v=freeze({...observed,exhaustedPush:prior?.modifier===a.p.stat[0],
        waitAtDoor:DELAY&&prior!==undefined&&observed.at<=prior.at+12}),choice=chooseMountainAction(v);""".replace(
            "DELAY", "true" if mode == "wait" else "false"
        ),
    )
    f.write_text(code)
    manifest = encode(tree(child))
    write(child / "manifest.json", manifest)
    dest = work / sha(manifest)
    child.rename(dest)
    verify_bundle(dest, dest.name)
    return dest


def extend_referee(work, parent):
    text = parent.read_text()
    token = "return {world,first,end,history,moves,outside,force,inside,adapted,reopened,placements};"
    require(text.count(token) == 1, "changed prior receipt capture")
    extra = "const unbarred=[];\n    for(const [i,e] of audit.entries()){\n      if(e.type!=='completion'||e.adapterId!=='mountain-source'||e.detail?.action!=='unbar'||!e.detail.passed)continue;\n      assert.ok(e.payment?.paid&&e.payment.cost.main===1&&e.detail.main===1);\n      assert.ok(history.some(h=>h.action==='passed-door'&&h.id===e.actorId&&h.index<i));\n      unbarred.push([e.at,e.actorId,i]);\n    }\n    return {world,first,end,history,moves,outside,force,inside,adapted,reopened,placements,unbarred};"
    result = work / "regroup.mjs"
    write(result, text.replace(token, extra).encode())
    return result


def rerun(bundles, script, batch):
    cls = batch[0][0]
    require(all(r[0] == cls for r in batch), "mixed policies")
    cases = [t[3] for t in batch]
    initial = exits.days.execute([script, bundles[cls, "repeat"]], cases)
    results = []
    for mode in POLICIES:
        pairs = [(t, r) for t, r in zip(batch, initial, strict=True) if mode == "repeat" or r["force"]]
        if not pairs:
            continue
        items = (
            initial
            if mode == "repeat"
            else exits.days.execute([script, bundles[cls, mode]], [p[0][3] for p in pairs])
        )
        for ((_, group, label, case, _), before), row in zip(pairs, items, strict=True):
            require(before["world"] == row["world"] == case, "wrong 1E input")
            result = exits.replay.adjudicator.mountain(row)
            arrival = mountain_entry.front(row)
            require(
                result["parts"]["entrance"] == arrival["entrance"],
                "new native and independent entries disagree",
            )
            rolls = row["force"]
            if mode != "repeat":
                prefix = next(
                    (i + 1 for i, r in enumerate(before["force"]) if mode in ("once", "wait") or r[2] == 20),
                    None,
                )
                require(rolls[:prefix] == before["force"][:prefix], "first failed roll changed prematurely")
            results.append(
                dict(
                    group=group,
                    choice=label,
                    seed=case["seed"],
                    mode=mode,
                    attempts=rolls,
                    unbarred=row["unbarred"],
                    feedback=row["adapted"],
                    reopened=row["reopened"],
                    parts=result["parts"],
                    lower=result["lower"],
                    upper=result["upper"],
                    crossings=row["inside"],
                    arrivals=arrival["events"],
                    retreatAt=result["proof"]["confirmedAt"],
                    aliveOutside=sum(a["at"] == "outside" and not a["dead"] for a in row["end"]["actors"]),
                    deaths=result["proof"]["throughStop"]["deaths"],
                    events=digest(row),
                )
            )
    return results


def verify(previous, rows):
    matches = {(r["group"], r["choice"], r["seed"], r["mode"]): r for r in rows}
    require(len(matches) == len(rows), "duplicate policy result")
    scores = {m: Counter() for m in POLICIES}
    for old in previous:
        key = (old["group"], old["choice"], old["seed"])
        first = matches.pop((*key, "repeat"))
        for mode in POLICIES:
            if mode != "repeat" and not first["attempts"]:
                continue
            r = first if mode == "repeat" else matches.pop((*key, mode))
            require((r["group"], r["choice"], r["seed"]) == key, "different case")
            exhausted = {}
            triggered = False
            events = [(index, "attempt", who, face) for _, who, face, index in r["attempts"]]
            events.extend((index, "reset", who, None) for index, who in r["reopened"])
            events.extend((index, "choice", who, action) for _, who, action, _, index in r["feedback"])
            require(len({index for index, *_ in events}) == len(events), "ambiguous feedback order")
            for index, kind, who, value in sorted(events):
                if kind == "reset":
                    exhausted.pop(who, None)
                elif kind == "choice":
                    require(who in exhausted and value != "force-door", "foreign or premature feedback")
                else:
                    require(
                        1 <= value <= 20 and who not in exhausted,
                        "repeated unchanged push after the stop rule",
                    )
                    if mode in ("once", "wait") or mode == "maximum" and value == 20:
                        exhausted[who] = index
                        triggered = True
            check = exits.replay.adjudicator.verdict("1E", r["parts"], {})
            require(check["lower"] == r["lower"] and check["upper"] == r["upper"], "wrong active weight")
            if r["parts"]["withdrawal"] is True:
                require(r["parts"]["entrance"] and r["aliveOutside"] == 4, "invalid retreat")
            require(
                all(who in exits.replay.adjudicator.PARTY for _, who, _ in r["unbarred"]), "unknown opener"
            )
            if r["attempts"] and r["parts"]["entrance"]:
                first_try = r["attempts"][0]
                require(
                    any(int(e[1][1:]) - 1 < first_try[3] for e in r["crossings"]), "no visible advance cohort"
                )
                require(any(i > first_try[3] for _, _, i in r["unbarred"]), "no later inside opening")
            scores[mode].update(
                unbarredAfterAttempt=int(
                    bool(r["attempts"]) and any(i > r["attempts"][0][3] for _, _, i in r["unbarred"])
                ),
                n=1,
                triggered=int(triggered),
                laterDecision=int(bool(r["feedback"])),
                withAttempt=int(bool(r["attempts"])),
                attempts=len(r["attempts"]),
                entered=int(r["parts"]["entrance"] is True),
                withdrew=int(r["parts"]["withdrawal"] is True),
                unresolved=int(r["lower"] != r["upper"]),
                comparisonAttempts=len(first["attempts"]),
                deathCount=len(r["deaths"]),
                entryChanges=int(first["parts"]["entrance"] != r["parts"]["entrance"]),
                retreatChanges=int(first["parts"]["withdrawal"] != r["parts"]["withdrawal"]),
                changedFromPreviouslyMeasured=int(old["reinterpreted"]["parts"] != r["parts"]),
            )
    require(not matches, "unpaired observation")
    return scores


def build(base, work, workers):
    require(not work.exists() and not work.is_relative_to(ROOT), "external work required")
    work.mkdir(parents=True)
    previous = list(map(json.loads, (base / "exit.jsonl").read_bytes().splitlines()))
    meta = json.loads((base / "exit.json").read_bytes())
    require(
        meta["observations"] == digest(previous) and exits.summary(previous) == meta["counts"],
        "wrong earlier run",
    )
    script = base / "verify.mjs"
    require(sha(script.read_bytes()) == meta["plan"]["programs"]["verify.mjs"], "changed referee")
    script = extend_referee(work, script)
    bundles = {
        (k, m): install(work, base / address, m)
        for k, address in meta["plan"]["controllers"].items()
        for m in POLICIES
    }
    batches = []
    for it in exits.inputs():
        if not batches or len(batches[-1]) == 4 or it[0] != batches[-1][0][0]:
            batches.append([])
        batches[-1].append(it)
    with ProcessPoolExecutor(
        workers,
        mp_context=multiprocessing.get_context("spawn"),
        initializer=_pin,
        initargs=(physical_set(workers),),
    ) as pool:
        jobs = [pool.submit(rerun, bundles, script, b) for b in batches]
        rows = [row for job in jobs for row in job.result()]
    for folder in bundles.values():
        verify_bundle(folder, folder.name)
    write(work / "feedback.jsonl", b"".join(encode(r) + b"\n" for r in rows))
    report = dict(
        rankEligible=False,
        prior=meta["observations"],
        scope="guard area, then follow up where the party actually pushed",
        referee=sha(script.read_bytes()),
        counts=verify(previous, rows),
        program={p.name: sha(p.read_bytes()) for p in (Path(__file__), POLICY)},
        editions={k + "/" + m: p.name for (k, m), p in bundles.items()},
        observations=digest(rows),
    )
    write(work / "feedback.json", encode(report))
    print(report["counts"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--workers", type=int, default=4)
    a = p.parse_args()
    build(a.base.resolve(), a.work.resolve(), a.workers)
