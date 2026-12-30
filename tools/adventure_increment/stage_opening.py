"""All choices in one declared window. Bind actors by printed identity, never by seat."""

from pathlib import Path
import sys
from strength.adventure import party_expansion, burden_sheets, inputs, watch_teams
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from fractions import Fraction as F

SUB = ("Fighter/Champion/XPHB", "Cleric/Life Domain/XPHB", "Wizard/Evoker/XPHB")


def catalogue(level=3):
    return (*watch_teams.CLASSES, *SUB, "Ref")


def assemble(out):
    require(not out.exists() and out.resolve().is_relative_to("/tmp"), "scratch")
    out.mkdir()
    hands = {}
    picks = []
    kits = {}
    for key in catalogue():
        k = key.split("/")[0]
        kits[k] = burden_sheets.kit(k, 3, "cache")
        raw = inputs.produce(key, 3)
        props = []
        for i, q in enumerate(raw["profiles"]):
            require(len(q["alternatives"]) == 1, "different alternative scope")
            [p] = q["alternatives"]
            tag = f"{key}:3:0:0:{i}:0"
            if k != "Ref":
                picks.append(tag)
            props.append(
                dict(pick=tag, profile=p, probability=str(F(str(q["weight"]))))
            )
        hands[key] = props
    (out / "choices.json").write_bytes(encode(dict(kit=kits, hands=hands)))
    bundle = party_expansion.build(out / "expanded", picks)
    print(bundle.name, flush=True)
    (out / "address").write_text(bundle.name)


if __name__ == "__main__":
    assemble(Path(sys.argv[1]))
