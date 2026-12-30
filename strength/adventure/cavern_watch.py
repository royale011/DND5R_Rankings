"""When help arrived early, can it afford to wait one turn at the edge of B2?"""

import argparse
import json
from pathlib import Path

from . import cavern_archive as archive
from . import cavern_audit as audit
from . import cavern_edition as base
from . import cavern_factor as factor
from . import cavern_metrics as metrics
from . import cavern_trial as trial
from . import signal_ledger as frames
from . import tabletop_edition as earlier
from . import tabletop_source
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, sha, write
from .validation import digest, encode, verify_bundle

FILE = "signal_party.mjs"
ARMS = {arm for pair in metrics.INFO.values() for arm in pair}


def apply(files):
    # Wait only at the observation square, at most once. No access to the
    # scout's future damage. A fresh visual confirmation cancels "go home".
    install(
        files,
        FILE,
        [
            ("    seen = false,", "    pauseUntil = null, seen = false,"),
            (
                "      known = j;",
                "      if(pauseUntil!==null)seen=false;\n      known = j;",
            ),
            (
                "      if (meet && arrived) return;",
                """      if (meet && arrived) return;
      if(seen && loc(R)===M-1 && known===null && pauseUntil===null){
        const first=bark.find(e=>e.op==='moving');
        if(first?.from===M-1 && first.found<M && first.at===clock()){
          pauseUntil=clock()+6;
          bark.push({op:'observe',at:clock(),from:loc(R),until:pauseUntil});
          return;
        }
      }""",
            ),
        ],
    )
    return files


def manifest(before):
    files = earlier.assemble(tabletop_source.inputs("scout"), "scout")
    require(sha(files[FILE]) == before[FILE], "wrong responder")
    return {**before, FILE: sha(apply(files)[FILE])}


def opportunity(arm, j, r):
    if arm not in ARMS or (arm != "ordinary" and not factor.panel(j)):
        return None
    res = r["rescue"]
    if not res or not r["route"]["contact"]["news"]["orders"]:
        return None
    events = res["aid"]["bark"]
    for ix, e in enumerate(events):
        if e["op"] in ("sight", "find-dead", "limit"):
            return None
        if e["op"] == "moving":
            if e["from"] == 110 and e["found"] < 111:
                return digest(events[: ix + 1]), e
            return None
    return None


def select(folder):
    result = []
    for name in ("ordinary", "paired"):
        for m, uid, _, group in archive.RUNS[name].schedule():
            run = digest(base.manifest(base.prior()[uid]))
            for i in range(0, len(group), trial.STRIDE):
                path = folder / name / f"{run}-{i}.json"
                if not path.exists():
                    continue
                a, b, rs = json.loads(path.read_bytes())
                rows = group[i : i + trial.STRIDE]
                require(
                    a == digest([j[-1] for _, j in rows]) and b == digest(rs),
                    "changed starting turn",
                )
                for (arm, j), r in zip(rows, rs, strict=True):
                    if opportunity(arm, j, r):
                        result.append((m, run, arm, j, r))
    return result


def key(m, arm, j):
    return (*metrics.identity(m, j), arm)


def run(folder, out, workers):
    require(
        not out.is_relative_to(ROOT) and not out.exists(), "fresh external output only"
    )
    group = select(folder)
    out.mkdir(parents=True)
    outputs = []
    for m, uid, original, native in [
        (m, digest(base.manifest(base.prior()[uid])), uid, native)
        for m, uid, native, _ in trial.schedule()
    ]:
        roster = [row for row in group if row[0] == m]
        if not roster:
            continue
        trial.clone(folder / "ordinary", out, native)
        src = folder / "ordinary" / uid
        before = verify_bundle(src, uid)
        app = seal(out, apply({n: (src / n).read_bytes() for n in before}))
        require(
            app.name == digest(manifest(before))
            and base.manifest(base.prior()[original]) == before,
            "unbound policy",
        )
        rs = trial.jobs(app, [q[-1] for _, _, _, q, _ in roster], workers)
        for (_, _, arm, j, r), record in zip(roster, rs, strict=True):
            outputs.append(
                [
                    key(m, arm, j),
                    app.name,
                    digest(j[-1]),
                    digest(r),
                    digest(record),
                    json.loads(frames.block([encode(record)])),
                ]
            )
        verify_bundle(app, app.name)
        print(m, len(rs), flush=True)
    write(out / "watch.json", encode(outputs))


def verify(inputs, records):
    programs = {
        m: digest(manifest(base.manifest(base.prior()[uid])))
        for m, uid, _, _ in trial.schedule()
    }
    rows = []
    for k, program, req, prior, after, block in json.loads(records):
        m = k[0]
        arm = k[-1]
        j, r = inputs.pop(tuple(k))
        (v,) = frames.values(encode(block))
        require(
            program == programs[m]
            and req == digest(j[-1])
            and prior == digest(r)
            and after == digest(v)
            and audit.start_hash(r) == audit.start_hash(v),
            "wrong watch",
        )
        audit.check(m, j, v)
        prefix, moving = opportunity(arm, j, r)
        aid = v["rescue"]["aid"]["bark"]
        (idx,) = (n for n, e in enumerate(aid) if e["op"] == "observe")
        t = moving["at"]
        require(
            digest(aid[:idx]) == prefix
            and aid[idx] == {"op": "observe", "at": t, "from": 110, "until": t + 6}
            and not any(
                e["op"] in ("step", "jump", "heal", "veil") and e["at"] < t + 6
                for e in aid[idx + 1 :]
            ),
            "did not wait",
        )
        initial = metrics.describe(m, arm, j, r)
        final = metrics.describe(m, arm, j, v)
        later = next((e for e in aid[idx + 1 :] if e["op"] == "sight"), None)
        rows.append(
            {
                **{
                    n: initial[n]
                    for n in ("grid", "batch", "team", "seat", "plan", "seed", "arm")
                },
                "at": t,
                "saw": moving["found"],
                "newSight": later["at"] if later else "",
                "position": later["found"] if later else "",
                **{
                    n + side: row[n]
                    for n in (
                        "lostAtPost",
                        "postDeaths",
                        "reported",
                        "installed",
                        "slots",
                    )
                    for side, row in (("Left", initial), ("Waited", final))
                },
                "previous": r["rescue"]["status"],
                "result": v["rescue"]["status"],
            }
        )
    require(not inputs, "missing eligible rescue")
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--partial", action="store_true")
    a = p.parse_args()
    src = a.root.resolve()
    if not a.partial:
        require(
            all((src / q / "complete.json").exists() for q in ("ordinary", "paired")),
            "incomplete panel",
        )
    run(src, a.out.resolve(), a.workers)
