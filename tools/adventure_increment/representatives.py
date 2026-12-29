"""Isolated top-two tie trials. Do not reuse a priced menu from any other policy."""

from __future__ import annotations
from collections import Counter
from contextlib import contextmanager, ExitStack
from pathlib import Path
from time import perf_counter_ns as now
from unittest.mock import patch
import sys, inspect, linecache, sqlite3, hashlib
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.damage import graph_write_batch as graph, sampler, rebuild
from strength.damage.store import legacy_imports
from meter import profile, worker_source
from totals import load, rolls
from numerical import SUB, portfolio, compare


def identity(route):
    # keys() retains the ordered events, attack object, ownership, activation
    # conditions, concentration, access, reach, loadout, and payment description.
    return graph.keys([route])[0][0]


def representatives(rows, score, mode, stage):
    order = sorted(rows, key=score, reverse=True)
    tied = len(order) > 2 and score(order[1]) == score(order[2])
    kept = order[:2]
    if tied:
        if mode in ("rev", "shuffle"):
            perm = (
                list(reversed(order))
                if mode == "rev"
                else sorted(
                    order,
                    key=lambda r: hashlib.sha256(
                        repr(("perm1", r.name, r.turns)).encode()
                    ).digest(),
                )
            )
            ids = {id(x) for x in sorted(perm, key=score, reverse=True)[:2]}
            kept = [r for r in order if id(r) in ids][:2]
        elif mode in (stage, "both", "full", "flipped", "unordered"):
            kept = [r for r in order if score(r) >= score(order[1])]
            if mode in ("flipped", "unordered"):
                # Change enumeration only among tied members. Restore the
                # original order after the set operation, never by spell name.
                variants = (
                    list(reversed(order))
                    if mode == "flipped"
                    else sorted(
                        order,
                        key=lambda r: hashlib.sha256(
                            repr(("perm1", r.name, r.turns)).encode()
                        ).digest(),
                    )
                )
                ids = {id(r) for r in variants if score(r) >= score(order[1])}
                kept = [r for r in order if id(r) in ids]
    return kept, tied


def exact_candidates(rows):
    # Never drop a separately named, funded or sourced alias for sharing dice.
    used = {}
    for h, fields, turns, r in graph.keys(rows):
        if h in used:
            other = used[h]
            require(vars(other) == vars(r), "unrepresented route distinction")
        else:
            used[h] = r
    return list(used.values())


@contextmanager
def assignment(mode, counts, footprints):
    from dpr.resource_matrix import engine

    require(
        mode
        in (
            "old",
            "rev",
            "shuffle",
            "ledger",
            "equipment",
            "assistance",
            "both",
            "full",
            "flipped",
            "unordered",
        ),
        "experiment",
    )
    strict = mode in (
        "ledger",
        "equipment",
        "assistance",
        "both",
        "flipped",
        "unordered",
    )

    def choose(pool, target, stage):
        kept, tied = representatives(
            pool, lambda x: engine.rough(x, target), mode, stage
        )
        counts[stage + "Pools"] += 1
        counts[stage + "Options"] += len(pool)
        counts[stage + "Three"] += len(pool) >= 3
        counts[stage + "Ties"] += tied
        counts[stage + "Selected"] += len(kept)
        subset = exact_candidates(kept)
        counts[stage + "Distinct"] += len(subset)
        footprints.append([stage, len(pool), tied, [x[0] for x in graph.keys(kept)]])
        return subset if strict else kept

    def emit(original, edits, label, stack):
        source = inspect.getsource(original)
        for a, b in edits:
            require(source.count(a) == 1, ("unexpected representative source", a))
            source = source.replace(a, b)
        path = f"<isolated {label} {mode}>"
        stack.enter_context(
            patch.dict(
                linecache.cache,
                {path: (len(source), None, source.splitlines(True), path)},
            )
        )
        scope = {}
        exec(compile(source, path, "exec"), vars(engine), scope)
        require(inspect.getsource(scope[original.__name__]) == source, "different copy")
        return scope[original.__name__]

    step = "sorted(rows,key=lambda x:rough(x,target),reverse=True)[:2]"
    with ExitStack() as stack:
        stack.enter_context(patch.object(engine, "_advance", choose, create=True))
        wrapped = emit(
            engine.extend,
            [
                (
                    f"    {k}=[r for rows in pools.values() for r in {step}]",
                    f"    {k}=[r for rows in pools.values() for r in _advance(rows,target,'{stage}')]",
                )
                for k, stage in (
                    ("seeds", "equipment"),
                    ("support_seeds", "assistance"),
                )
            ],
            "expand",
            stack,
        )
        stack.enter_context(patch.object(engine, "extend", wrapped))
        # The stock fast pairing discards some route labels when their
        # untaxed attack is the same. Isolate this change with 'ledger'.
        if strict:
            stack.enter_context(patch.object(engine, "_funded", identity, create=True))
            select = emit(
                engine.solve_class_level,
                [
                    (
                        "if signature in seen:continue",
                        "signature=(*signature,_funded(r))\n            if signature in seen:continue",
                    )
                ],
                "funding",
                stack,
            )
            stack.enter_context(patch.object(engine, "solve_class_level", select))
        yield


