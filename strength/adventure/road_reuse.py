"""Experimental sharing inside the pinned road encounter. No score consumption."""

import json
import sys
from itertools import product
from pathlib import Path

from strength.adventure import snapshot_checks as checks
from strength.adventure import snapshot_trial as parent
from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import install, opened, seal
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs


def build(base, work):
    stamp, _ = checks.verify()
    require(
        base.name == stamp["reference"]
        and not work.resolve().is_relative_to(ROOT.resolve()),
        "wrong parent or output",
    )
    work.mkdir(exist_ok=True, parents=True)
    prior = parent.optimize(work, base)
    require(prior.name == stamp["trial"], "unexpected snapshot program")
    files = opened(prior)
    files["adventure/last_tree.mjs"] = (
        Path(__file__).with_name("last_tree.mjs").read_bytes()
    )
    head = "import {lastTree} from './last_tree.mjs';\n"
    # Read the current projection on every request. A revision alone cannot
    # witness all the conditions of a spell payment or a change in custody.
    install(
        files,
        "adventure/casting_inventory.mjs",
        [
            (
                "const view=Object.freeze({read:()=>copy(projection(id)),",
                """const rememberInventory=lastTree(copy);
    const view=Object.freeze({read:()=>rememberInventory(projection(id)),""",
            )
        ],
    )
    install(
        files,
        "adventure/native_payments.mjs",
        [
            (
                "  function snapshot(){",
                """  const rememberPayment=lastTree(([nonce,epoch,accessRevision,inventoryRevision,body])=>{
    const state=structuredClone(body);
    return {state,inventoryRevision,version:digest([nonce,epoch,accessRevision,inventoryRevision,state])};
  });
  function snapshot(){""",
            ),
            (
                "const state=structuredClone({...wizardDefense(a,inv)",
                "const body={...wizardDefense(a,inv)",
            ),
            (
                """inventory:visibleInventory});
    return {state,inventoryRevision,version:digest([nonce,epoch,access().revision,inventoryRevision,state])};""",
                """inventory:visibleInventory};
    return rememberPayment([nonce,epoch,access().revision,inventoryRevision,body]);""",
            ),
        ],
    )
    for unit in ("native_payments", "casting_inventory"):
        slot = "adventure/" + unit + ".mjs"
        files[slot] = head.encode() + files[slot]
    return seal(work, files)


def receipts(guided):
    records = []
    for f in (guided / "XMM" / "check").glob("*.json"):
        row = json.loads(f.read_bytes())
        require(
            row["program"] == parent.posts.PACKS["XMM"]
            and row["runner"] == digest(parent.posts.road_drivers.driver("field"))
            and row["rankEligible"] is False
            and f.stem == digest(row["spec"]),
            "unverified input",
        )
        records.append({k: v for k, v in row.items() if k not in ("program", "runner")})
    records.sort(key=lambda v: (v["spec"]["q"]["seed"], v["spec"]["q"]["window"]))
    seeds = {v["spec"]["q"]["seed"] for v in records}
    require(
        len(seeds) == 8
        and len(records) == 16
        and {(v["spec"]["q"]["seed"], v["spec"]["q"]["window"]) for v in records}
        == set(product(seeds, ("default", "split"))),
        "incomplete road trial",
    )
    return records


def audit(guided, out, n):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "need new external directory",
    )
    out.mkdir(parents=True)
    base = guided / "units" / parent.posts.PACKS["XMM"]
    fast = build(base, out)
    samples = receipts(guided)
    witness = out / "events.mjs"
    witness.write_text(parent.witness())
    result = []
    for edition in (base, fast):
        jobs = [
            Job(
                str(i),
                [
                    "node",
                    "--v8-pool-size=1",
                    str(witness),
                    str(edition),
                    json.dumps(row["spec"]),
                ],
                env={"CONTACT_CONTROL": "continue"},
                timeout=900,
            )
            for i, row in enumerate(samples)
        ]
        events = []
        for case, run in zip(samples, run_jobs(jobs, n), strict=True):
            require(
                run.exitcode == 0
                and not run.timed_out
                and not run.stdout_truncated
                and not run.error,
                "incomplete trace " + run.key,
            )
            view, validation = map(json.loads, run.stdout.splitlines())
            require(
                encode(view) == encode(case) and validation["count"] > 0,
                "changed road outcome",
            )
            q = case["spec"]["q"]
            events.append(
                {
                    "seed": q["seed"],
                    "route": q["window"],
                    "record": digest([view]),
                    "events": validation["count"],
                    "stamp": validation["stamp"],
                }
            )
        result.append(events)
        (out / (edition.name + ".json")).write_bytes(encode(events))
    require(result[0] == result[1], "changed events")
    report = {
        "rankEligible": False,
        "original": base.name,
        "derived": fast.name,
        "witness": digest(parent.witness()),
        "rows": result[0],
    }
    (out / "audit.json").write_bytes(encode(report))
    print(len(samples), sum(x["events"] for x in result[0]))


if __name__ == "__main__":
    audit(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
