"""Policies are installed only inside the isolated re-selection experiment."""

from collections import Counter
from contextlib import contextmanager
from unittest.mock import patch
import inspect, math, linecache
from law_values import Law
from strength.adventure.chain_catalog import require

ARMS = {"compatibility": 256, "large-reference": 8192, "sampling-only": None}


def width(observation, policy):
    reference = ARMS[policy]
    if isinstance(observation, Law):
        return observation.reference_width(reference) if reference is not None else 0.0
    require(
        type(observation) in (int, float)
        and math.isfinite(observation)
        and observation >= 0,
        "invalid sampling term",
    )
    return observation


def margin(a, b, policy):
    # Legacy .025 is a decision tolerance in effective damage units.
    return max(0.025, 3.5 * (width(a, policy) + width(b, policy)))


@contextmanager
def experiment(policy):
    from dpr.resource_matrix import engine

    require(policy in ARMS, "unknown experiment")
    original = engine.measured
    counts = Counter()

    def attach(route, row):
        v = original(route, row)
        if isinstance(v.se, Law):
            v.analytic = v.se
            v.se = None  # There is no sample SE for an analytically solved job.
        return v

    def limit(v, best):
        a, b = getattr(v, "analytic", v.se), getattr(best, "analytic", best.se)
        kind = sum(isinstance(x, Law) for x in (a, b))
        counts[("ordinary", "mixed", "analytic")[kind]] += 1
        return margin(a, b, policy)

    def sampling(value):
        # Only the sampling term can be added across weighted states.
        if hasattr(value, "analytic"):
            require(value.se is None, "mixed error channels")
            return 0.0
        return value.se

    src = inspect.getsource(engine.solve_class_level)
    for before, after in (
        ("se20=v.se,", "sampleComponent20=_sample_component(v),"),
        (
            "max(choose(s,d).se,choose(s,d).fallback.se if choose(s,d).fallback else 0)",
            "max(_sample_component(choose(s,d)),_sample_component(choose(s,d).fallback) if choose(s,d).fallback else 0)",
        ),
        (
            'result["target"]=target',
            'result["sampleComponentBound"]=result.pop("se_bound")\n        result["target"]=target',
        ),
    ):
        require(src.count(before) == 1, "changed precision consumer")
        src = src.replace(before, after)
    term = "max(.025,3.5*(v.se+best.se))"
    require(
        src.count(term) == 1 and src.count("vals=[(measured(r,measure[i]),i)") == 1,
        "changed eligibility",
    )
    # The solver uses the module's live global environment for all other
    # pricing hooks. A stale namespace copy would silently omit candidates.
    scope = {}
    rewritten = src.replace(term, "_width_admission(v,best)")
    file = "<private screen experiment>"
    # The SCC price adapter re-inspects this function. A missing linecache
    # entry would silently recompile the old coarse filter from disk.
    with (
        patch.dict(
            linecache.cache,
            {file: (len(rewritten), None, rewritten.splitlines(True), file)},
        ),
        patch.object(engine, "_sample_component", sampling, create=True),
        patch.object(engine, "measured", attach),
        patch.object(engine, "_width_admission", limit, create=True),
    ):
        exec(
            compile(
                rewritten,
                file,
                "exec",
            ),
            vars(engine),
            scope,
        )
        with patch.object(engine, "solve_class_level", scope["solve_class_level"]):
            require(
                inspect.getsource(engine.solve_class_level) == rewritten,
                "lost screening source",
            )
            yield counts
