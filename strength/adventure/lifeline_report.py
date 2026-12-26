"""Evidence without a ranking writer. Rebuild both the small and full rosters."""

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

from strength.storage import ROOT

from . import lifeline_confirmation as confirmation
from . import lifeline_effects as effects
from . import lifeline_requests as ask
from . import lifeline_roster as roster
from . import lifeline_study as study
from . import relief_report as previous
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import sha
from .validation import digest

HERE = Path(__file__).parent
SOURCES = HERE / "lifeline_sources.json"
OLD = ROOT / "docs/work-notes/relief-20261219"
PUBLIC = ROOT / "docs/work-notes/lifeline-20261220"
SMALL = ("delay", "control", "casting", "fresh", "history", "shared", "registry", "comparisons", "consent")


def verify():
    previous.verify()
    old = json.loads((OLD / "audit.json").read_bytes())
    for name, code in old["code"].items():
        require(sha((HERE / name).read_bytes()) == code, "retest " + name)
    spec = json.loads(SOURCES.read_bytes())
    for path, code in spec["files"].items():
        require(sha((ROOT / path).read_bytes()) == code, "changed prior " + path)
    for f, q, h in spec["references"]:
        require(digest(read(f, q)) == h, "changed rule " + q)
    return spec


def scripts():
    return {f.name: sha(f.read_bytes()) for f in sorted(HERE.glob("lifeline_*.py"))}


def public(folder=PUBLIC):
    info = json.loads((folder / "audit.json").read_bytes())
    require(
        info["source"] == sha(SOURCES.read_bytes())
        and info["code"] == scripts()
        and info["rankEligible"] is False,
        "stale policy",
    )
    for f, n, h in info["files"]:
        require(n > 0 and sha((folder / f).read_bytes()) == h, "changed readings " + f)
    return info


def compare(tables):
    # Evaluate the SAME quantity with both sets of seeds. Distinguish
    # role-by-role gains from a larger improvement by the replacement.
    allflips = tables["opposite"]
    labels = defaultdict(list)
    for r in allflips:
        labels[r["study"], r["prior"], r["plan"], r["metric"], r["mode"]].append(r)
    for (scope, prior, plan, term, mode), group in sorted(labels.items()):
        tables["comparisons"].append(
            {
                "study": scope,
                "prior": prior,
                "plan": plan,
                "metric": term,
                "mode": mode,
                "n": len(group),
                "both": sum(r["both"] for r in group),
                "higher": sum(r["label"] == "opposite-up" for r in group),
                "lower": sum(r["label"] == "opposite-down" for r in group),
            }
        )


def build(paths, health, work, out):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT)
        and not work.resolve().is_relative_to(ROOT),
        "scratch only",
    )
    pins = verify()
    sample = study.studies.trial
    jobs, _, maps, _ = sample.load(paths, health, "whole")
    _, field = sample.base.trials.day.fields()
    require(set(maps) == {"square", "alternating"}, "incomplete rulers")

    def batch(k):
        series = json.loads((work / k / "sums.json").read_bytes())
        require(digest(series) == pins["series"][k], "wrong exercise " + k)
        return series

    tables = defaultdict(list)
    with (OLD / "history.csv").open(encoding="utf-8-sig") as f:
        tables["history"].extend(csv.DictReader(f))
    start = len(tables["history"])
    earlier = batch("panel")
    test = study.report(earlier, tables)
    print("initial", test["checked"], flush=True)
    extra = effects.report(earlier, batch("turns"), tables)
    del earlier
    fresh_data = batch("fresh")
    fresh = confirmation.report(fresh_data, tables)
    request = ask.report(batch("appeal"), fresh_data, tables)
    del fresh_data
    print("confirmation", len(tables["actions"]), flush=True)
    bank = roster.report(work / "verified", [k for k, deck in jobs], tables)
    require(bank["inputs"] == pins["registry"], "unknown roster simulation")
    print("roster", bank["runs"], flush=True)
    compare(tables)
    history = tables["history"][start:]
    require(
        sum(r["opposite-up"] + r["opposite-down"] for r in history) == len(tables["opposite"]),
        "lost comparisons",
    )
    grids = [field, test["grid"], extra["ruler"], request["ruler"], fresh["grid"], bank["ruler"]]
    require(all("alternating" not in r["quarantined"] for r in grids), "invalid alternate")
    primary = "alternating" if any(r["primary"] == "alternating" for r in grids) else "square"
    files = []
    out.mkdir()
    for k, rows in sorted(tables.items()):
        require(rows and all(row.keys() == rows[0].keys() for row in rows), "inconsistent " + k)
        files.append(save(out, k, rows, compress=k not in SMALL))
    audit = {
        "source": sha(SOURCES.read_bytes()),
        "rankEligible": False,
        "primary": primary,
        "code": scripts(),
        "first": test,
        "effects": extra,
        "confirmation": fresh,
        "influence": request,
        "full": bank,
        "initialGrid": field,
        "comparisons": sum(r["n"] for r in history),
        "reversed": len(tables["opposite"]),
        "both": sum(r["both"] for r in tables["opposite"]),
        "files": files,
    }
    (out / "audit.json").write_text(json.dumps(audit, sort_keys=True, ensure_ascii=False, indent=2) + "\n")
    print(audit["primary"], audit["comparisons"], audit["reversed"], audit["both"], len(files))


if __name__ == "__main__":
    *paths, health, work, output = map(Path, sys.argv[1:])
    build(paths, health, work, output)
