"""Verify the d8 trial against the frozen reference before replacing it in a comparison."""

from . import town_fair as fair
from . import town_proof as proof
from .chain_catalog import require
from .validation import digest

audit = proof.audit


def address(row):
    return row["side"], row["level"], row["grid"], row["seed"]


def short_branch(x):
    return sum(r["hp"] - r["before"] for r in x.get("refDice", []))


def check_spent(x, obs):
    audit.reference(x)
    mark = audit.day.mark(x, "before-choice")
    expected = obs["rested"]
    require(
        mark["at"] == expected["at"]
        and all(
            [v["hp"], False, v["hd"], v["slots"]] == b[:4]
            for v, b in zip(expected["members"], mark["body"], strict=True)
        )
        and [t for t in x["refDice"] if t["scope"] == "rest"] == obs.get("refDice", []),
        "inconsistent rest decisions",
    )


def row(x, name, old=None):
    # Respect the two different H3 opportunities when branching from the first action.
    if name == "early":
        y = proof.base.facts(x, "aid-1", "fresh", "early", None, None)
        early = {
            k: y[k]
            for k in (
                "level",
                "grid",
                "seed",
                "side",
                "arm",
                "method",
                "face",
                "forced",
                "post",
                "west",
                "westClear",
                "den",
                "cargo",
                "hostage",
                "guideDead",
                "openCargo",
                "openHostage",
                "life",
                "stop",
                "signedAt",
                "cut",
                "receipt",
            )
        }
        detail = {**early, "driver": y["driver"], "second": y["second"], "parent": ""}
    else:
        detail = proof.detail(x, "aid-1", "fair-" + name, digest(old) if old else "")
        detail.update(driver="", second=0)
    return detail | {
        "hpRestored": short_branch(x),
        "hdSpent": len(x.get("refDice", [])),
        "sites": "/".join(t["scope"] for t in x.get("refDice", [])),
    }


def collect(home, work, meta, prior):
    data = []
    roster = []

    def observe(root, folder, label, code, qs, probe):
        key = "updated/" + label
        actions = proof.base.inspect(root, folder, key, code, qs, meta)
        if probe:
            meta["probes"][key] = meta["blocks"].pop(key)
            for x in actions:
                audit.reference(x)
        else:
            proof.geometry(actions, meta, key, folder, code)
        return actions

    maps = {t["receipt"]: t for t in prior}
    for method, tag, a, b, c, group in fair.outputs(home, work, observe=observe):
        if method in ("early", "later"):
            observations = {proof.base.v.address(x): x for x, _, _ in group}
            if method == "early":
                for t in proof.decisions({tag: group}):
                    x = observations[t["level"], t["seed"], t["grid"]]
                    roster.append(
                        t
                        | {
                            "triggered": int(fair.could_spend(x)),
                            "healing": short_branch(x),
                        }
                    )
            main = {proof.base.v.address(x): x for x in a}
            for x in a + b + c:
                obs = observations[proof.base.v.address(x)]
                if x["q"].get("d4") or x["q"].get("face"):
                    base = main[proof.base.v.address(x)]
                    require(x.get("first") == base.get("first"), "earlier post changed")
                    proof.base.evidence.exact_join(base, x)
                check_spent(x, obs)
                if method == "later":
                    audit.entry(x, obs)
                else:
                    audit.checks.audit(x, x)
                data.append(row(x, method))
        else:
            for x, y in zip(a, b, strict=True):
                require(
                    x["q"] == y["q"]
                    and digest(y) in maps
                    and x["contact"] == y["contact"]
                    and x["exit"] == y["exit"]
                    and x["cargo"] == y["cargo"]
                    and x["receipts"] == y["receipts"]
                    and x["obstacles"] == y["obstacles"]
                    and x["refDice"],
                    "different outer contact",
                )
                if fair.delta(y) == "den":
                    require(
                        x["west"] == y["west"]
                        and x["h6"] == y["h6"]
                        and x["ready"] == y["ready"],
                        "changed den prefix",
                    )
                else:
                    require(
                        x["bend"]["pre"] == y["bend"]["pre"]
                        and x["bend"]["start"] == y["bend"]["start"],
                        "different rest",
                    )
                audit.reference(x)
                audit.checks.old.tail(x, "day", 0)
                data.append(row(x, method, y))
    # Use a common schema for both the replaced leaves and whole road replays.
    fields = sorted(set().union(*(a.keys() for a in data)))
    return roster, [{k: row0.get(k, "") for k in fields} for row0 in data]
