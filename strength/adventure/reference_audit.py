"""Actual Day paths plus controlled short rests on every level of the ordinary seat."""

import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

from strength.function.core import packed
from strength.function.source_world import definition
from strength.storage import ROOT

from . import aftermath_edition as native
from .chain_catalog import require
from .chapter_trials import save
from .cordon_grants import roll
from .field_profiles import packet_rows

HERE = Path(__file__).parent
TRIAL = ROOT / "docs/work-notes/tier-adventure-days/trial"


def raw(folder):
    require(not folder.resolve().is_relative_to(ROOT.resolve()), "external work area")
    folder.mkdir(parents=True, exist_ok=True)
    from . import inputs

    cards = {}
    bards = {}
    selections = []
    for level in range(1, 21):
        (r,) = packet_rows("Ref", level, None)
        cards[level] = r["profile"]
        bard = inputs.produce("Bard", level)
        require(
            bard["level"] == level
            and bard["identity"] == "Bard"
            and bard["stock"] == bard["window"] == 0,
            "wrong bard",
        )
        bards[level] = max(bard["profiles"], key=lambda v: v["weight"])["alternatives"][
            0
        ]
        pins = {level: (r["source"], r["digest"])}
        require(
            native.PINS.get(level, pins[level]) == pins[level],
            "ordinary source changed",
        )
        with patch.dict(native.PINS, pins):
            sel, _ = native.reference(level)
        require(sel["profile"] == cards[level], "wrong level")
        selections.append(sel)
    path = folder / "ref.json"
    path.write_text(
        packed(
            {
                "cards": cards,
                "bards": bards,
                "selections": selections,
                "world": definition(0),
            }
        )
    )

    def dispatch(file, *args):
        return json.loads(
            subprocess.check_output(["node", str(HERE / file), *map(str, args)])
        )

    days = dispatch("reference_days.mjs", TRIAL, path)
    for name in (
        "martial_resources",
        "casting_inventory",
        "live_actor",
        "ordinary_seat",
    ):
        text = (HERE / (name + ".mjs")).read_text()
        if name == "ordinary_seat":
            # This isolated matrix deliberately extends only the fixture's
            # level filter. No published encounter or class access is changed.
            require(text.count("sel.level === 10") == 1, "unexpected fixture")
            text = text.replace(
                "sel.level === 10",
                "Number.isInteger(sel.level) && sel.level >= 1 && sel.level <= 20",
            )
        (folder / (name + ".mjs")).write_text(text)
    (folder / "native.mjs").write_text(
        "export {Actor,Dice,prepareProfiles} from "
        + json.dumps((TRIAL / "actors.mjs").as_uri())
        + ";\n"
    )
    tests = dispatch("reference_check.mjs", folder, path)
    return days, tests


def verify(days, tests):
    cases = {
        (str(1 + (lv >= 5) + (lv >= 11) + (lv >= 17)) + z, lv)
        for lv in range(1, 21)
        for z in "ABCDE"
    }
    cases.update((str(t + 1) + "X", lv) for t, lv in enumerate((4, 9, 12, 20)))
    require(
        len(days) == 208
        and {(d["day"], d["lv"], d["shell"]) for d in days}
        == {(k, l, c) for k, l in cases for c in ("mixed", "bard")},
        "missing scene",
    )
    for d in days:
        require(
            d["starts"] == 32
            and d["applied"] == 4
            and d["eligible"] == d["paid"] <= d["rests"]
            and d["missing"] == 0
            and d["paid"] <= d["spent"] <= d["paid"] * d["lv"],
            "unexpected short rest",
        )
    require([d["lv"] for d in tests] == list(range(1, 21)), "missing seat")
    for t in tests:
        lv = t["lv"]
        for choice in ("usual", "reserve"):
            limit = lv
            for i, row in enumerate(t[choice], 3):
                require(
                    row["visit"] == i
                    and row["old"] == limit
                    and row["choice"] == choice
                    and row["before"] == 1
                    and row["maximum"] == 6 * lv + 2
                    and row["con"] == 2,
                    "invalid recovery",
                )
                total = 1
                for j, die in enumerate(row["rolls"], 1):
                    require(
                        die
                        == roll(
                            430 + lv,
                            8,
                            "ordinary-rest",
                            "audit",
                            "shelter",
                            i,
                            "warlock",
                            j,
                        )
                        and total + 2 < row["maximum"]
                        and limit > 0
                        and choice == "usual",
                        "wrong die",
                    )
                    total = min(row["maximum"], total + die + 2)
                    limit -= 1
                require(
                    (choice == "reserve" or limit == 0 or total + 2 >= row["maximum"])
                    and row["hd"] == limit
                    and row["hp"] == total,
                    "unpaid recovery",
                )
        yield {
            "level": lv,
            "baselineHP": 1,
            "baselineDice": lv,
            "afterHP": t["usual"][0]["hp"],
            "remaining": t["usual"][0]["hd"],
            "first": "/".join(map(str, t["usual"][0]["rolls"])),
            "second": "/".join(map(str, t["usual"][1]["rolls"])),
            "reserve": t["reserve"][0]["hd"],
        }


def emit(work):
    days, tests = raw(work)
    rows = list(verify(days, tests))
    print(save(work, "days", days), save(work, "recovery", rows))
    print(
        {
            k: sum(d[k] for d in days)
            for k in ("starts", "eligible", "missing", "spent", "applied")
        }
    )


if __name__ == "__main__":
    emit(Path(sys.argv[1]))