def validated(donor, shared, prior):
    [s] = donor.glob("damage-rebuild-run-*.json")
    meta = load(s)
    require(
        meta["source_inputs"] == worker_source(shared)
        and meta["algorithm"] == rebuild.algorithm()
        and meta["source_revision"] == "v2.41.4"
        and not any(meta["change"].values()),
        "wrong source",
    )
    signed = rebuild.verify(donor, meta["edition"])
    require(
        signed["complete"]
        and signed["fixed_cards"] == 18
        and signed["signed"] == 6
        and load(donor / "timed.json")["identity"] == SUB,
        "wrong signed cards",
    )
    values = rolls(donor)
    require(
        not any(v != prior[h] for h, v in values.items() if h in prior),
        "different physics",
    )
    prior.update(values)
    return signed["scope_values_sha256"]


def run(root, label, mode, parents):
    start = now()
    legacy_imports()
    data = root / label
    prior = {}
    shared = root / "rules"
    sources = [validated(root / k, shared, prior) for k in parents]
    assigned = now()
    counts = Counter()
    footprints = []
    base = sampler.Sampler.__init__

    def extra(self, *args, **kw):
        base(self, *args, **kw)
        require(
            len(self.priors) == 1 and self.alias_stream is None, "other reuse enabled"
        )
        name = Path(self.db.execute("pragma database_list").fetchone()[2]).name
        for source in parents:
            f = root / source / "damage-work" / name
            require(
                f.is_file() and f.name.startswith(self.physics[:18]), "foreign kernel"
            )
            c = sqlite3.connect(f.resolve().as_uri() + "?mode=ro", uri=True)
            self.owned.callback(c.close)
            self.priors.append(c)

    with (
        assignment(mode, counts, footprints),
        patch.object(sampler.Sampler, "__init__", extra),
    ):
        profile(data, shared, SUB)
    solved = now()
    info = load(data / "timed.json")
    seen = {}
    stages = Counter()
    for kernel, n, seed, queries in info["requests"]:
        for k in queries:
            h = bytes.fromhex(k)
            require(
                seen.setdefault(h, (kernel, n, seed)) == (kernel, n, seed),
                "unstable address",
            )
            stages[n] += 1
    new = rolls(data)
    require(seen.keys() - prior.keys() == new.keys(), "unexpected recomputation")
    baseline = rolls(root / "firstcold")
    require(len(baseline) == 20213, "different baseline")
    values = {h: prior[h] if h in prior else new[h] for h in seen}
    require(
        all(values[k] == baseline[k] for k in seen.keys() & baseline.keys()),
        "physical mismatch",
    )
    measure = compare(portfolio(root / "firstcold"), portfolio(data))
    if mode == "old":
        require(
            info["verified"] == load(root / "firstcold/timed.json")["verified"]
            and values == baseline
            and sum(counts[k + "Pools"] for k in ("equipment", "assistance")) == 1507
            and sum(counts[k + "Ties"] for k in ("equipment", "assistance")) == 170,
            "control",
        )
    measure.update(
        mode=mode,
        summaryCounts=counts,
        counts=info["counts"],
        parents=parents,
        certificates=sources,
        signed=info["verified"],
        cohorts=digest(footprints),
        work=len(seen),
        executed=len(new),
        reused=len(seen) - len(new),
        removed=len(baseline.keys() - seen.keys()),
        added=len(seen.keys() - baseline.keys()),
        after={n: sum(r[1] == n for r in seen.values()) for n in stages},
        before=stages,
        querySet=digest(sorted(h.hex() for h in seen)),
        result=digest(sorted((k.hex(), v) for k, v in values.items())),
        setupNS=assigned - start,
        solverNS=solved - assigned,
        validationNS=now() - solved,
        rankEligible=False,
    )
    (data / "trial.json").write_bytes(encode(measure))
    print(
        mode,
        counts,
        measure["work"],
        measure["added"],
        measure["removed"],
        len(new),
        flush=True,
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4:])
