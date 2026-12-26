"""Generate the optional, auditable multi-helper branch outside the checkout."""

import shutil
from pathlib import Path

from strength.adventure import lily_spot as parent
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT

HERE = Path(__file__).parent


def build(folder):
    require(
        not folder.exists() and not folder.resolve().is_relative_to(ROOT.resolve()),
        "new external target required",
    )
    parent.copy(folder)
    shutil.copyfile(HERE / "lily_support.mjs", folder / "lily_support.mjs")
    p = folder / "lily_visit.mjs"
    s = p.read_text()
    swaps = [
        (
            "  const canGuide = support && crew.find((b) => Object.hasOwn(b.card.access, 'Guidance'));",
            "  const {owner:canGuide,workers}=support ? assign(crew,a,room,who.now) : {workers:crew};",
        ),
        (
            "prepareGuidance(who,room,canGuide,a,crew)",
            "prepareGuidance(who,room,canGuide,a,workers)",
        ),
        (
            "let total = d20(who, crew, a, tag, 0, 'Athletics');",
            "let total = d20(who, workers, a, tag, 0, 'Athletics');",
        ),
    ]
    for k, v in swaps:
        require(s.count(k) == 1, "unreviewed resolver")
        s = s.replace(k, v)
    p.write_text("import {assign} from './lily_support.mjs';\n" + s)
