"""Diagnostic board pipeline: only replace independently checked day/field terms.
No release files, hard-coded scoring weights, or substitution for missing actions.
"""

from __future__ import annotations

import json
import sys
import time
from functools import lru_cache
from itertools import pairwise
from pathlib import Path

from drill import NEXT, OLD, TERMS, read
from released import RELEASE, VERSION
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.bands import band, order_key
from strength.contracts import ENVIRONMENTS, TEAMS, Term
from strength.function.store import FunctionStore
from strength.percentiles import official_position
from strength.scope import public_keys
from strength.scoring import Replayed, Scores
from strength.storage import checksum


def tick():
    return time.perf_counter()


class Projection(FunctionStore):
    records = None

    def close(self):
        try:
            super().close()
        finally:
            super()._data.cache_clear()

    # Both layers are cleared on exit. The parent expects a cached method.
    @lru_cache(maxsize=512)  # noqa: B019
    def _data(self, co, name, lv, env, mode):
        day, field, control = super()._data(co, name, lv, env, mode)
        if mode != 2 or name not in OLD or co != 1 or env != "standard":
            return day, field, control
        rows = self.records[OLD.index(name), lv]["observations"]
        require(len(rows) == 112, "incomplete calendar")
        d = {k: dict(v) for k, v in day.items()}
        f = {k: dict(v) for k, v in field.items()}
        for item in rows:
            kind, i, b, occupied, t, r = item["coordinate"]
            candidate = item["seats"]["candidate"]["mean"][0]
            if kind == "day":
                v = d[i, TEAMS.index(t), r]
                ref = item["seats"]["reference"]["mean"][0]
                require(
                    abs(v["success"] - v["margin"] / 100 - ref) < 2e-9, "new comparator"
                )
                v["margin"] = 100 * (candidate - ref)
                v["success"] = candidate
            else:
                f[i, b, int(occupied)]["ab"[r]] = candidate
        return d, f, control


def overlay(account, book, records, prior=None):
    patch = Replayed()
    with Projection(account) as proxy:
        proxy.records = records
        for name in OLD:
            require(proxy._cohort(name, 7) == 1, "separate cohort")
            for lv in range(1, 21):
                for team in TEAMS:
                    for env in ENVIRONMENTS:
                        terms = proxy.current_score_terms(
                            name, lv, environment=env, team=team
                        )
                        for group, n in [("days", 5), ("field", 34)]:
                            part = tuple(
                                Term(
                                    r["term_id"],
                                    group,
                                    r["raw_seat_pp"],
                                    r["default_weight"],
                                )
                                for r in terms
                                if r["group"] == group
                            )
                            require(len(part) == n, "incomplete budget")
                            slot = (name, lv, env, team, group)
                            if prior is not None:
                                # Preserve the exact historical bytes only for observations
                                # that are exactly unchanged from the independent old run.
                                # Never snap a new observation to a nearby old value.
                                first = {r.term_id: r for r in prior.terms[slot]}
                                signed = {
                                    r.term_id: r
                                    for r in book.level_terms(name, lv, env, team)
                                    if r.group == group
                                }
                                if all(v == first[v.term_id] for v in part):
                                    continue
                                part = tuple(
                                    signed[v.term_id] if v == first[v.term_id] else v
                                    for v in part
                                )
                            patch.terms[slot] = part
    return patch


def view(book, patch):
    results = book.evaluate(replayed=patch)
    out = {}
    for t in range(1, 5):
        order = sorted([v for (name, k), v in results.items() if k == t], key=order_key)
        for j, r in enumerate(order):
            score = r.primary.continuous
            out[r.subject.key, t] = [
                score,
                official_position(t, score),
                band(t, score),
                j + 1,
                r.primary.environment,
            ]
    return out


