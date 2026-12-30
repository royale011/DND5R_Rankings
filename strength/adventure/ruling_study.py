"""A voluntary book study during an uninterrupted rest. No invented rest on entry."""

import json

from . import museum_attic as attic
from . import museum_credit as credit
from . import museum_outfit
from . import ruling_batch as batch
from . import ruling_journey as j
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change

# start after the last survey; deadline is the public launch agreement
# (leave at least one Magic action for the passage launch).
TIMES = {
    "study": (3600, 7500),
    "earlier": (3601, 7200),
    "spare": (3601, 7500),
    "last": (3900, 7500),
    "late": (3901, 7500),
    "away": (3600, 7500),
}


def build(root):
    f = opened(j.build(root))
    change(
        f,
        "museum.mjs",
        [
            (
                "  const topology=",
                """  gear.push({id:'folio',kind:'item',holder:rr.study.holder});
  const hasText=()=>pos('folio').holder===owner && at('folio')===at(owner);
  const topology=""",
            ),
            (
                "o.visible.at==='bay'&&o.now+3600<=close",
                """o.visible.at==='bay'&&o.now+3600<=rr.study.end""",
            ),
            (
                "if(ctx.phase==='begin')party.rests.begin(ctx.actorId,'short');",
                """if(ctx.phase==='begin'){
        need(ctx.actorId===owner&&hasText()&&able(owner)&&!caster.used.has('recovery'),'not ready for book study');
        party.rests.begin(ctx.actorId,'short');
      }""",
            ),
            (
                "admission.remaining===member(traveler).actor.slots[0]",
                """admission.remaining+Number(caster.used.has('recovery'))===member(traveler).actor.slots[0]""",
            ),
            (
                "const period=party.rests.finish(a.id);",
                """need(a.id===owner && hasText() && at(owner)==='bay' && clock()<=rr.study.end,'missing book on completion');
    const period=party.rests.finish(a.id);""",
            ),
            (
                "gate:{admission,",
                """gate:{study:{book:pos('folio'),used:caster.used.has('recovery'),rests:caster.shortCount},admission,""",
            ),
        ],
    )
    return seal(root / "museum-code", f)


def driver():
    raw = attic.driver()
    require(raw.count("  p.wait(close);") == 1, "clock moved")
    return raw.replace(
        "  p.wait(close);",
        """  const {start,holder,end:until}=x.expedition.study;
  p.wait(start);
  if(holder===traveler){
    const d=p.view(traveler).attempts.find(d=>d.adapterId==='short-rest');
    assert.equal(!!d,start+3600<=until);
    if(d)assert.equal(p.start(traveler,d),start+3600);
  }
  p.wait(close);""",
    )


def requests(cards, spell):
    # These openings have already been checked for the same four-person route.
    # Retain both a stopped and a delivered sample whenever available.
    for q in batch.cases():
        if q["subject"] not in ("Ref", "Rogue"):
            continue
        for k in ("care", "high-ward", "reserve"):
            for alt in (False, True):
                for name, (t, limit) in TIMES.items():
                    row = j.route(q, 0, cards, spell, k, alt)
                    r = row["expedition"]
                    r["study"] = dict(
                        name=name,
                        holder=r["prep"]["agent"]
                        if name == "away"
                        else r["prep"]["runner"],
                        start=t,
                        end=limit,
                    )
                    yield row


def run(root, workers):
    cards = museum_outfit.profiles(root)
    spell = json.loads((root / "wizard.json").read_bytes())
    credit.execute(
        root, workers, build(root), "study", driver(), list(requests(cards, spell))
    )
