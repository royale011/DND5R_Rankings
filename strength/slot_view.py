"""Build a self-contained comparison. No ranking coordinates are read or written."""

import json
import sys
from fractions import Fraction as F
from pathlib import Path

from strength.storage import ROOT

from .adventure import slot_report as record
from .adventure.chain_catalog import require

PAGE = ROOT / "docs/weight-preview/slots.html"
TEMPLATE = ROOT / "strength/weight-preview/slots.html"


def model(folder=record.PUBLIC):
    meta = record.verified(folder)
    data = {"grid": meta["primary"]}

    def collect(label, keys, values, n):
        table = {}
        for x in record.rows(label, folder):
            address = "/".join(x[t] for t in keys.split())
            require(address not in table, "duplicate row")
            table[address] = {t: float(F(x[t])) for t in values.split()}
        require(len(table) == n, "missing condition")
        data[label] = table

    collect(
        "1A-summary",
        "grid part arm",
        "n fallen dead safe unknown denFirst hostage guard bites",
        42,
    )
    collect(
        "1B-summaries",
        "site part plan",
        "n team_gift ref_gift team_safe ref_safe team_friendsDead ref_friendsDead team_dead ref_dead team_shields team_missiles team_rays gap_score",
        288,
    )
    collect(
        "seconds",
        "part plan kind",
        "n ray_kill missile_kill ray_allyHit missile_allyHit ray_allyBurst missile_allyBurst ray_down missile_down",
        18,
    )
    collect(
        "2A-summaries",
        "site part plan",
        "n team_shields team_kept ref_kept team_dead ref_dead team_arrived ref_arrived team_unknown ref_unknown team_rays team_missiles team_dodge team_gap ref_gap",
        48,
    )
    collect(
        "2A-options",
        "grid part seat strategy",
        "n upcast kept escaped arrived dead safe unknown mageDead expired deadWithOffer fire pattern shields",
        36,
    )
    return data


def render(folder=record.PUBLIC):
    source = TEMPLATE.read_text()
    require(source.count("@@SLOTS@@") == 1, "wrong template")
    return source.replace(
        "@@SLOTS@@",
        json.dumps(
            model(folder), ensure_ascii=False, allow_nan=False, separators=(",", ":")
        ),
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_bytes(render(*[Path(s) for s in sys.argv[2:]]))
    else:
        require(PAGE.read_bytes() == render(), "refresh slots comparison")
