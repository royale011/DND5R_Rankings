"""Validate actual-rescue records separately from the preserved timed pressure trials."""

import argparse
import json
import tempfile
from pathlib import Path

from . import respite_trials as days
from .field_profiles import require
from .horizon_verify import ARCHIVE
from .live_pilot import sha, HERE
from .validation import digest, encode

SUMMARY = "0f15798c35df483cd49a085f93f0bd46dd5b7cbcf7c5e34c075f82595e9a0057"


def historical_bytes(name):
    """Verify the original dated release even after the current task card changed.

    Rebind the old path only. No changes to the sealed program's other bytes
    or the archived card are allowed.
    """
    if name == "respite-card.md":
        return days.edition.CARD.read_bytes()
    data = (HERE / name).read_bytes()
    if name == "respite_edition.py":
        line = b'CARD = HERE / "respite-card-20261213.md"'
        require(data.count(line) == 1, "unexpected historical binding")
        return data.replace(line, b'CARD = HERE / "respite-card.md"')
    return data


def verify_day(path=ARCHIVE):
    data = (path / "respite.json").read_bytes()
    require(sha(data) == SUMMARY, "unreviewed day")
    expected = json.loads(data)
    plan = expected["plan"]
    require(
        all(
            sha(historical_bytes(key)) == stamp
            for key, stamp in plan["program"].items()
        ),
        "rescue program changed",
    )
    seeds = [k + i for k in days.FIRST for i in range(days.SIZE)]
    require(
        seeds == plan["seeds"]
        and not plan["probe"]
        and plan["cases"] == days.cases(0)
        and plan["parent"] == days.edition.PARENT
        and plan["rankEligible"] is False,
        "new rescue conditions",
    )
    log = (path / "respite.jsonl").read_bytes()
    rows = list(map(json.loads, log.splitlines()))
    require(log == b"".join(encode(r) + b"\n" for r in rows), "modified record format")
    require(
        data
        == encode(
            dict(plan=plan, observations=digest(rows), **days.aggregate(rows, seeds))
        ),
        "day report mismatch",
    )
    return len(rows)


def verify_choices(path=ARCHIVE, native=None):
    from . import respite_roles as roles, respite_primal as rage, respite_retry as retry

    records = {}
    for key, pin in [
        ("roles", "fb59bd8379afa300fac3c6fabd8d2947d4394506de7930e26e928710685b958d"),
        ("rage", "6c841e7278f86732776dad760182c763f0ee5bc69e7d789e446a4176d5c2a10f"),
        ("retry", "7944abe23f1177058068056218f09ffc34b042d3047797969fd04002e839a946"),
    ]:
        raw = (path / (key + ".json")).read_bytes()
        require(sha(raw) == pin, "unreviewed assignment evidence")
        records[key] = json.loads(raw)
        require(records[key]["rankEligible"] is False, "invalid eligibility")
    table = (path / "roles.csv").read_bytes()
    require(
        sha(table) == records["roles"]["sha256"]
        and records["rage"]["sources"] == rage.validate(),
        "different role or feature record",
    )
    for files in (records["rage"]["program"], records["roles"]["implementation"]):
        require(
            all(sha((HERE / k).read_bytes()) == h for k, h in files.items()),
            "changed assignment code",
        )
    if native is not None:
        actual, report = roles.render(native)
        require(table == actual and records["roles"] == report, "changed assignments")
        with tempfile.TemporaryDirectory() as work:
            result = rage.run(native, Path(work) / "trial")
            require(encode(records["rage"]) == encode(result), "changed cost")
        require(
            encode(retry.render(native)) == encode(records["retry"]),
            "changed retry bounds",
        )
    return records["roles"]["entries"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ARCHIVE)
    parser.add_argument("--native", type=Path)
    args = parser.parse_args()
    print("current rescues", verify_day(args.source))
    print("four concurrent checks", verify_choices(args.source, args.native))
