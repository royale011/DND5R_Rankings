"""Isolate space at a shared exit. Reuse the witnessed 1E movement and scoring checks."""

import argparse
import gzip
import json
import multiprocessing
import shutil
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from . import (
    decision_days as days,
    mountain_entry,
    mission_plan,
    mission_replay as replay,
    mountain_return_edition,
)
from .field_profiles import _pin, physical_set, require
from .live_pilot import ROOT, HERE, sha, tree, write
from .validation import digest, encode, verify_bundle

EXPECTED = ROOT / "docs/work-notes/adventure-policy-evidence"
SOURCES = {
    "earlier": EXPECTED / "missions-20261213/1E.jsonl",
    "choices": EXPECTED / "decisions-20261213/1E.jsonl",
}
LABEL = "mountain_return_policy.mjs"

# Capture evidence AFTER the original controller has finished. Don't add those
# fields to any seat's view or allow a failed die to select future dice.
AUDIT = """
  const outside=[],force=[],inside=[],adapted=[],reopened=[],placements=[];
  const admitted=new Set();
  for(const event of audit){
    if(!['world','completion'].includes(event.type)||event.adapterId!=='mountain-source')continue;
    const e=event.detail, ix=Number(event.id.slice(1))-1;
    if(e?.action==='movement'&&e.to>=92.5&&e.to<=100&&e.feet>0){
      placements.push([event.id,event.at,event.nativeStep,e.id,e.to,e.feet,e.cost,e.budget,e.passengers]);
      for(const who of [e.id,...e.passengers]){
        if(admitted.has(who)||event.after[who].state.dead)continue;
        assert.ok(e.point[0]===e.to&&e.cost<=e.budget+1e-8);
        admitted.add(who);inside.push([who,event.id,event.at,e.to,e.id,event.nativeStep]);
      }
    }
    if(e?.action==='movement'&&e.to<20&&e.feet>0){
      assert.ok(e.from<=20&&e.to===15&&e.cost===5&&e.budget>=e.cost);
      assert.ok(history.some(a=>a.action==='withdrew'&&a.id===e.id&&a.index<ix&&a.at<=event.at));
      outside.push([event.id,event.at,e.id,e.from,e.to,e.cost,e.budget]);
    }
    if(e?.action==='pc-decision'){
      const v=e.view;
      if(v.point>=75&&v.point<90&&!v.door.blocked)reopened.push([ix,e.id]);
      if(v.exhaustedPush&&v.phase==='entry'&&v.point<90&&v.order.main==='auto')
        adapted.push([event.at,e.id,e.choice.main,e.choice.goal,ix]);
    }
    if(e?.action==='force-door'&&e.face!==undefined){
      assert.ok(event.type==='completion'&&event.payment?.paid&&event.payment.cost.main===1);
      assert.ok(e.main===1&&e.face>=1&&e.face<=20&&e.dc===20&&e.modifier===-1&&!e.passed);
      force.push([event.at,e.actorId,e.face,ix]);
    }
  }
  return {world,first,end,history,moves,outside,force,inside,adapted,reopened,placements};
"""


def prepare(work, source):
    base = source / mission_plan.ADDRESSES["1E"]
    verify_bundle(base, base.name)
    controller = HERE / LABEL
    require(controller.read_bytes() == (base / "adventure" / LABEL).read_bytes(), "changed base policy")
    clear = days.child(base, work, LABEL, "clear_exit.mjs")
    # Compose the pre-declared on-entry policy and the same exit rule.
    nested = work / "nested"
    shutil.copytree(clear, nested, ignore=shutil.ignore_patterns("manifest.json"))
    dest = nested / "adventure" / LABEL
    dest.rename(nested / "adventure/clear_exit.mjs")
    content = (HERE / "decision_mountain.mjs").read_text()
    require(content.count("./initial_policy.mjs") == 1, "changed entry control")
    write(dest, content.replace("./initial_policy.mjs", "./clear_exit.mjs").encode())
    manifest = encode(tree(nested))
    write(nested / "manifest.json", manifest)
    second = work / sha(manifest)
    nested.rename(second)
    verify_bundle(second, second.name)
    script = mission_plan.PROGRAMS["1E"].read_text()
    end = "  return {world,first,end,history,moves};"
    require(script.count(end) == 1, "changed movement verifier")
    write(work / "verify.mjs", script.replace(end, AUDIT).encode())
    return {"clear": clear.name, "react": second.name}


def inputs():
    for group, path in SOURCES.items():
        previous = [json.loads(line) for line in path.read_bytes().splitlines()]
        for old in previous:
            name = old.get("choice", old.get("label"))
            seed = old["seed"]
            if group == "choices":
                case = dict(days.experiments("1E")["entry"][name], seed=seed)
            else:
                case = mission_plan.request("1E", name, seed)
            yield ("react" if name == "react" else "clear"), group, name, case, old


