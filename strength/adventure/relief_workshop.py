"""4D. Change the doorway order through paid waiting, never the initiative list."""

import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import shelter_outer as outer
from . import shelter_report as audit
from .chain_catalog import require
from .cove_eye_edition import install
from .live_pilot import sha
from .validation import digest, encode, verify_bundle

PLANS = ("together", "evade", "rear", "partner")


def historical(who):
    spec = json.loads((audit.PUBLIC / "summary.json").read_bytes())
    tag = who + ".json.gz"
    buf = (audit.PUBLIC / tag).read_bytes()
    require(sha(buf) == spec["files"][tag], "workshop trace drift")
    panels = json.loads(gzip.decompress(buf))
    return {k: rows for (stage, k), rows in zip(audit.jobs(who), panels, strict=True) if stage == "outer"}


def actors(root):
    spec = json.loads((audit.PUBLIC / "manifest.json").read_bytes())["outer"]
    people = {}
    for who, key in spec["versions"].items():
        p = root / key
        verify_bundle(p, key)
        people[who] = p
    require(digest({k: sha(v) for k, v in outer.driver().items()}) == spec["driver"], "driver changed")
    return people


def variant(base):
    files = outer.LAB.base.files(base)
    install(
        files,
        "workshop_exit.mjs",
        [
            ("round===c.hold &&", "round>=c.hold-1 &&"),
            (
                "need(opened||id==='wizard','expected first entrant');",
                """need(opened || (id==='cleric' && travel(c.stock,inventory,id).hands>0), 'entrance needs a hand');
      if(!opened)logAt('open-first',{id,free:travel(c.stock,inventory,id).hands});""",
            ),
        ],
    )
    return outer.LAB.base.seal(base.parent, files)


def driver(dest):
    files = outer.driver()
    install(
        files,
        "driver.mjs",
        [
            (
                "      if(t.round<q.hold){",
                """      // The door order was agreed while the group could still confer.
      // No initiative score, upcoming attack or future save enters it.
      const wait=q.hold+(!prefix.response?0:q.arrangement==='rear'&&id==='wizard'?1:
                          q.arrangement==='partner'&&id==='cleric'?-1:0);
      if(t.round<wait){""",
            ),
            (
                "passage:live.turnLog.filter(e=>e.type==='enemy-turn'||e.type==='shield-response')",
                "passage:live.turnLog.filter(e=>['enemy-turn','shield-response','pursuit','opportunity-attack','initiative-dice','threshold','aid-route','open-first'].includes(e.type))",
            ),
            (
                "disabledAt:live.withdrawal.workshopDisabledAt,positions:h.where(),orders,",
                "disabledAt:live.withdrawal.workshopDisabledAt,positions:h.where(),orders,team:state(h),",
            ),
        ],
    )
    return outer.LAB.base.seal(dest, files) / "driver.mjs"


def run(base, out, n, limit=None):
    require(
        not out.resolve().is_relative_to(ROOT) and not base.resolve().is_relative_to(ROOT), "external only"
    )
    out.mkdir()
    versions = actors(base)
    dr = driver(out)
    for who, p in versions.items():
        p = variant(p)
        qs = [
            {**q, "arrangement": plan}
            for q in outer.sample(who, "two", "pair", "clash")[:limit]
            for plan in PLANS[2:]
        ]
        rows = outer.core.prior.field.execute(dr, p, qs, n)
        (out / (who + ".json.gz")).write_bytes(gzip.compress(encode(rows), mtime=0))
        print(who, len(rows), sum("goal" in r for r in rows), digest(rows), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
