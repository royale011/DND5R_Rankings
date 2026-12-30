"""Build the offline 2A comparison directly from the checked public records."""

import json
import sys
from pathlib import Path

from strength.adventure import raiders_report as proof
from strength.adventure import town_departure as settled
from strength.adventure.chain_catalog import require
from strength.aid_choices import join
from strength.storage import ROOT

TEMPLATE = ROOT / "strength/weight-preview/triboar.html"
PAGE = ROOT / "docs/weight-preview/triboar.html"
COLUMNS = """n arrived residentAlive residentDeaths residentOpen postDeath kept escaped relicOpen
message guardDead guardStanding guardStable guardOpen safe selfSafe othersSafe dead unknown
out inPassing oa limit cast upcasts helped reachedAfterHelp allArrive lowMean highMean"""
RESULT = """n immediate escapedLate survivors deaths unresolved selfSafe alliesSafe
selfNow alliesNow woke full allDead crewHit residentHit regained allDown
booked healSpell healedHP careChecks lifts timelyResidents reached atSafety
residentDeaths residentOpen laterResidents scheduledSeconds afterSeconds exitSeconds
wakeInSafety lowMean highMean"""
SEED = 35122201


def sample(battles, residents):
    paths = {}
    for r in battles:
        if (
            int(r["seed"]) != SEED
            or r["side"] != "party"
            or r["grid"] != "square"
            or r["trial"] not in ("line", "sweep")
        ):
            continue
        leg = next(
            m for m in json.loads(r["legs"]) if m["id"] == "orog-1" and m["rd"] == 1
        )
        require(
            leg["paid"] == 30
            and leg["aim"] == "darz"
            and leg["start"] == [-35, -10]
            and leg["original"][-1]["p"] == leg["way"][-1]["p"] == [-5, -10],
            "stale example",
        )
        paths["orders"] = [leg["start"]] + [z["p"] for z in leg["original"]]
        paths[r["trial"]] = [leg["start"]] + [z["p"] for z in leg["way"]]
    require(set(paths) == {"line", "sweep", "orders"}, "missing route")
    outcomes = {}
    for r in residents:
        if (
            int(r["seed"]) != SEED
            or r["name"] != "civil-1"
            or r["grid"] != "square"
            or r["trial"] not in paths
        ):
            continue
        events = json.loads(r["treatment"])
        outcomes[r["trial"] + "/" + r["side"]] = [
            r["arrival"],
            r["status"],
            len(json.loads(r["attacks"])),
            events[0]["at"] if events else None,
        ]
    require(len(outcomes) == 6, "missing resident")
    return {"paths": paths, "outcomes": outcomes}


def report(h, battles, final):
    allowed = set(settled.grid_policy.MODES) - set(h["distance"]["quarantined"])
    require(
        h["primary"] in allowed and {r["grid"] for r in final} == allowed,
        "missing approved comparison",
    )
    return {
        "primary": h["primary"],
        "rulers": sorted(allowed),
        "totals": join(
            [v for v in battles if v["grid"] in allowed],
            "grid part side trial",
            COLUMNS,
        ),
        "final": join(final, "grid part side trial weather", RESULT),
        "sample": sample(proof.rows("battles"), proof.rows("residents"))
        if "square" in allowed
        else None,
    }


def render():
    payload = report(settled.verify(), proof.rows("totals"), settled.rows("totals"))
    template = TEMPLATE.read_text()
    require(template.count("@@DATA@@") == 1, "missing data")
    return template.replace(
        "@@DATA@@",
        json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")),
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        require(render() == PAGE.read_bytes(), "refresh triboar.html")
    else:
        Path(sys.argv[1]).write_bytes(render())