def one_batch(work, bundles, n, items):
    cls = items[0][0]
    require(all(it[0] == cls for it in items), "mixed controllers")
    result = days.execute([work / "verify.mjs", work / bundles[cls]], [it[3] for it in items])
    out = []
    for row, (_, group, name, case, previous) in zip(result, items, strict=True):
        require(row["world"] == case, "changed scenario")
        verdict = replay.adjudicator.mountain(row)
        require(
            verdict["parts"]["entrance"] == previous["parts"]["entrance"], "entrance changed after retreat"
        )
        changed = verdict["parts"]["withdrawal"] != previous["parts"]["withdrawal"]
        if changed:
            require(row["outside"], "changed result with no extra movement")
        admission = mountain_entry.front(row)
        require(not verdict["parts"]["entrance"] or admission["entrance"], "lost prior room entry")
        out.append(
            dict(
                group=group,
                choice=name,
                seed=case["seed"],
                start=previous["parts"],
                interior=admission,
                crossings=row["inside"],
                reinterpreted=replay.adjudicator.verdict(
                    "1E",
                    dict(entrance=admission["entrance"], withdrawal=verdict["parts"]["withdrawal"]),
                    dict(arrivals=admission["events"]),
                ),
                end=verdict["parts"],
                status=verdict["proof"]["stop"],
                later=verdict["proof"]["confirmedAt"],
                earlier=previous["proof"]["confirmedAt"],
                sidesteps=row["outside"],
                attempts=len(row["force"]),
                best=max((e[2] for e in row["force"]), default=None),
                deaths=verdict["proof"]["throughStop"]["deaths"],
                rolls=digest(row["force"]),
                events=digest(row),
            )
        )
    write(work / f"{n}.json.gz", gzip.compress(encode(result), compresslevel=1, mtime=0))
    return out


def summary(records):
    counts = {}
    for row, (_, group, name, case, baseline) in zip(records, inputs(), strict=True):
        require(
            (row["group"], row["choice"], row["seed"], row["start"])
            == (group, name, case["seed"], baseline["parts"]),
            "mismatched pair",
        )
        require(
            row["start"]["entrance"] == row["end"]["entrance"]
            and all(a[3:6] == [20, 15, 5] and a[6] >= 5 for a in row["sidesteps"]),
            "invalid movement",
        )
        group = counts.setdefault(group + "/" + name, Counter())
        group.update(
            dict(
                n=1,
                cleared=int(bool(row["sidesteps"])),
                enteredInterior=int(row["interior"]["entrance"] is True),
                earlierCheckpoint=int(
                    row["interior"]["entrance"] is True and row["end"]["entrance"] is not True
                ),
                before=int(row["start"]["withdrawal"] is True),
                after=int(row["end"]["withdrawal"] is True),
                newlyVerified=int(row["start"]["withdrawal"] is None and row["end"]["withdrawal"] is True),
                lost=int(row["start"]["withdrawal"] is True and row["end"]["withdrawal"] is not True),
                stalledAtDoor=int(row["attempts"] >= 2 and row["end"]["entrance"] is None),
                forcedAttempts=row["attempts"],
                withNatural20=int(row["best"] == 20),
            )
        )
    return counts


def build(work, source, workers):
    require(not work.exists() and not work.is_relative_to(ROOT), "new external folder required")
    work.mkdir(parents=True)
    if source is None:
        source = mountain_return_edition.build(work).parent
    bundles = prepare(work, source)
    items = list(inputs())
    batches = []
    for it in items:
        if not batches or len(batches[-1]) == 4 or it[0] != batches[-1][0][0]:
            batches.append([])
        batches[-1].append(it)
    plan = dict(
        criterion=mountain_entry.REVISION,
        rooms=mountain_entry.verify_rooms(),
        scorer=sha(Path(mountain_entry.__file__).read_bytes()),
        controllers=bundles,
        base=mission_plan.ADDRESSES["1E"],
        inputs={k: sha(f.read_bytes()) for k, f in SOURCES.items()},
        programs={
            f.name: sha(f.read_bytes())
            for f in (
                Path(__file__),
                work / "verify.mjs",
                HERE / "clear_exit.mjs",
                HERE / "decision_days.py",
                HERE / "decision_mountain.mjs",
                mission_plan.PROGRAMS["1E"],
                HERE / "mission_outcomes.py",
            )
        },
        rankEligible=False,
    )
    write(work / "plan.json", encode(plan))
    with ProcessPoolExecutor(
        workers,
        mp_context=multiprocessing.get_context("spawn"),
        initializer=_pin,
        initargs=(physical_set(workers),),
    ) as pool:
        tasks = [pool.submit(one_batch, work, bundles, n, group) for n, group in enumerate(batches)]
        records = [row for t in tasks for row in t.result()]
    for addr in bundles.values():
        verify_bundle(work / addr, addr)
    report = dict(plan=plan, counts=summary(records), observations=digest(records))
    write(work / "exit.json", encode(report))
    write(work / "exit.jsonl", b"".join(encode(r) + b"\n" for r in records))
    print(len(records), digest(report))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", required=True, type=Path)
    p.add_argument("--base", type=Path)
    p.add_argument("--workers", type=int, default=4)
    args = p.parse_args()
    build(args.work.resolve(), args.base, args.workers)
