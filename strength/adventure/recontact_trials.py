"""4D pressure only. Follow the same initiative beyond a lost barrier; cut evidence at renewed contact."""

import gzip
import sys
from pathlib import Path

from strength.storage import ROOT

from . import relief_workshop as entry
from .chain_catalog import require
from .cove_eye_edition import install
from .relief_repeat import draws
from .validation import digest, encode, verify_bundle

SEAL = entry.outer.LAB.base
MODES = ("legacy", "current")
PLANS = (*entry.PLANS, "duo")


def driver(out):
    files = SEAL.files(entry.driver(out).parent)
    install(
        files,
        "driver.mjs",
        [
            (
                "q.arrangement==='partner'&&id==='cleric'?-1:0",
                "(q.arrangement==='partner'&&id==='cleric'||q.arrangement==='duo'&&['cleric','warlock'].includes(id))?-1:0",
            ),
            ("now()>=a.first+12", "now()>=a.first+(q.hand==='current'?6:12)"),
            (
                "if(prefix.response&&!wallHolds()){",
                "if(prefix.response&&!prefix.response.loss&&!wallHolds()){",
            ),
            (
                "      return unopened('wall-lost');",
                """      // Copy mutable attacks and commands before the next action.
      prefix.response.loss=structuredClone(prefix.response.loss);
      prefix.response.suffix=[];
    }
    if(prefix.response?.loss){
      const at=h.result();
      prefix.response.suffix.push({at:at.at,turn:t.id??null,
        places:h.where(),world:at.world.status,dead:m('rogue').actor.dead,
        disabled:at.withdrawal.workshopDisabledAt,orders:orders.length});""",
            ),
        ],
    )
    return SEAL.seal(out, files) / "driver.mjs"


def questions(who, group):
    if group == "prior":
        roots = entry.outer.sample(who, "two", "pair", "clash")
    else:
        require(group == "repeat", "new sample")
        roots = [q for q in draws(who, "originals") if not q["openCover"]]
    for q in roots:
        for plan in PLANS:
            for hand in MODES:
                row = {**q, "hand": hand, "openCover": plan == "evade"}
                if plan not in PLANS[:2]:
                    row["arrangement"] = plan
                yield row


def run(root, out, n, limit=None):
    require(
        not root.resolve().is_relative_to(ROOT)
        and not out.resolve().is_relative_to(ROOT)
        and not out.exists(),
        "external directory",
    )
    out.mkdir()
    people = entry.actors(root)
    program = driver(out)
    print("driver", program.parent.name, flush=True)
    for who, actor in people.items():
        # This verified variant needs its parent and sibling imports.
        base = entry.variant(actor)
        for name in ("prior", "repeat"):
            jobs = list(questions(who, name))[:limit]
            rows = []
            for version, split in ((actor, False), (base, True)):
                group = [q for q in jobs if ("arrangement" in q) == split]
                if group:
                    rows.extend(entry.outer.core.prior.field.execute(program, version, group, n))
            (out / (who + "-" + name + ".json.gz")).write_bytes(gzip.compress(encode(rows), mtime=0))
            print(who, name, len(rows), digest(rows), flush=True)
        verify_bundle(base, base.name)
    verify_bundle(program.parent, program.parent.name)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), *map(int, sys.argv[3:]))
