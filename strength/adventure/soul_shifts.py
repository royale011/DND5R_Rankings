"""Append these local comparisons to the existing history. No pooling of stages or pressure cases."""

from collections import Counter

from . import margin_review as previous
from .captive_report import data
from .chain_catalog import require
from .live_pilot import ROOT

HISTORY = ROOT / "docs/work-notes/town-departure-20261223/history.csv"


def explain(mode, seat, topic):
    if topic == "delivery":
        return "mass-or-availability"
    if mode in ("keep", "exhaust", "recheck"):
        return "repeat-or-reserve"
    if mode in ("prepared", "short", "rest-other", "high", "high-other"):
        return "slot-access"
    if mode in ("assisted-other", "still"):
        return "operator-access"
    if mode in ("first", "natural"):
        return "ally-availability"
    return "spell-and-help"


def summarize(ritual, transport):
    history = data(HISTORY)
    for row in history:
        require(
            sum(int(row[x]) for x in previous.LABELS) == int(row["n"]),
            "inconsistent older group",
        )
    shifts = []
    for name, rows, comparison in [
        ("ritual", ritual, "care"),
        ("delivery", transport, "strict"),
    ]:
        index = {(r["choice"], r["removed"], r["level"], r["seed"]): r for r in rows}
        keys = sorted({(r["level"], r["seed"]) for r in rows})
        checks = sorted(
            {(r["choice"], r["removed"]) for r in rows if r["choice"] != comparison}
        )
        require(len(keys) == 4, "wrong paired set")
        for subset in ("all", "A", "B", "9", "10"):
            sample = [
                (l, s)
                for l, s in keys
                if subset in ("all", str(l), "A" if s < 310000 else "B")
            ]
            require(
                len(sample) == {"all": 4, "A": 1, "B": 3, "9": 2, "10": 2}[subset],
                "unexpected cohort",
            )
            labels = Counter()
            for mode, seat in checks:

                def step(
                    key,
                    mode=mode,
                    seat=seat,
                    sample=sample,
                    index=index,
                    comparison=comparison,
                ):
                    return sum(
                        index[mode, seat, *k][key] - index[comparison, seat, *k][key]
                        for k in sample
                    ) / len(sample)

                own, ref = step("party"), step("substitute")
                change = previous.classify((own, own), (ref, ref))
                labels[change] += 1
                shifts.append(
                    {
                        "scope": name,
                        "selection": subset,
                        "base": comparison,
                        "choice": mode,
                        "seat": seat,
                        "n": len(sample),
                        "partyChange": own,
                        "refChange": ref,
                        "netChange": own - ref,
                        "direction": change,
                        "reason": explain(mode, seat, name),
                    }
                )
            history.append(
                {
                    "scope": f"2E/soul/{name}/{subset}",
                    "n": len(checks),
                    **{z: labels[z] for z in previous.LABELS},
                }
            )
    return history, shifts
