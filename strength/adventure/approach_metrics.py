"""Compare declared actions on the whole roster, then inspect the common split subset."""

from collections import Counter
from itertools import product

from . import approach_runs as run
from . import convoy_balance as previous
from .chain_catalog import require
from .margin_review import LABELS

I = run.I
PRIOR = run.report
ARMS = run.ARMS
LABELS_IN_ORDER = (
    "noSplit",
    "regular",
    "assemble",
    "alert",
    "urgent",
    "deliver",
    "pursue",
    "known",
    "window",
)
PAIRS = (
    ("regular", "assemble"),
    ("noSplit", "assemble"),
    ("assemble", "alert"),
    ("assemble", "urgent"),
    ("deliver", "assemble"),
    ("regular", "known"),
    ("regular", "window"),
)
TICKS = (8, 24, 26, 30, 36, 48, 72)


def integer(row, strings):
    return {k: s if k in strings else int(s) if s != "" else None for k, s in row.items()}


def raw(row):
    return integer(
        row,
        {
            "side",
            "model",
            "source",
            "grid",
            "driver",
            "plan",
            "reason",
            "status",
            "last",
            "execution",
            "stock",
            "crew",
            "cave",
            "fork",
        },
    )


def book(new):
    # Reuse only the certified, unmodified route actually available to that team.
    historic = PRIOR.read(PRIOR.PUBLIC / "decisions.csv.gz")
    labels = {
        previous.identity(cast): cast
        for cast in ({**v, "seed": int(v["seed"]), "level": int(v["level"])} for v in historic)
    }
    patterns = {}
    for r in PRIOR.read(PRIOR.PUBLIC / "observations.csv.gz"):
        k = previous.identity({**r, "level": int(r["level"]), "seed": int(r["seed"])})
        if labels[k]["regular"] == r["model"]:
            patterns[k] = integer(
                r, {"source", "side", "grid", "leader", "model", "plan", "reason", "execution"}
            )
    source = {}
    for r in previous.originals():
        source.setdefault(previous.identity(r), {})[
            "noSplit" if r["model"] == previous.BASE else r["model"]
        ] = r
    require(len(source) == len(labels) == 4096 and len(patterns) == 2921, "signed openings")
    for k, s in source.items():
        c = labels[k]
        s["regular"] = patterns.get(k, s["noSplit"])
        require(
            s["regular"]["plan"] == c["regular"] and s["noSplit"]["plan"] == c["noSplit"],
            "unsupported assignment",
        )
    for row in new:
        k = previous.identity(row)
        require(
            k in patterns
            and row["model"] in ARMS
            and row["model"] not in source[k]
            and row["driver"] == row["plan"] == patterns[k]["plan"]
            and row["total"] == 3 * row["cargo"] + row["escort"]
            and row["uncertain"] == row["open"]
            and row["safe"] + row["dead"] + row["unknown"] == 4,
            "unpaired run",
        )
        source[k][row["model"]] = dict(row, day2=0)
    for k, s in source.items():
        c = labels[k]
        if k not in patterns:
            for name in (*ARMS, "window", "known"):
                s[name] = s["regular"]
            continue
        require(set(ARMS) <= s.keys(), "missing assignment")
        x, y, z = (s[n] for n in ARMS)
        require(
            x["fork"] == y["fork"] == z["fork"]
            and x["signed"] == y["signed"] == z["signed"] == s["regular"]["receipt"]
            and x["look"] == y["look"] == z["look"]
            and x["alarm"] == y["alarm"] == z["alarm"]
            and x["crew"] == z["crew"]
            and x["stock"] == z["stock"],
            "non-local counterfactual",
        )
        if x["alarm"] is not None:
            require(x["last"] == z["last"] and x["cave"] == z["cave"], "second warning changed the encounter")
        # Two deliberately limited treatment rules, not priors on delaying.
        s["known"] = x if c["located"] == "1" or c["trail"] == "1" else y
        s["window"] = y if c["window"] in I.PEOPLE else x
    return source


def collapse(source, primary):
    teams = []
    gaps = []
    switches = []
    deadlines = []
    retreat = []
    durations = []
    for tag, lv, mode, part in product(I.BLOCKS, (1, 2), I.MODES, ("all", "first", "second")):
        starts = I.BLOCKS[tag]
        if part != "all":
            starts = [starts[int(part == "second")]]
        seeds = [s + k for s in starts for k in range(I.a.runs.SIZE)]
        group = [{side: source[tag, lv, mode, s, side] for side in I.SIDES} for s in seeds]
        meta = {"source": tag, "level": lv, "grid": mode, "part": part, "n": len(seeds)}
        for arm in LABELS_IN_ORDER:
            raw_rows, delta = previous.compare(group, arm, meta)
            teams.extend(raw_rows)
            gaps.append(delta)
        for a, b in PAIRS:
            switches.append(previous.contrast(meta, group, a, b))
        if part != "all":
            continue
        for side in I.SIDES:
            selected = [r[side] for r in group if r[side]["regular"]["plan"] in I.PEOPLE]
            for arm in ARMS:
                rows = [b[arm] for b in selected]
                base = {**meta, "side": side, "model": arm, "split": len(rows)}
                for h in TICKS:
                    deadline = h * 3600

                    def by(x, k, deadline=deadline):
                        return x[k] is not None and x[k] <= deadline

                    deadlines.append(
                        {
                            **base,
                            "hours": h,
                            **{
                                k: sum(by(r, k) for r in rows)
                                for k in ("look", "entered", "release", "safeAt", "signed")
                            },
                        }
                    )
                retreat.append(
                    {
                        **base,
                        **{
                            k: sum(r[k] for r in rows)
                            for k in (
                                "safe",
                                "unknown",
                                "dead",
                                "noActor",
                                "seatSafe",
                                "otherSafe",
                                "rescued8",
                                "parley",
                                "h8",
                                "open",
                                "escort",
                            )
                        },
                        "allSafe": sum(r["safe"] == 4 for r in rows),
                        "twoSleeps": sum(r["restCount"] == 2 for r in rows),
                        "reported": sum(r["status"] == "report" for r in rows),
                        "overdue": sum(r["status"] == "on-guard" for r in rows),
                    }
                )
            for watch in ("all", "report", "routine"):
                same = [b for b in selected if watch == "all" or b["assemble"]["status"] == watch]
                stats = {
                    "source": tag,
                    "level": lv,
                    "grid": mode,
                    "side": side,
                    "watch": watch,
                    "n": len(same),
                }
                for arm in ARMS:
                    stats.update(
                        {
                            arm + "_" + k: sum(b[arm][k] for b in same)
                            for k in ("escort", "safe", "dead", "open")
                        }
                    )
                stats.update(
                    onlyQuick=sum(b["urgent"]["escort"] and not b["assemble"]["escort"] for b in same),
                    onlyWait=sum(b["assemble"]["escort"] and not b["urgent"]["escort"] for b in same),
                    both=sum(b["assemble"]["escort"] and b["urgent"]["escort"] for b in same),
                )
                durations.append(stats)
    history = PRIOR.read(PRIOR.PUBLIC / "history.csv")
    for column in ("direction", "withOpen"):
        counts = Counter(r[column] for r in switches if r["grid"] == primary and r["part"] == "all")
        history.append(
            {"scope": "approach-" + column, "n": sum(counts.values()), **{k: counts[k] for k in LABELS}}
        )
    return {
        "teams": teams,
        "paired": gaps,
        "changes": switches,
        "windows": deadlines,
        "parties": retreat,
        "warnings": durations,
        "history": history,
    }
