"""Same cleric and incoming volley. Only defer the first use of Mass Heal."""

import gzip
import sys
from pathlib import Path

from strength.storage import ROOT

from . import cordon_reserve as option
from .chain_catalog import require
from .cove_eye_edition import install
from .validation import digest, encode, verify_bundle

trial = option.trial
link = option.link


def verify(b, prior):
    q = b["q"]
    require(q["who"] == "Cleric" and not q["reserve"] and q["returnAt"] == "defer", "not a treatment control")
    r, old = trial.receipt(b), trial.receipt(prior)
    require(
        b["before"] == prior["before"]
        and b["preparation"] == prior["preparation"]
        and r["volley"] == old["volley"]
        and r["saves"] == old["saves"]
        and r["actions"] == [e for e in old["actions"] if e[1] != "mend-party"],
        "changed the first attack",
    )
    require(
        b["prefix"]["at"] == prior["prefix"]["at"] and ("goal" in b) == ("goal" in prior),
        "changed entry time",
    )
    if "goal" not in b:
        return
    require(
        b["begin"]["prepared"] == prior["begin"]["prepared"]
        and b["begin"]["team"][1][7][8] == 1
        and b["watch"] == prior["watch"],
        "lost ninth level slot",
    )
    for x, y in zip(b["begin"]["team"], prior["begin"]["team"], strict=True):
        require(x[:2] == y[:2] and 0 < x[2] <= y[2] and x[7][:8] == y[7][:8], "unrelated recovery")


def run(base, work, out, n):
    require(
        not out.exists() and all(not v.resolve().is_relative_to(ROOT.resolve()) for v in (base, work, out)),
        "outside only",
    )
    out.mkdir()
    files = link.seal.files(option.driver(out).parent)
    install(
        files,
        "driver.mjs",
        [
            (
                "if(ally.hp && ally.prepared.has('Mass Heal')",
                "if(q.returnAt!=='defer' && ally.hp && ally.prepared.has('Mass Heal')",
            )
        ],
    )
    program = link.seal.seal(out, files) / "driver.mjs"
    origin = trial.parent.entry.actors(base)["Cleric"]
    actor = link.version(origin)
    prior = {
        trial.key(b["q"]): b
        for b in trial.inputs(work)
        if b["q"]["gate"] in ("now", "one") and b["q"]["who"] == "Cleric"
    }
    qs = [
        {**b["q"], "pursuit": "search", "volley": "spells", "evade": True, "returnAt": "defer"}
        for _, b in sorted(prior.items())
    ]
    require(len(qs) == 512, "lost appointment")
    rows = trial.execute(program, actor, qs, n)
    (out / "defer.json.gz").write_bytes(gzip.compress(encode(rows), mtime=0))
    verify_bundle(program.parent, program.parent.name)
    verify_bundle(actor, actor.name)
    for b in rows:
        verify(b, prior[trial.key(b["q"])])
    print("complete", len(rows), digest(rows))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), int(sys.argv[4]))
