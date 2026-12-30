"""Validate the explicitly stated comparison boundary. Keep this instrumentation out of timing."""

import ast
import inspect
import json
import sys
import tempfile
from collections import Counter
from hashlib import sha256
from pathlib import Path

import court
import panel

from strength.adventure import nightsea_terms as sea
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from tools.adventure_assignment import flash


def inventory():
    return dict(
        prior=(
            panel.current_openings.records,
            panel.opening_checks.distribution,
            sea.profile,
            sea.lead,
            sea.chance,
            court.probability,
            sea.choose,
            sea.Offer.__post_init__,
        ),
        shared=(flash.Window.permits, flash.options, flash.pay),
        specific=(
            panel.actor,
            panel.prepare,
            court.panel,
            court.speaker,
            court.budget,
            court.attempt,
            court.evaluate,
            court.witness,
        ),
    )


def probe(folder, checked, path):
    monitor = sys.monitoring
    counters = Counter()
    functions = inventory()
    codes = {
        inspect.unwrap(f).__code__: f.__qualname__
        for group in functions.values()
        for f in group
    }
    require(len(codes) == 19, "function count")
    monitor.use_tool_id(4, "5R local verification")

    def hit(code, offset):
        counters[code] += 1

    monitor.register_callback(4, monitor.events.PY_START, hit)
    try:
        for code in codes:
            monitor.set_local_events(4, code, monitor.events.PY_START)
        with tempfile.TemporaryDirectory() as t:
            data = Path(t) / "source.json"
            panel.prepare(folder, data)
            rows = court.panel(data)
            court.clear()
            court.evaluate(rows, "flash")
            q = json.loads(checked.read_bytes())["example"]
            crew = tuple(
                (tuple(map(tuple, stats)), level, amt)
                for stats, level, amt in q["team"]
            )
            example = q["branches"]["flash"]
            require(
                court.witness(crew, example["die"], "flash") == example, "missing proof"
            )
    finally:
        for code in codes:
            monitor.set_local_events(4, code, 0)
        monitor.register_callback(4, monitor.events.PY_START, None)
        monitor.free_tool_id(4)
    report = {}
    for kind, group in functions.items():
        report[kind] = []
        for f in group:
            original = inspect.unwrap(f)
            require(counters[original.__code__] > 0, original.__qualname__)
            report[kind].append(
                [
                    original.__module__,
                    original.__qualname__,
                    sha256(inspect.getsource(original).encode()).hexdigest(),
                ]
            )

    # Exact function-body copies ignoring line numbers, not a semantic similarity test.
    def body(f):
        from textwrap import dedent

        node = ast.parse(dedent(inspect.getsource(inspect.unwrap(f)))).body[0]
        return ast.dump(ast.Module(body=node.body, type_ignores=[]))

    old = {body(f) for f in functions["prior"] + functions["shared"]}
    clones = sum(body(f) in old for f in functions["specific"])
    with path.open("xb") as output:
        output.write(
            encode(dict(eligible=False, reached=report, exactDuplicates=clones))
        )
    print({k: len(v) for k, v in report.items()}, clones)


if __name__ == "__main__":
    probe(*(Path(p) for p in sys.argv[1:]))
