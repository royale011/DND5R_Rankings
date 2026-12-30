"""Try Mage Armor at the secured road before the already scheduled short rest."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import advance_after as after
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle


def programmes(parent, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    target = out / "programs"
    target.mkdir(parents=True, exist_ok=True)

    def build(k):
        files = opened(parent / "programs" / k)
        change = after.p.I.trial.ed.change
        change(
            files,
            "adventure/ambush.mjs",
            [
                ("if(t.tryArmor)act('self-mage-armor');", ""),
                (
                    "if(rest&&p.order==='pursue'){p.restStart();",
                    "if(rest&&p.order==='pursue'){act('self-mage-armor');p.restStart();",
                ),
                (
                    "  function restStart(){",
                    """  function readMage(){
    const a=actor('wizard');
    need(a.p.cls==='Wizard'&&[1,2].includes(a.p.level)&&held('spellbook')==='wizard','no eligible book');
    return {at:s.now,slots:[...a.slots],used:a.used.has('recovery'),ac:a.p.ac,book:held('spellbook')};
  }
  function restStart(){""",
                ),
                (
                    "    for(const id of ids)h.party.rests.begin(id,'short'",
                    "    trip.shortStart=readMage();\n    for(const id of ids)h.party.rests.begin(id,'short'",
                ),
                (
                    "  function restFinish(){return ids.map(id=>{",
                    "  function restFinish(){const results=ids.map(id=>{",
                ),
                (
                    "h.party.rests.apply(r.recovery):r;});}",
                    "h.party.rests.apply(r.recovery):r;});trip.shortEnd=readMage();return results;}",
                ),
                ("tryArmor:deal.follow==='armor',", ""),
            ],
        )
        change(
            files,
            "adventure/well_practice.mjs",
            [
                (
                    "return {q,armor,follow:x.trip.follow,",
                    "return {q,armor,rest:[x.trip.shortStart,x.trip.shortEnd],follow:x.trip.follow,",
                )
            ],
        )
        return seal(target, files).name

    result = {"main": build(load(parent, "links")["main"])}
    if not (out / "links.gz").exists():
        record(out, "links", result)
    require(result == load(out, "links"), "new controller")
    return result


def select(home, case):
    return [dict(q, follow="before") for q in after.select(home, "armor", case, "full")]


def run(src, parent, out, n):
    require(1 <= n <= 16, "physical")
    links = programmes(parent, out)
    for case in after.pre.earlier.early.LOCATIONS:
        qs = select(src, case)
        name = f"before-{case}-full"
        if not (out / (name + ".gz")).exists():
            record(out, name, after.p.I.j.stage.ed.ed.grid.play(out, links, qs, "full", n))
        batch = load(out, name)
        require([x["q"] for x in batch] == qs, "incomplete before")
        print(name, len(batch), sum(bool(r["armor"]) for r in batch), digest(batch), flush=True)
    verify_bundle(out / "programs" / links["main"], links["main"])


if __name__ == "__main__":
    run(*(Path(k) for k in sys.argv[1:4]), int(sys.argv[4]))