def compare(account, parents, data):
    prior, patched, candidate, fresh = parents
    ver = account.parents[1] / "releases" / RELEASE / "release.json"
    require(checksum(ver) == VERSION, "source edition")
    checks = json.loads(ver.read_bytes())["files"]
    for k in ("baseline.sqlite3", "score-basis.sqlite3", "public-scope.csv"):
        require(checksum(account / k) == checks[k]["sha256"], "unregistered input")
    t = tick()
    names = public_keys(account)
    book = Scores(account, include_keys=names)
    initial = view(book, Replayed())
    start = tick()
    loaded = start - t
    reports = []
    stages = []
    original = None
    for mode in ("prior", "repair", "increment", "independent"):
        t = tick()
        docs = {}
        for i in range(5):
            for lv in range(1, 21):
                folder = prior
                if mode != "prior" and lv >= TERMS.get(i, 21):
                    folder = patched
                if mode == "increment" and lv >= 3:
                    folder = candidate
                if mode == "independent":
                    folder = fresh
                r = read(folder, i, lv)
                require(
                    r["identity"]
                    == (NEXT[i] if folder in (candidate, fresh) else OLD[i])
                    and r["level"] == lv,
                    "wrong printing",
                )
                docs[i, lv] = r
        p = tick()
        repl = overlay(account, book, docs, original)
        done = tick()
        if mode == "prior":
            for (who, lv, e, team, g), rows in repl.terms.items():
                base = {
                    r.term_id: r
                    for r in book.level_terms(who, lv, e, team)
                    if r.group == g
                }
                require(set(base) == {x.term_id for x in rows}, "term ids changed")
                for v in rows:
                    old = base[v.term_id]
                    require(
                        abs(v.raw_seat_pp - old.raw_seat_pp) < 2e-8
                        and old.default_weight == v.default_weight,
                        (
                            who,
                            lv,
                            e,
                            team,
                            g,
                            v.term_id,
                            v.raw_seat_pp,
                            old.raw_seat_pp,
                        ),
                    )
            diagnostic = view(book, repl)
            termsDrift = max(abs(initial[k][0] - diagnostic[k][0]) for k in initial)
            reordered = sum(initial[k][3] != diagnostic[k][3] for k in initial)
            require(
                termsDrift < 2e-8
                and all(initial[k][2] == diagnostic[k][2] for k in initial),
                "baseline term drift",
            )
            original = repl
            repl = Replayed()
        results = view(book, repl)
        a = tick()
        # Save the full diagnostic ordering outside the project and read it back.
        table = [[k, l, v] for (k, l), v in sorted(results.items())]
        out = data.parent / ("diagnostic-" + mode + ".json")
        import os

        body = encode(
            {
                "mode": mode,
                "rankEligible": False,
                "axis": "old published schedule, partial capabilities",
                "rows": table,
            }
        )
        with out.open("xb") as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
        restored = json.loads(out.read_bytes())
        require(
            restored["rows"] == table and not restored["rankEligible"],
            "write verification",
        )
        reports.append(
            {
                "mode": mode,
                "load": p - t,
                "reassemble": done - p,
                "board": a - done,
                "saveAndCheck": tick() - a,
                "cells": len(results),
                "replacements": len(repl.terms),
                "proof": digest(table),
            }
        )
        stages.append(results)
        print(reports[-1], flush=True)
    require(stages[2] == stages[3], "incremental results differ from fresh")
    drift = max(abs(initial[k][0] - stages[0][k][0]) for k in initial)
    require(
        drift < 2e-8 and all(initial[k][2:] == stages[0][k][2:] for k in initial),
        "prior rank not reproduced",
    )
    changes = []
    for old, new in pairwise(stages[:3]):
        changes.append(
            {
                "scoresChanged": sum(abs(old[k][0] - new[k][0]) > 2e-9 for k in old),
                "thresholdsCrossed": sum(old[k][2] != new[k][2] for k in old),
                "slotsMoved": sum(old[k][3] != new[k][3] for k in old),
            }
        )
    data.write_bytes(
        encode(
            {
                "rankEligible": False,
                "initialLoad": loaded,
                "oldMaxError": termsDrift,
                "oldSortChanges": reordered,
                "passes": reports,
                "changes": changes,
            }
        )
    )


if __name__ == "__main__":
    paths = list(map(Path, sys.argv[1:]))
    compare(paths[0], paths[1:-1], paths[-1])
