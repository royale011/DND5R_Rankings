"""Follow initial threats and voluntary resource reservations to observed outcomes."""

from collections import Counter, defaultdict

from . import lifeline_follow as follow
from . import lifeline_grid as guard
from . import lifeline_trials as runs
from .chain_catalog import require
from .grid_policy import RangeConflict, choose, consistent
from .secure_checks import direction
from .validation import digest

FORKS = {"prepay": "protect", "ready": "protectKnown", "respond": "holdGroup"}
FIELDS = ("safe", "dead", "patrol", "patrolDead", "joined", "self", "others", "allSafe")


def add(d, row, hero):
    safe = row["safe"]
    mine = safe >> hero & 1
    d.update(
        n=1,
        safe=safe.bit_count(),
        self=mine,
        others=safe.bit_count() - mine,
        allSafe=int(safe == 15),
        patrol=row["patrol"].bit_count(),
        dead=row["dead"].bit_count(),
        patrolDead=row["patrolDead"].bit_count(),
        joined=row["joined"],
        released=row["released"],
        lostFocus=row["broken"],
        trip=row["trip"],
        reaction=row["reactionLost"],
        slots=row["slots"],
        scroll=row["scroll"],
        cost=row["cast"],
    )


def changed(record, note):
    runs.play.reconcile(Counter(record), note)
    require(
        record["released"] + record["broken"] + record["reactionLost"] + record["expired"] + record["ended"]
        == record["start"]
        <= 1
        and record["trip"] + record["station"] <= 1
        and record["joined"] <= record["station"]
        and not (record["dead"] & record["safe"])
        and not (record["patrolDead"] & record["patrol"])
        and record["scroll"] + record["laterScroll"] <= 1,
        "invalid arrival",
    )


def report(data, signals, tables):
    full = defaultdict(Counter)
    actual = defaultdict(Counter)
    checks = {"square": {}, "alternating": {}}
    for (seed, hero, values), (s, branches) in zip(data, signals, strict=True):
        require(s == seed, "relabelled turn")
        batch = s // 10000
        series = "old" if batch in runs.trial.prior.FRESH else "new"
        extra = {(name, m, tag): args for name, m, tag, *args in branches}
        require(len(branches) == len(extra), "duplicate replay")
        for name, m, outcomes, logs in values:
            for tag in ("wait", "waitAlone", "ready", "prepay", "respond"):
                old = dict(zip(runs.FIELDS, outcomes[runs.DATA.index(tag)], strict=True))
                source = logs.get(tag, {})
                event = extra.pop((name, m, tag), None)
                if tag in ("wait", "waitAlone"):
                    require(bool(event) == (source.get("choice") == "control"), "selective follow-up")
                    if not event:
                        continue
                    counts = dict(zip(follow.OBS, event[0], strict=True))
                    require(
                        counts["display"] <= counts["opportunity"]
                        and counts["danceHit"] <= counts["display"]
                        and counts["down"] + counts["disabled"] + counts["conscious"] == counts["reached"],
                        "unseen attack",
                    )
                    if name != "Ref" and "/" not in name:
                        d = actual[series, m, tag]
                        d.update(counts)
                        d.update(
                            n=1,
                            blocked=int(source["later"] == "operator"),
                            later=old["trip"],
                            actualFailure=int(source["later"] == "operator" and bool(counts["danceHit"])),
                            whileQuiet=int(source["later"] == "operator" and not counts["display"]),
                        )
                    tables["enemyTurns"].append(
                        {
                            "seed": s,
                            "identity": name,
                            "mode": m,
                            "plan": tag,
                            "end": source["later"],
                            **counts,
                        }
                    )
                    continue
                expected = source.get("choice") == "together" if tag == "respond" else "prepare" in source
                require(bool(event) == expected, "missing defense or exit")
                new = old
                fault = None
                if event and event[0] != "none":
                    cause = "together" if tag == "respond" else event[0]
                    new = dict(zip(follow.FIELDS, event[-2], strict=True))
                    new_note = event[-1]
                    changed(new, new_note)
                    try:
                        guard.audit(m, new_note)
                    except RangeConflict as exc:
                        fault = str(exc)
                    if tag != "respond":
                        require(
                            digest(new_note["prepare"]) == digest(source["prepare"])
                            and not new["reactionLost"],
                            "reaction used twice",
                        )
                    tables["choices"].append(
                        {
                            "seed": s,
                            "identity": name,
                            "mode": m,
                            "plan": tag,
                            "cause": cause,
                            "safe": old["safe"],
                            "afterSafe": new["safe"],
                            "guards": old["patrol"],
                            "afterGuards": new["patrol"],
                            "first": old["joined"],
                            "after": new["joined"],
                            "cast": old["released"],
                            "afterCast": new["released"],
                            "focusLost": new["broken"],
                            "trip": old["trip"],
                            "afterTrip": new["trip"],
                        }
                    )
                checks[m][s, name, tag] = fault
                for key in (name, "13") if name != "Ref" and "/" not in name else (name,):
                    add(full[key, tag, m, batch], old, hero)
                    add(full[key, FORKS[tag], m, batch], new, hero)
            require(len(values) == 30, "incomplete seats")
        require(not extra, "extra intervention")
    for (series, mode, tag), d in sorted(actual.items()):
        tables["control"].append({"sample": series, "mode": mode, "policy": tag, **d})
    for label, batches in (("old", runs.trial.prior.FRESH), ("new", runs.trial.FRESH)):
        group = {k: v for k, v in full.items() if k[3] in batches and k[0] != "13"}
        direction(tables, "lifeline-response-" + label, group, "Ref", FORKS.items(), FIELDS, batches)
        for (name, option, m, b), v in sorted(full.items()):
            if b != batches[0]:
                continue
            a = Counter(v)
            a.update(full[name, option, m, batches[1]])
            scale = 13 if name == "13" else 1
            require(a["n"] == 572 * scale, "partial panel")
            net = {
                k + "Net": a[k] - sum(full["Ref", option, m, j][k] for j in batches) * scale for k in FIELDS
            }
            tables["confirmation"].append(
                {"sample": label, "identity": name, "mode": m, "policy": option, **a, **net}
            )
    return {
        "ruler": choose(checks, lambda m, k, value: consistent(not value, value or "")),
        "runs": digest(signals),
    }
