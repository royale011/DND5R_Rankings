"""Sealed continuations of the two previous 1C records. No edits to earlier editions."""

from pathlib import Path

from . import museum_attic as attic
from . import ruling_seat as seat
from . import ruling_study as study
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change

HERE = Path(__file__).parent


def build(root, bird):
    base = seat.build(root) if bird else attic.build(root)
    f = opened(base)
    changes = [
        (
            "  const room=cases(",
            (HERE / "night_exit.js.inc").read_text() + "\n  const room=cases(",
        ),
        ("return {gate:{", "return {night:departure(),gate:{"),
        (
            "watchRules.sight.some(e=>e[1]==='interior-pending')||!!encounter",
            """!!encounter || stepIndex!==night.steps.length ||
            !['clear','submitted'].includes(night.response) ||
            ids.some(id=>!detained.has(id)&&![...watchRules.outside,'side'].includes(at(id)))""",
        ),
    ]
    if bird:
        changes.extend(
            [
                (
                    "o.visible.at==='bay'&&o.now+3600<=rr.study.end",
                    "o.visible.at==='stall'&&o.now+3600<=rr.study.end",
                ),
                (
                    "at(owner)==='bay' && clock()<=rr.study.end",
                    "at(owner)==='stall' && clock()<=rr.study.end",
                ),
                (
                    "at(traveler)==='bay'&&able(traveler)&&actualDoor(traveler)",
                    "at(traveler)==='stall'&&areaMeasured&&night.feet===20&&night.vacant&&able(traveler)",
                ),
            ]
        )
    change(f, "museum.mjs", changes)
    change(
        f,
        "session.mjs",
        [
            (
                "['rope','hook'].includes(id)",
                "['rope','hook','outer-1','outer-2','outer-3'].includes(id)",
            )
        ],
    )
    # After everyone in this conditional test has reached safety and
    # possession is settled, irrelevant patrol cycles need not be expanded.
    change(
        f,
        "museum_watch.mjs",
        [
            (
                "if(s.ticket!==ticket)return yes(); // a new order superseded the pending arrival",
                """if(s.ticket!==ticket)return yes();
          if(pos(egg).holder===receiver&&ids.every(id=>[...outside,'side'].includes(at(id))||detained.has(id)))return yes();""",
            )
        ],
    )
    return seal(root / "museum-code", f)


def driver(bird):
    raw = study.driver() if bird else attic.driver()
    if bird:
        old = "if(i===traveler)assert.ok(move(i,'bay'));"
        require(raw.count(old) == 1, "unknown party")
        raw = raw.replace(old, "if(i===traveler)assert.ok(take(p,i,'survey-stall'));")
    return (
        raw.replace(
            "  return finish('route observation');",
            """  const t=x.expedition.night;
  if(p.now()<t.until)p.wait(t.until);
  if(['clear','submitted'].includes(t.response))p.wait(end);
  return finish('route observation');""",
        )
        .replace(
            "e.adapterId==='roof-step'",
            "['roof-step','night-step','runner-post','aisle-duty'].includes(e.adapterId)",
        )
        .replace(
            "const packet={q,transitions", "const packet={q,night:r.night,transitions"
        )
    )
