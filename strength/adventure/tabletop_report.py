"""Reconstruct the approved policies and the five independent controls from public receipts."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import grid_policy as grid
from . import tabletop_archive as archive
from . import tabletop_audit as audit
from . import tabletop_cases as cases
from . import tabletop_depth as depth
from . import tabletop_panel as panel
from . import tabletop_results as results
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .receipt_report import csv
from .signal_sources import evidence
from .validation import digest, encode

PUBLIC = cases.PUBLIC


def check_prefix(r):
    first = panel.opening(r)
    return digest([first, r["released"]])


def render(load):
    out = {}
    index = {}
    counts = Counter()
    proof = {}
    frames = {}
    keys = defaultdict(dict)
    base = {}
    changes = {}
    failed = {m: defaultdict(list) for m in grid.MODES}
    controls = 0
    high = []
    beyond = []
    obs = []
    for tag, mode in archive.NAMES.items():
        compare = tag.startswith("other")
        selected = keys[mode] if compare else None
        files = load(tag, selected)
        out.update(files)
        for m, j, r in archive.restore(files, tag, selected):
            role, plan, style, team, _, _req = j
            k = cases.identity(m, j)
            seed = k[-1]
            errors = failed[m][seed]
            try:
                if mode == "plain":
                    require(
                        not r["route"] and r["released"] == r["final"],
                        "invented mixed control",
                    )
                    audit.old.opening(m, j, r)
                    audit.old.fixture(r)
                else:
                    audit.verify(m, j, r)
                if mode == "scout" and not compare:
                    sample = depth.chance(m, j, r)
                    if sample:
                        beyond.append(sample)
            except grid.RangeConflict as err:
                errors.append([tag, *k[1:], str(err)])
            counts[tag] += 1
            x = results.status(mode, m, j, r)
            if compare:
                require(
                    k in base
                    and (k, style) not in changes
                    and check_prefix(r) == proof[k][0],
                    "different receipt before policy",
                )
                if style != "extended":
                    require(
                        digest(panel.scout(r)) == proof[k][1], "altered scouting tactic"
                    )
                if not proof[k][2]:
                    require(digest(r) == proof[k][3], "unnecessary intervention")
                    controls += 1
                changes[k, style] = x
            else:
                require(k not in base, "duplicate row")
                base[k] = x
                allowed = panel.eligibility(r)
                label = m, team, role, plan, bool(panel.scout(r))
                proof[k] = (
                    check_prefix(r),
                    digest(panel.scout(r)),
                    allowed,
                    digest(r) if not allowed else None,
                )
                if not allowed and label not in frames:
                    frames[label] = k
                    allowed = ("open",)
                keys[mode][k] = allowed
            if mode == "bard" and audit.cover.applies(r):
                high.append([*k, style])
            if r.get("rescue"):
                obs.append(x)
        index[tag] = sha(files[tag + ".json"])
    require(
        len(base) == len(cases.seeds()) * 2 * 10 and controls > 0, "incomplete roster"
    )
    for name in ("bard", "scout"):
        for key, labels in keys[name].items():
            require(all((key, v) in changes for v in labels), "missing response")

    def issue(m, key, items):
        if items:
            raise grid.RangeConflict(str(items))

    decision = grid.choose(failed, issue)
    _rows, paired, totals, net = results.cohorts(base, changes)
    for name, data in (
        ("conditions", totals),
        ("comparisons", net),
        ("paired", paired),
        ("contacts", obs),
        ("depth", beyond),
    ):
        out[name + ".csv"] = csv(data)
    out["sources.json"] = encode(evidence())
    out["summary.json"] = encode(
        {
            "grid": decision,
            "rankEligible": False,
            "scope": "2D level 10, response to B6 and B2, fixed courier and mixed opening",
            "runs": dict(counts),
            "episodes": sum(counts.values()),
            "pilot": list(cases.STARTS[:2]),
            "retained": list(cases.STARTS[2:]),
            "perBatch": 32,
            "styles": cases.STYLES,
            "controls": panel.CONTROLS,
            "noChange": controls,
            "paired": len(paired),
            "covered": high,
            "observations": len(obs),
            "deep": len(beyond),
            "input": index,
            "adapters": sha((HERE / "tabletop_parent.json").read_bytes()),
            "programs": {
                f.name: sha(f.read_bytes()) for f in sorted(HERE.glob("tabletop_*.py"))
            },
            "files": {k: sha(v) for k, v in out.items()},
        }
    )
    return out


def verify(path=PUBLIC):
    data = render(lambda name, _: archive.read(path, name))
    require(
        set(data) == {f.name for f in path.iterdir()}
        and all((path / k).read_bytes() == v for k, v in data.items()),
        "incomplete or outdated release",
    )
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path, nargs=2)
    a = p.parse_args()
    if a.generate:
        folder, out = a.generate
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT),
            "new external output only",
        )
        data = render(lambda name, keys: archive.pack(folder / name, name, keys))
        for k, v in data.items():
            write(out / k, v)
        s = json.loads(data["summary.json"])
    else:
        s = verify()
    print(s["grid"], s["runs"], s["noChange"])
