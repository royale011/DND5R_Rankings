"""Hold the warlock's last pact slot by agreement before the two rooms separate."""

import gzip
import sys
from pathlib import Path

from strength.storage import ROOT

from . import cordon_return as link
from .chain_catalog import require
from .cove_eye_edition import install
from .validation import digest, encode, verify_bundle

trial = link.trial
PLANS = ("plain", "save", "call", "last")


def driver(out):
    files = link.seal.files(link.driver(out).parent)
    install(
        files,
        "driver.mjs",
        [
            (
                "if(prefix.response&&!prefix.response.loss&&!wallHolds()){",
                "if(prefix.response&&!prefix.response.loss&&!wallHolds()&&t.kind!=='ended'&&t.round<5){",
            ),
            ("const prompt=mage&&(", "const prompt=mage&&['call','last'].includes(q.returnAt)&&("),
            (
                "      if((prompt||id==='warlock')",
                """      if(mage){
        const partner=m('warlock').actor;
        const info=prefix.response.decisions??=[];
        info.push([t.round,orders.length,Number(!!prompt),Object.values(h.where()),
          partner.hp,partner.slots[4],Number(!!find('relay-north')),Number(stoppedHere(h.player.view(id).observation.visible))]);
      }
      if((prompt||id==='warlock')""",
            ),
        ],
    )
    return link.seal.seal(out, files) / "driver.mjs"


def verify(b, prior):
    q = b["q"]
    require(
        b["before"] == prior["before"]
        and b["preparation"] == prior["preparation"]
        and b["prefix"]["at"] == prior["prefix"]["at"]
        and trial.receipt(b)["volley"] == trial.receipt(prior)["volley"]
        and b.get("begin") == prior.get("begin"),
        "changed approach",
    )
    require(
        q["gate"] in ("now", "one")
        and q["reserve"] == (q["returnAt"] != "plain")
        and not q.get("arrangement")
        and not q["openCover"],
        "different assignment",
    )
    if "goal" not in b:
        require(
            "goal" not in prior and b["prefix"]["reason"] == prior["prefix"]["reason"], "changed eligibility"
        )
    else:
        require(
            b["watch"] == prior["watch"] and b["goal"]["at"] <= 30 and b["withdrawal"]["deadline"] == 30,
            "changed deadline",
        )
        if q["returnAt"] == "plain":
            if "loss" in trial.receipt(prior):
                trial.verify(b, prior)
            else:
                require(b["goal"] == prior["goal"], "different unexposed outcome")


def run(base, work, out, n, plans):
    require(
        not out.exists() and all(not t.resolve().is_relative_to(ROOT.resolve()) for t in (base, work, out)),
        "external runs only",
    )
    require(plans and set(plans) <= set(PLANS), "unknown orders")
    out.mkdir()
    before = {trial.key(b["q"]): b for b in trial.inputs(work) if b["q"]["gate"] in ("now", "one")}
    require(len(before) == 1024, "unaligned appointments")
    program = driver(out)
    print("driver", program.parent.name, flush=True)
    for who, origin in trial.parent.entry.actors(base).items():
        actor = link.version(origin)
        for strategy in plans:
            qs = [
                {
                    **b["q"],
                    "pursuit": "search",
                    "volley": "spells",
                    "evade": True,
                    "returnAt": strategy,
                    "reserve": strategy != "plain",
                }
                for k, b in sorted(before.items())
                if k[0] == who
            ]
            rows = trial.execute(program, actor, qs, n)
            for row in rows:
                verify(row, before[trial.key(row["q"])])
            label = f"{who}-{strategy}"
            (out / (label + ".json.gz")).write_bytes(gzip.compress(encode(rows), mtime=0))
            print(label, len(rows), digest(rows), flush=True)
        verify_bundle(actor, actor.name)
    verify_bundle(program.parent, program.parent.name)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), int(sys.argv[4]), sys.argv[5:])
