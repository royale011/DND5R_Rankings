"""Isolate an existing promise, a stranger, a refusal and an inaccessible contact."""

import argparse
import json
import tempfile
from pathlib import Path

from . import recovery_run as run
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

KINDS = ("camp", "town", "declined", "stranger")
SCRIPT = HERE / "recovery_pledge.mjs"


def build(work, base, address):
    require(not work.resolve().is_relative_to(ROOT), "out of tree trial required")
    files = {n: (base / n).read_bytes() for n in verify_bundle(base, address)}
    files["adventure/recovery_pledge.mjs"] = SCRIPT.read_bytes()
    install(
        files,
        "adventure/recovery_after.mjs",
        [
            (
                "const HOUR = 3600;",
                "import {pledge} from './recovery_pledge.mjs';\nconst HOUR=3600;",
            ),
            ("  ten: 1000,", "  camp:1000,town:1000,declined:1000,stranger:1000,"),
            (
                "  let active = false;",
                """  const available=Object.fromEntries(['camp','town','declined','stranger'].map(k=>[k,pledge(k,ids)]));
  let active=false;""",
            ),
            (
                "    if (plan !== 'donor' && amount > field.balance()) return finish('unaffordable');",
                """    const agreement=available[plan];
    assert.ok(agreement);
    const own=Math.min(amount,field.balance()),gap=amount-own;
    records.grant=agreement.grant;
    records.requested=gap;
    if(gap&&!agreement.grant.members.includes(lead))return finish('no-agreement');
    if(gap&&agreement.grant.zone!=='forest')return finish('contact-not-in-camp');
    if(gap>agreement.grant.limit)return finish('over-limit');""",
            ),
            (
                "      const back = io.move",
                """      if(gap){
        const request=io.step([lead],'request-help',6,ref('hill'))[0];
        records.visit={member:lead,zone:io.at(lead),outbound:outbound.id,request:request.id,at:s.now};
        const matched=agreement.request({member:lead,zone:io.at(lead),at:s.now,amount:gap,
             receipt:request.id,consent:plan!=='declined'});
        if(!matched)return finish('declined');
        records.relation=matched;
      }
      const back = io.move""",
            ),
            ("            field.charge(amount);", "            field.charge(own);"),
            ("            records.paid = amount;", "            records.paid=own;"),
            (
                "        cause: plan === 'donor' ? 'outside' : 'ransom',",
                "        cause: gap?'ally':'ransom',relation:records.relation??null,",
            ),
            (
                "        helper: ticket ? lead : null,",
                "        helper: gap?agreement.grant.helper:lead,",
            ),
        ],
    )
    manifest = encode({k: sha(v) for k, v in files.items()})
    target = work / sha(manifest)
    if not target.exists():
        with tempfile.TemporaryDirectory(dir=work) as p:
            for k, v in files.items():
                write(Path(p) / "parent" / k, v)
            write(Path(p) / "parent/manifest.json", manifest)
            (Path(p) / "parent").rename(target)
    verify_bundle(target, target.name)
    return target


def main(work, workers):
    out = work / "network"
    out.mkdir()
    targets = json.loads((work / "run.json").read_bytes())["versions"]
    records = []
    for m in ("react", "hurry"):
        ptr = targets[m]
        folder = build(out, work / "episodes" / ptr, ptr)
        req = [
            {
                "choice": m,
                "seed": q["seed"],
                "plan": k,
                "policy": "observe",
                "detail": True,
            }
            for k in KINDS
            for q in run.source()[1]
            if q["choice"] == m
        ]
        picked = run.jobs(folder, req, workers, True)
        require(
            all(
                all(v[k] == r[k] for k in ("choice", "seed", "plan", "policy"))
                for v, r in zip(picked, req, strict=True)
            ),
            "different inputs",
        )
        records += picked
    write(out / "network.jsonl", run.batch.lines(records))
    print(len(records), digest(records))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    main(a.work.resolve(), a.workers)
