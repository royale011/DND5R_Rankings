"""Verify collapse alternatives, holding every unaffected opening fixed."""

from collections import Counter

from . import return_edges as edges
from . import return_records as audit
from . import return_summary as tables
from .chain_catalog import require
from .margin_review import LABELS, classify
from .validation import digest


def collect(work, west, guard, meta):
    out = []
    for key, folder in edges.trial.branches(work, west, guard).items():
        for label, tag, rows in edges.trial.parts(folder):
            if not label.startswith("fresh-"):
                continue
            pairs = [(x, rule, q) for x in rows for rule, q in edges.calls(x)]
            if not pairs:
                continue
            name = "boundary/" + key + "-" + label
            codes = meta["codes"]["extra"]
            code = codes[key + "-" + tag]
            samples = audit.inspect(
                work / "boundary",
                work / "follow",
                name,
                code,
                [t[2] for t in pairs],
                meta,
            )
            audit.geometry(meta, name, work / "follow", code, samples)
            for (before, rule, _), y in zip(pairs, samples, strict=True):
                edges.verify(before, y)
                audit.check.audit(y, y)
                out.append(audit.facts(y, tag, "fresh", rule, None, digest(before)))
    return out


def reduce(cells, changed, history):
    variants = {}
    for x in changed:
        k = x["method"], x["parent"]
        require(x["method"] in edges.RULES and k not in variants, "duplicate boundary")
        variants[k] = x
    results = []
    for lv in audit.start.LEVELS:
        for grid in audit.start.MODES:
            probes = {}
            for name in ("solo", "outer"):
                for who in audit.start.SIDES:
                    for seed in audit.start.starts():
                        addr = ("fresh", lv, grid, who, seed)
                        base = cells["standard", addr]
                        group = {}
                        for face, t in base.items():
                            parent = (
                                t["parent"]
                                if t["method"] == "shelter"
                                else t["receipt"]
                            )
                            candidate = variants.pop((name, parent), None)
                            if candidate is not None:
                                require(
                                    tables.key(candidate) == addr
                                    and int(candidate["face"]) == face
                                    and int(candidate["hit"]) - int(t["hit"])
                                    == (-1 if name == "solo" else 1),
                                    "changed occupancy",
                                )
                            group[face] = candidate or t
                        probes[name, addr] = group
            summary = {}
            for policy in ("standard", "solo", "outer"):
                values = tables.detail(
                    cells if policy == "standard" else probes,
                    "fresh",
                    lv,
                    grid,
                    policy,
                    audit.start.starts(),
                )
                for label, ids in tables.panels("fresh").items():
                    use = set(ids)
                    selected = [t for t in values if t[0].seed in use]
                    score = tables.arm_stats(label, selected, "fresh", policy)
                    reference = summary.setdefault(label, score)
                    a = score["fullMean"] - reference["fullMean"]
                    b = score["refMean"] - reference["refMean"]
                    results.append(
                        {
                            "level": lv,
                            "grid": grid,
                            "mode": policy,
                            "panel": label,
                            **{
                                k: score[k]
                                for k in (
                                    "n",
                                    "fullMean",
                                    "refMean",
                                    "gap",
                                    "full_hit",
                                    "ref_hit",
                                    "full_cargo",
                                    "ref_cargo",
                                    "full_hostage",
                                    "ref_hostage",
                                    "full_village",
                                    "ref_village",
                                    "full_dead",
                                    "ref_dead",
                                )
                            },
                            "fullChange": a,
                            "refChange": b,
                            "delta": a - b,
                            "direction": classify((a, a), (b, b)),
                        }
                    )
    require(not variants, "dangling collapse")
    for name in ("solo", "outer"):
        labels = Counter(
            x["direction"] for x in results if x["panel"] != "all" and x["mode"] == name
        )
        history.append(
            {
                "scope": "follow-fresh-" + name,
                "n": sum(labels.values()),
                **{k: labels[k] for k in LABELS},
            }
        )
    return results
