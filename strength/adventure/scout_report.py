"""Archive only reviewable receipts and exact tables. Leave the ranking edition alone."""

import json
import sys
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import reference_audit as healing
from . import reference_paths as other
from . import scout_review as review
from . import scout_spotcheck as explicit
from . import scout_tables as table
from . import town_report as prior
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import sha
from .validation import digest

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/scout-20261222"
VERSION = "guard-post-and-ordinary-rest-v1"
LARGE = ("leaves", "paired")
SHEETS = (
    "summary",
    "events",
    "routes",
    "changes",
    "timing",
    "spot",
    "supplies",
    "history",
    "leaves",
    "paired",
    "days",
    "recovery",
    "pools",
    "bank",
)
ORDER = (
    "standard",
    "strict",
    "quiet",
    "escape",
    "offset",
    "space",
    "armor",
    "reserve",
    "carry",
)


def inputs():
    files = [
        HERE / name
        for name in (
            "scout_runs.py",
            "scout_rules.mjs",
            "scout_walk.js.inc",
            "scout_sight.js.inc",
            "scout_options.py",
            "scout_layout.py",
            "scout_carry.py",
            "scout_spotcheck.py",
            "scout_reserve.py",
            "scout_timing.py",
            "scout_cover.py",
            "scout_armor.py",
            "scout_verify.py",
            "scout_review.py",
            "scout_tables.py",
            "scout_report.py",
            "reference_paths.py",
            "reference_audit.py",
            "reference_days.mjs",
            "reference_check.mjs",
            "reference_rest.mjs",
            "martial_resources.mjs",
            "ordinary_seat.mjs",
            "casting_inventory.mjs",
            "live_actor.mjs",
            "rest.mjs",
            "outpost_gate.mjs",
            "aftermath_edition.py",
            "field_profiles.py",
            "cordon_grants.py",
            "rescue_targets.py",
            "grid_policy.py",
            "return_verify.py",
            "custody_verify.py",
            "responder_physical.py",
            "duty_check.py",
            "town_ledger.py",
            "branch_precision.py",
        )
    ]
    files.extend(
        (
            prior.PUBLIC / "evidence.json",
            other.BANK,
            ROOT / "docs/work-notes/base-class-trial/cards.py",
            ROOT / "strength/function/source_world.py",
        )
    )
    files.extend(sorted(healing.TRIAL.glob("*.mjs")))
    files.extend(HERE / f for v in other.SITES.values() for f in v[1].split())
    return {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in files}


def rules():
    path = "adventure/adventure-pabtso.json"
    start = "/adventureData/0/data/1/entries/7/entries/4/entries/"
    positions = (
        [(path, start + s) for s in ("2", "3")]
        + [
            ("variantrules.json", "/variantrule/" + str(i))
            for i in (32, 53, 56, 136, 166, 195, 147, 142)
        ]
        + [("actions.json", "/action/23")]
    )
    return {n + "#" + p: digest(read(n, p)) for n, p in positions}


def rows(key, location=PUBLIC):
    require(key in SHEETS, "unregistered table")
    return prior.proof.prior.FORMER.read_table(
        location / (key + (".csv.gz" if key in LARGE else ".csv"))
    )


def verified(location=PUBLIC, *, parent=None):
    data = json.loads((location / "evidence.json").read_text())
    parent = prior.public() if parent is None else parent
    require(
        data["schema"] == VERSION
        and data["rankEligible"] is data["scoresWritten"] is False
        and data["inputs"] == inputs()
        and data["rules"] == rules(),
        "stale scope",
    )
    grid = data["geometry"]
    require(
        grid.keys() == data["blocks"].keys()
        and all(
            t["primary"] == ("alternating" if t["quarantined"] else "square")
            and "alternating" not in t["quarantined"]
            for t in grid.values()
        )
        and data["primary"] == prior.captive_report.primary(parent, grid),
        "incomplete distance test",
    )
    counts = Counter()
    for label, (n, raw, program, query) in data["blocks"].items():
        style, tag, part = label.removeprefix("arcs/").split("/")
        require(
            n > 0
            and all(len(x) == 64 for x in (raw, program, query))
            and style in ORDER
            and tag in ("together", "equal", "resupply")
            and part.split("-")[0] in ("aid", "faces", "next"),
            "bad program",
        )
        counts[style] += n
        if part.startswith("aid-") and not label.startswith("arcs/"):
            counts[style + "-root"] += n
    require(
        counts["standard-root"] == 3938 + 6 * 158 and counts["offset-root"] == 512,
        "incomplete enrollment",
    )
    dims = {
        "leaves": sum(counts[s] for s in ORDER),
        "summary": 12 * (len(table.PROTOCOL) * len(table.ARM) + len(table.SAMPLE)),
        "paired": 4 * (512 * len(table.PROTOCOL) + 64 * len(table.SAMPLE)),
        "recovery": 20,
        "days": 208,
        "bank": 45,
        "spot": 16,
        "pools": 384,
    }
    files = {k + (".csv.gz" if k in LARGE else ".csv"): k for k in SHEETS}
    require(
        len(data["tables"]) == len(files)
        and {r[0] for r in data["tables"]} == set(files),
        "missing file",
    )
    for name, n, checksum in data["tables"]:
        key = files[name]
        require(
            sha((location / name).read_bytes()) == checksum
            and len(rows(key, location)) == n == dims.get(key, n) > 0,
            "corrupt " + key,
        )
    return data


def emit(work, out):
    require(
        not out.resolve().is_relative_to(ROOT.resolve())
        and not work.resolve().is_relative_to(ROOT.resolve()),
        "external workspace only",
    )
    records, meta = review.collect(work)
    print("assembling tables", len(records), flush=True)
    result = table.compare(records)
    days, tests = healing.raw(work / "hd")
    result.update(
        leaves=records,
        spot=list(explicit.examine(work)),
        days=days,
        recovery=list(healing.verify(days, tests)),
        bank=list(other.audit_bank()),
        pools=list(other.check_pool()),
    )
    require(result.keys() == set(SHEETS), "missing output")
    out.mkdir(parents=True, exist_ok=True)
    meta.update(
        schema=VERSION,
        rankEligible=False,
        scoresWritten=False,
        inputs=inputs(),
        rules=rules(),
        tables=[save(out, k, result[k], compress=k in LARGE) for k in SHEETS],
    )
    (out / "evidence.json").write_text(
        json.dumps(meta, sort_keys=True, indent=2) + "\n"
    )
    verified(out)
    print(meta["primary"], {k: len(v) for k, v in result.items()}, flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verified()
    else:
        emit(Path(sys.argv[1]), Path(sys.argv[2]))
