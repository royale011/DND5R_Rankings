"""Offer Guidance when it would replace this caster's current Hex, not other concentration."""

import sys
from pathlib import Path

from . import road_detail, road_outing
from . import road_edition as ed
from . import road_trials as trials
from .continuity_edition import opened, seal
from .convoy_edition import change


def build(root, p):
    files = opened(p)
    change(
        files,
        ed.TURNS,
        [
            (
                "!r.actor.con && spellReady(r.pc,'Guidance')",
                "(!r.actor.con||r.actor.con==='Hex') && spellReady(r.pc,'Guidance')",
            ),
            (
                "const rank=cast(r,'Guidance');",
                """const before=r.actor.con;
      const effectsBefore=effects.current('Hex').filter(e=>e.caster===r).map(e=>e.id);
      const rank=cast(r,'Guidance');""",
            ),
            (
                "return {target:r.id,rank,skill:'Investigation',until:clock()+60};",
                """const after=r.actor.con;
          need(after==='Guidance'&&!effects.current('Hex').some(e=>e.caster===r),'old spell remained');
          return {target:r.id,rank,skill:'Investigation',until:clock()+60,before,after,effectsBefore};""",
            ),
        ],
    )
    return seal(root / "units", files)


def subjects():
    yield from road_outing.subjects("field")


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root, road_outing.build(root, road_detail.plan(root)))
    trials.execute(root, int(sys.argv[2]), code, "field", "focus", subjects())
