"""Inspect pre-encounter choices before the fighting spell list is narrowed."""

import json
import sys
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from strength.damage.named_cards import card
from strength.function.named_profiles import inputs
from strength.resources.cold_cards import options
from strength.storage import ROOT

from .chain_catalog import require
from .inputs import full_vocabulary
from .social_roster import EXTRA, todo
from .station_trials import dispatch
from .validation import digest

NAMES = ("Tongues", "Comprehend Languages", "Rary's Telepathic Bond", "Message", "Sending", "Telepathy")
POOLS = ("known", "free", "arcanum", "ritual", "longBook", "shortBook")


def describe(key, variant, origin, spells):
    # Preserve uncertain or separate grants. Membership alone does not pay for a cast.
    return [
        key,
        variant,
        digest(origin),
        [k for k in origin if "language" in k.lower()],
        [[s for s in NAMES if s in spells.get(p, ())] for p in POOLS],
    ]


def part(root, out, i, n):
    result = []
    with full_vocabulary() as m:
        prep = m[2]
        require(all(s in prep.inputs.SPELL for s in NAMES), "incomplete vocabulary")
        try:
            with patch.dict(prep.inputs.SKILLS, EXTRA):
                for key, _, lv in [q for q in todo() if q[-1] == 13][i::n]:
                    for _, (h,) in options(key, lv, 0, 0):
                        result.append(describe(key, "", h, h))
        finally:
            prep.normal.cache_clear()
    if not i:
        for q in json.loads((root / "openings.json").read_bytes()):
            if q["level"] == 13 and q["role"] == "build":
                c = card(root / "cards", q["key"], 13, q["variant"])
                result.append(describe(q["key"], q["variant"], c, inputs(c)))
    (out / f"{i}.json").write_text(json.dumps(result, separators=(",", ":")))


def match(root, result):
    src = [q for q in json.loads((root / "openings.json").read_bytes()) if q["level"] == 13]
    require(
        len(src) == 4366
        and Counter((q["key"], q["variant"], q["source"]) for q in src)
        == Counter((name, v, s) for name, v, s, *_ in result),
        "changed source hands",
    )
    return src


if __name__ == "__main__":
    if sys.argv[1] == "part":
        *_, root, out, i, n = sys.argv
        part(Path(root), Path(out), int(i), int(n))
    else:
        require(not Path(sys.argv[2]).resolve().is_relative_to(ROOT.resolve()), "external outputs only")
        dispatch("interpret_cards", sys.argv[1:-1], int(sys.argv[-1]))
        match(Path(sys.argv[1]), json.loads((Path(sys.argv[2]) / "sums.json").read_bytes()))
