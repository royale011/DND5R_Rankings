"""Lossless public action receipts. Reuse only identical historical rows."""

import json
from collections import defaultdict

from . import course_report as prior
from . import stone_days
from .field_profiles import require
from .recovery_run import read
from .validation import digest, encode

FIXED = ("Warlock", "Ref")


def history():
    raw = prior.open_series(prior.PUBLIC)
    report = json.loads((prior.PUBLIC / "summary.json").read_bytes())
    require(
        {k: digest(v) for k, v in raw.items()} == report["measurements"],
        "changed underlying runs",
    )
    return raw


def store(rows, earlier):
    fields = {}

    def ref(x):
        return fields.setdefault(encode(x), len(fields))

    index = []
    for group in sorted(rows):
        for i, row in enumerate(rows[group]):
            key = {k: v for k, v in row.items() if k not in ("port", "team")}
            if i < len(earlier.get(group, ())):
                require(
                    key == earlier[group][i],
                    "prior behavior changed before a time boundary",
                )
                ids = None
            else:
                route = key.pop("route")
                crew = key.pop("witness")
                ids = [
                    ref(key.pop("flow")),
                    ref(key.pop("handover")),
                    ref(key),
                    ref(route["log"]),
                    ref({k: v for k, v in route.items() if k != "log"}),
                    ref(crew["crew"]),
                    ref({k: v for k, v in crew.items() if k != "crew"}),
                    ref(row.get("team")),
                ]
            p = row["port"]
            index.append(
                [
                    group,
                    i,
                    ids,
                    ref({k: v for k, v in p.items() if k != "items"}),
                    *[ref(x) for x in p["items"]],
                ]
            )
    return {
        "episodes.jsonl": stone_days.lines(index),
        "receipts.jsonl": b"".join(s + b"\n" for s in fields),
    }


def restore(folder, earlier):
    fields = read(folder / "receipts.jsonl")

    def lookup(i):
        require(type(i) is int and 0 <= i < len(fields), "bad receipt key")
        return fields[i]

    result = defaultdict(list)
    for k, i, ids, port, a, b in read(folder / "episodes.jsonl"):
        require(i == len(result[k]), "missing or reordered actions")
        if ids is None:
            require(i < len(earlier.get(k, ())), "absent history")
            row = dict(earlier[k][i])
        else:
            flow, hearing, main, log, trip, crew, budget, team = map(lookup, ids)
            row = dict(
                main,
                flow=flow,
                handover=hearing,
                route=dict(trip, log=log),
                witness=dict(budget, crew=crew),
            )
            if team is not None:
                row["team"] = team
        row["port"] = dict(lookup(port), items=[lookup(a), lookup(b)])
        result[k].append(row)
    return result
