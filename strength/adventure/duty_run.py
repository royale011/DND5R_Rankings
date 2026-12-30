"""Install cause-first duties on the actual split and four-member Sessions."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import fork_watch as old
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

f = old.f
MODES = ("handover", "quarter", "late", "plain")
HERE = Path(__file__).parent


def build(files):
    book = "adventure/ambush.mjs"
    actor = "adventure/ambush_turns.mjs"
    files["adventure/duty_rules.mjs"] = (HERE / "duty_rules.mjs").read_bytes()
    files[book] = b"import {basis,canGo,changes,dutyOrder,accept} from './duty_rules.mjs';\n" + files[book]
    f.change(
        files,
        actor,
        [
            ("sourceStatus,lightUntil,policy", "sourceStatus,lightUntil,policy,assignBuddy,reportBuddy"),
            (
                "    heardNews(){roomState.warned=true;},",
                """    dutyStatus(id){
      const r=figure(id);
      return {actor:id,alive:r.e.hp>0,free:!r.escaped&&r.zone===position(id).at};
    },
    dutyMove(id,from,to){
      const r=figure(id);
      need(r.zone===from&&r.e.hp>0&&!r.escaped,'duty unavailable');
      r.zone=to;
    },
    seeEmptyWatch(id){
      need(figure(id).zone==='threshold','must visit first');
      return sentries.every(t=>!t.e.hp);
    },
    heardNews(){roomState.warned=true;},""",
            ),
            (
                "      const first=t.next===1;",
                """      const first=t.next===1;
      // A named partner remaining in the same chamber accepts the check-in.
      if(first&&id==='pool-b'&&!waiting.has('courier'))
        assignBuddy({who:id,at:frame.now,observer:'courier',room:'h7'});
      if(first&&id==='guard-a'&&waiting.has('courier'))
        assignBuddy({who:id,at:frame.now,observer:'guard-b',room:'h8'});""",
            ),
            (
                "        if(!rear.includes(r))rear.push(r);",
                "        if(!rear.includes(r))rear.push(r);reportBuddy(r.id,frame.now,'h7');",
            ),
        ],
    )
    f.change(
        files,
        book,
        [
            (
                "reportRun:t=>schedule('warn-chief',t),sourceStatus",
                "reportRun:t=>schedule('warn-chief',t),assignBuddy,reportBuddy,sourceStatus",
            ),
            ("  const edges=[", "  const edges=[['threshold','h7',180],"),
            ("  function beforeDen(){", (HERE / "duty_visit.js.inc").read_text() + "  function beforeDen(){"),
            ("    alarmLog().heard=ctx.now;", "    reportedAt??=ctx.now;alarmLog().heard=ctx.now;"),
            ("  schedule('initial',0);", "  schedule('initial',0);if(dutyMode==='handover')rosterAt(0);"),
            (
                "    s.advanceTo(advance);",
                """    s.advanceTo(advance);
      if(contactOpen!==null){
        const err=Error('pending encounter');
        err.frontier={at:contactOpen,evidence:structuredClone(dispatchLog),people:body(),site:ids.map(i=>at(i)),
           receipts:structuredClone(trip.receipts),contact:structuredClone(journal().post),heard:reportedAt};
        throw err;
      }""",
            ),
        ],
    )
    f.change(
        files,
        "adventure/well_practice.mjs",
        [
            ("  return {q,firstWest:", "  return {q,checks:trip.duties,firstWest:"),
            (
                "  }catch(e){throw Error(q.seed+",
                """  }catch(e){if(e.frontier){
    console.log(JSON.stringify(gzipSync(JSON.stringify({q,open:e.frontier,rankEligible:false})).toString('base64')));
    continue;
  }throw Error(q.seed+""",
            ),
        ],
    )


def binding(home, dst):
    require(not dst.resolve().is_relative_to(ROOT.resolve()), "outside only")
    root = dst / "programs"
    root.mkdir(exist_ok=True, parents=True)
    codes = {}
    for variant, source in (("split", "care"), ("night", "night")):
        for tag, version in load(home / source, "links").items():
            before = home / source / "programs" / version
            verify_bundle(before, version)
            files = opened(before)
            build(files)
            codes[variant + "-" + tag] = seal(root, files).name
    if not (dst / "links.gz").exists():
        record(dst, "links", codes)
    require(load(dst, "links") == codes, "different visit")
    return codes


def choose(data, mode):
    # A missed check-in needs an actual departure. Cases without one
    # are identical, and are retained at their original weights.
    return [x for x in data if mode == "handover" or old.c.v.wave(x)["plan"]]


def run(home, out, n, limit, modes):
    require(1 <= n <= 16 and set(modes) <= set(MODES), "cohort")
    codes = binding(home, out)
    for tag, side, level, plan, key, data in old.tasks(home):
        for mode in modes or MODES:
            chosen = choose(data, mode)
            if limit:
                chosen = chosen[:limit]
            qs = [dict(x["q"], duty=mode) for x in chosen]
            title = mode + "-" + tag
            if not qs:
                if not (out / (title + ".gz")).is_file():
                    record(out, title, [])
                continue
            folder = out / "programs" / codes[key]
            verify_bundle(folder, codes[key])
            if not (out / (title + ".gz")).exists():
                parts = []
                for i in range(0, len(qs), 60):
                    sub = title + "-block" + str(i)
                    if not (out / (sub + ".gz")).exists():
                        record(out, sub, f.engine.run_block(folder, qs[i : i + 60], n))
                    parts.extend(load(out, sub))
                record(out, title, parts)
            rows = load(out, title)
            verify_bundle(folder, codes[key])
            require(all(r["q"] == q for r, q in zip(rows, qs, strict=True)), "clock")
            if mode == "handover":
                require(all("open" not in x for x in rows), "unexpected overlap")
            print(title, len(rows), sum(bool(r.get("open")) for r in rows), digest(rows), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5:])
