"""Run before the replay helpers load their historical module named library."""

import sys
from pathlib import Path

from strength.adventure import doomvault_edition, handoff_characters, party_edition

if __name__ == "__main__":
    home = Path(sys.argv[1])
    picks = [f"Cleric:9:0:0:{k}:0" for k in range(1, 6)]
    c = handoff_characters.choices()
    out = party_edition.build(
        home,
        doomvault_edition.PICKS + picks,
        cantrip_choices=c | {k: c["Cleric:9:0:0:0:0"] for k in picks},
    )
    (home / "signature").write_text(out.name)
