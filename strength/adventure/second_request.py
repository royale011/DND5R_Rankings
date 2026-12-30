"""Replay group requests in 4B without changing either sealed historical edition."""

import json
import sys
from collections import Counter
from pathlib import Path

from strength.adventure import aftermath_edition as edition
from strength.adventure import draw_social, parley_check, parley_rules
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import Job, run_jobs

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/requests-20261227"
PAIRED = "b4462be14b560e45261a8748b9a2cd74d40bf7aa54e59049602cc4a90ea4c09d"
RUNNER = HERE / "second_request.mjs"


def issue(work):
    work = Path(work).resolve()
    require(not work.is_relative_to(ROOT.resolve()), "external work only")
    work.mkdir(parents=True, exist_ok=True)
    old, base = draw_social.child(work, "4B")
    require(
        old.name == parley_check.FROZEN and base.name == PAIRED,
        "review source and dice",
    )
    body = edition.files(base)
    # The personal precheck is retained. A different visitor may have missed
    # a refusal, so getting a quote must not reveal the other party's reply.
    # Resolve against the actual terms, including letters delivered during
    # the action. Two visitors speaking at once cannot spend the same chance.
    edition.install(
        body,
        "adventure/parley.mjs",
        [
            (
                "export function openParley(input={}){",
                """export function openParley(input={},nominated=null){
  need(nominated===null||ids.includes(nominated),'invalid speaker');
  let unassigned=false;""",
            ),
            (
                "  action('urge',{precheck",
                """  const audienceReplies=new Map();
  function offer(t,goal,a){return JSON.stringify([t,goal,a,!!bonds[t]&&holder(bonds[t])===t]);}
  action('urge',{precheck""",
            ),
            (
                "      const disposition=a==='threaten'?",
                """      const key=offer(t,goal,a);
      const earlier=audienceReplies.get(key);
      if(earlier&&now()<earlier.until)return {ok:true,apply:true,payload:{
        ambiguous:earlier.at===now()&&earlier.actor!==nominated,
        disposition:'answered',check:null,accepted:earlier.accepted,repeated:true}};
      const disposition=a==='threaten'?""",
            ),
            (
                "      if(!p.accepted){if(p.check)failed.set",
                """      if(p.repeated){if(p.ambiguous)unassigned=true;return;}
      if(p.check||p.accepted)audienceReplies.set(offer(t,r,ctx.attempt.approach),
        {at:now(),actor:ctx.actorId,accepted:p.accepted,until:p.accepted?times.end:now()+day});
      if(!p.accepted){if(p.check)failed.set""",
            ),
            (
                "function report(){const objectives=evaluateObjectives(session,contract);return {edition:'4B-parley-v2'",
                "function report(){need(!unassigned,'designate one speaker before simultaneous requests');const objectives=evaluateObjectives(session,contract);return {edition:'4B-audience-v1'",
            ),
        ],
    )
    child = edition.seal(work, body)
    require(child.name != PAIRED, "no change")
    return base, child


def cross(work, count, workers=1):
    base, child = issue(work)
    jobs = [
        Job(
            str(offset),
            [
                "node",
                "--v8-pool-size=1",
                str(RUNNER),
                str(base),
                str(child),
                str(min(3, count - offset)),
                str(offset),
            ],
            timeout=150,
            env={"UV_THREADPOOL_SIZE": "1"},
        )
        for offset in range(0, count, 3)
    ]
    rows = []
    for call in run_jobs(jobs, workers):
        require(
            call.exitcode == 0
            and not (call.stdout_truncated or call.error or call.timed_out),
            call.key + str(call.error) + call.stderr.decode(errors="replace")[-550:],
        )
        rows.extend(json.loads(t) for t in call.stdout.splitlines())
    rows.sort(key=lambda t: (t["seed"], t["attitude"], t["plan"], t["arm"]))
    for q in (base, child):
        verify_bundle(q, q.name)
    require(
        len(rows) == count * 2 * 3 * 6 * 2 and all(not r["rankEligible"] for r in rows),
        "incomplete controls",
    )
    return child.name, rows


def measure(rows):
    observed = Counter()
    pairs = {}
    for r in rows:
        key = r["seed"], r["attitude"], r["plan"]
        require((*key, r["arm"]) not in pairs, "duplicate request")
        pairs[*key, r["arm"]] = r
        observed[r["plan"]] += 1
    require(len(set(observed.values())) == 1, "unbalanced plans")
    totals = {}
    for (seed, attitude, policy, arm), left in pairs.items():
        if arm != "personal":
            continue
        right = pairs[seed, attitude, policy, "shared"]
        require(
            left["batch"] == right["batch"]
            and left["first"] == right["first"]
            and left["next"] == right["next"]
            and left["truce"] == right["truce"]
            and left["hostage"] == right["hostage"],
            "later dice shifted",
        )
        if policy in ("terms", "single", "lead"):
            require(
                left["trade"] == right["trade"] and left["rolls"] == right["rolls"],
                "ordinary route changed",
            )
        if policy == "lead":
            require(
                right["trade"] == 1 and right["who"] == "Bard", "missing spokesperson"
            )
        if policy == "terms":
            require(right["trade"] == 1, "received surety ignored")
        require(right["rolls"] == 1, "unearned second roll")
        for b in (left["batch"], 2):
            bucket = totals.setdefault((attitude, policy, b), Counter())
            bucket.update(
                n=1,
                bardFirst=int(left["who"] == "Bard"),
                firstNo=int(not left["first"]),
                personal=left["trade"],
                shared=right["trade"],
                personalRolls=left["rolls"],
                sharedRolls=right["rolls"],
                changed=int(left["trade"] != right["trade"]),
                hostage=right["hostage"],
                truce=right["truce"],
            )
    return [
        dict(attitude=a, plan=s, batch=b, **v, rankEligible=False)
        for (a, s, b), v in sorted(totals.items())
    ]


def run(work=None, out=None, workers=1):
    parley_rules.evidence()
    meta = {
        "source": digest(read("actions.json", "/action/27")),
        "historical": parley_check.FROZEN,
        "parent": PAIRED,
        "files": {p.name: sha(p.read_bytes()) for p in (Path(__file__), RUNNER)},
        "rankEligible": False,
    }
    if work is None:
        test = json.loads((PUBLIC / "evidence.json").read_bytes())
        details = test.pop("tables")
        require(
            test.pop("version") != PAIRED and test == meta and len(details) == 2,
            "changed hearing",
        )
        for (n, l, h), (file, size) in zip(
            details, (("requests.csv.gz", 4608), ("totals.csv", 54)), strict=True
        ):
            require(
                n == file
                and size == l == len(data(PUBLIC / file))
                and sha((PUBLIC / file).read_bytes()) == h,
                "bad counts",
            )
        return
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "new external output",
    )
    version, rows = cross(work, 64, workers)
    totals = measure(rows)
    out.mkdir()
    meta.update(
        version=version,
        tables=[
            save(out, "requests", rows, compress=True),
            save(out, "totals", totals),
        ],
    )
    (out / "evidence.json").write_bytes(encode(meta))
    print(meta["version"], meta["tables"])


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:3]), workers=int(sys.argv[3]) if len(sys.argv) > 3 else 1)
