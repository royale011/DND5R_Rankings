"""One fresh child. Boundary probes do not change the menu, seed or sample count."""

import os, sys, json, sqlite3, hashlib, inspect, functools, textwrap
from pathlib import Path
from time import perf_counter_ns as now
from contextlib import contextmanager, ExitStack
from unittest.mock import patch
from collections import Counter
from strength.damage import (
    rebuild,
    rebuild_worker as worker,
    execute,
    cards,
    sampler,
    graph_write_batch,
)
from importlib import import_module
from strength.damage.store import legacy_imports

replay = import_module("strength.damage.replay")
from strength.adventure.chain_catalog import require

PINS = {
    "sampler.py": "7553135cbf66a8f441a7b967ee231d4a24873b0bba717ac24ad00bc4cae2e522",
    "execute.py": "35204c1e9e04540e6993deed8a72373703db7301d10b916443e6419b32ae800d",
    "extension_damage_kernel.py": "160b1a8c298070ecf691e723ed94f0da3c6a701c658ba8946bc2d0c44c4c16ab",
}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def export(path, d):
    path.write_bytes(
        json.dumps(
            d, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode()
    )


class Meter:
    def __init__(self):
        self.start = self.at = now()
        self.phase = "startup"
        self.spans = []
        self.counts = Counter()
        self.gain = []
        self.iters = []
        self.stats = []
        self.bind = []
        self.requests = []

    def switch(self, label):
        t = now()
        self.spans.append([self.at - self.start, t - self.start, self.phase])
        self.phase = label
        self.at = t

    @contextmanager
    def time(self, label):
        old = self.phase
        self.switch(label)
        try:
            yield
        finally:
            self.switch(old)

    def wrapped(self, fn, key):
        @functools.wraps(fn)
        def invoke(*a, **kw):
            with self.time(key):
                return fn(*a, **kw)

        return invoke

    def seen(self, ids, work, values, trials, seed, solver):
        # Before the first disk probe. Keep ordering and duplicates, even if a
        # packet never reaches a numerical worker. Do no extra serialization
        # inside the stream.
        self.requests.append((solver.physics, trials, seed, tuple(ids)))
        before = sum(h in values for h in ids)
        self.iters.append(
            [trials, len(ids), before, len(ids) - before - len(work), len(work)]
        )

    def after(self, work):
        self.iters[-1].append(len(work))

    def mark(self, role, lane, card):
        self.bind.append(
            [
                role,
                lane,
                card.label,
                len(self.iters),
                len(self.stats),
                now() - self.start,
            ]
        )

    def source(self, original, edits):
        src = textwrap.dedent(inspect.getsource(original)).removeprefix(
            "@contextmanager\n"
        )
        for a, b in edits:
            require(src.count(a) == 1, "updated execution boundary " + a)
            src = src.replace(a, b)
        g = original.__globals__
        namespace = {}
        exec(compile(src, "<measurement only>", "exec"), g, namespace)
        return namespace[original.__name__]


def evidence(path, origin, identity):
    # Only *newly generated* base-class rolls. No target build or previously scored seat.
    reports = list(path.glob("damage-rebuild-run-*.json"))
    require(len(reports) == 1, "one finished donor")
    stamp = json.loads(reports[0].read_bytes())
    require(
        stamp["algorithm"] == rebuild.algorithm()
        and stamp["source_inputs"] == worker_source(origin)
        and stamp["change"] == {"resources": [], "scenes": []}
        and stamp["source_revision"] == "v2.41.4",
        "donor not same edition",
    )
    cls = identity.split("/")[0]
    spec = json.loads((path / "damage-rebuild-inputs.json").read_bytes())["selection"]
    require(
        identity != cls and spec["identities"] == [cls] and spec["levels"] == [13],
        "unexpected donor",
    )
    signed = rebuild.verify(path, stamp["edition"])
    require(
        signed["complete"]
        and signed["signed"] == 6
        and not stamp["counts"].get("reused_exact_fixed"),
        "missing base verification",
    )
    return signed["scope_values_sha256"]


def worker_source(path):
    from strength.damage.rebuild_inputs import source_state

    return source_state(path)


def profile(out, shared, identity, donor=None, *, lanes=None, exchange=None):
    require(
        not out.exists() and out.resolve().is_relative_to("/tmp"), "isolated run only"
    )
    out.mkdir()
    os.environ.update(DND5R_DPR_SHARED=str(shared), DND5R_RESOURCE_ARCHIVES="0")
    meter = Meter()
    legacy_imports()
    from extension_damage_kernel import Stream

    for mod in (sampler, execute, sys.modules[Stream.__module__]):
        p = Path(mod.__file__)
        require(sha(p) == PINS[p.name], "review instrumentation again")
    with meter.time("donor validation"):
        certificate = evidence(donor, shared, identity) if donor else None
    meter.switch("setup")
    with ExitStack() as stack:
        for module in (execute, sampler):
            stack.enter_context(patch.object(module, "_meter", meter, create=True))
        hooks = []
        if exchange is not None:
            stack.enter_context(
                patch.object(sampler, "_exchange", exchange, create=True)
            )
            hooks = [
                (
                    "work=list(todo.items())",
                    '_exchange.begin(self,todo,samples,seed)\n    _meter.after(todo)\n    _meter.switch("keys")\n    work=list(todo.items())',
                ),
                (
                    "verify_peers(probe,self.values)",
                    "_exchange.finish(self,work,ids)\n    verify_peers(probe,self.values)",
                ),
            ]
        else:
            hooks = [
                (
                    "work=list(todo.items())",
                    '_meter.after(todo)\n    _meter.switch("keys")\n    work=list(todo.items())',
                )
            ]
        numeric = meter.source(
            sampler.Sampler.numeric,
            [
                (
                    "for database in self.priors:",
                    '_meter.seen(ids,todo,self.values,samples,seed,self)\n    _meter.switch("lookup")\n    for database in self.priors:',
                ),
                *hooks,
                ("with self.db:", '_meter.switch("dice write")\n        with self.db:'),
                (
                    "new=self.normalized_issued",
                    '_meter.switch("keys")\n        new=self.normalized_issued',
                ),
            ],
        )
        stack.enter_context(
            patch.object(sampler.Sampler, "numeric", meter.wrapped(numeric, "keys"))
        )
        old_init = Stream.__init__

        def launch(self, script):
            # Add timestamps only to the line-oriented boundary of the disposable JS copy.
            key = 'process.stdout.write(JSON.stringify({values:evaluate(JSON.parse(line))})+"\\n");'
            js = Path(script).read_text()
            require(js.count(key) == 1, "unrecognized numeric program")
            replacement = """const a=process.hrtime.bigint(),x=JSON.parse(line),b=process.hrtime.bigint(),y=evaluate(x),c=process.hrtime.bigint();
              const z=JSON.stringify({values:y}),d=process.hrtime.bigint();
              process.stdout.write([Number(b-a),Number(c-b),Number(d-c)].join(',')+'|'+z+'\\n');"""
            alt = Path(script).with_name("probe-" + Path(script).name)
            require(alt.resolve().is_relative_to(out.resolve()), "separate engine")
            alt.write_text(js.replace(key, replacement))
            old_init(self, alt)

        def run(self, jobs, n, seed):
            if not jobs:
                return []
            with meter.time("transfer"):
                start = now()
                message = (
                    json.dumps(
                        dict(jobs=jobs, trials=n, seed=seed), separators=(",", ":")
                    )
                    + "\n"
                )
                sent = now()
                self.proc.stdin.write(message)
                self.proc.stdin.flush()
                reply = self.proc.stdout.readline()
                received = now()
                if "|" not in reply:
                    raise ValueError("malformed stream " + reply[:140])
                stamp, raw = reply.split("|", 1)
                steps = list(map(int, stamp.split(",")))
                result = json.loads(raw)["values"]
                require(
                    len(result) == len(jobs) and len(steps) == 3, "missing response"
                )
                meter.stats.append(
                    [
                        n,
                        len(jobs),
                        start - meter.start,
                        sent - start,
                        received - sent,
                        now() - received,
                        *steps,
                        len(message.encode()),
                        len(reply.encode()),
                    ]
                )
                return result

        stack.enter_context(patch.object(Stream, "__init__", launch))
        stack.enter_context(patch.object(Stream, "__call__", run))
        init = sampler.Sampler.__init__

        def prime(self, *args, **kw):
            init(self, *args, **kw)
            if donor:
                p = (
                    donor
                    / "damage-work"
                    / Path(self.db.execute("pragma database_list").fetchone()[2]).name
                )
                require(
                    p.is_file()
                    and len(self.priors) == 1
                    and p.name.startswith(self.physics[:18]),
                    "unmatched physical source",
                )
                ref = sqlite3.connect(p.resolve().as_uri() + "?mode=ro", uri=True)
                self.owned.callback(ref.close)
                self.priors.append(ref)

        stack.enter_context(patch.object(sampler.Sampler, "__init__", prime))
        calc = meter.source(
            execute.calculate,
            [
                (
                    "legacy_imports()",
                    "_meter.mark(who,lane,card)\n    legacy_imports()",
                ),
                (
                    "menu=actions.save_menu(db,cls,lv,lane,port,price,target,card.scopes,edition)\n            who_key",
                    '_meter.switch("menu ledger")\n            menu=actions.save_menu(db,cls,lv,lane,port,price,target,card.scopes,edition)\n            who_key',
                ),
                (
                    "_,_,answer=engine.solve_class_level",
                    '_meter.switch("compare")\n            _,_,answer=engine.solve_class_level',
                ),
                (
                    "result=answer[lane]",
                    '_meter.switch("receipts")\n        result=answer[lane]',
                ),
                (
                    "route_keys=chunked_routes",
                    '_meter.counts["offers"]+=len(evidence["offers"])\n        _meter.counts["choices"]+=len(evidence["decisions"])\n        route_keys=chunked_routes',
                ),
            ],
        )
        stack.enter_context(
            patch.object(execute, "calculate", meter.wrapped(calc, "prepare"))
        )
        legal = meter.source(
            execute.legal_actions.__wrapped__,
            [
                (
                    "return offered",
                    '_meter.counts["accepted"]+=len(offered)\n            return offered',
                ),
                (
                    "def keep(r):",
                    'def keep(r):\n            _meter.counts["eligibility"]+=1',
                ),
                (
                    'with patch.object(engine,"extend",extend)',
                    'extend,prices=(_meter.wrapped(k,"generate") for k in (extend,prices))\n        with patch.object(engine,"extend",extend)',
                ),
            ],
        )
        stack.enter_context(
            patch.object(execute, "legal_actions", contextmanager(legal))
        )
        original = cards.all_builds

        def generate(*args, **kwargs):
            with meter.time("cards"):
                stream = iter(original(*args, **kwargs))
            while True:
                with meter.time("cards"):
                    try:
                        card = next(stream)
                    except StopIteration:
                        return
                    meter.gain.append(
                        [
                            card.label,
                            card.weight,
                            {key: len(value) for key, value in card.ports.items()},
                        ]
                    )
                yield card

        stack.enter_context(patch.object(cards, "all_builds", generate))
        for mod, name, stage in (
            (replay, "record", "receipts"),
            (replay, "aggregate", "verify"),
            (graph_write_batch, "write", "graph writes"),
            (graph_write_batch, "chunked_routes", "graph writes"),
        ):
            stack.enter_context(
                patch.object(mod, name, meter.wrapped(getattr(mod, name), stage))
            )
        from dpr.resource_matrix import engine

        job = engine.route_job

        def made(*a, **kw):
            meter.counts["routeCalls"] += 1
            return job(*a, **kw)

        stack.enter_context(patch.object(engine, "route_job", made))
        raw = worker.run(
            out,
            shared,
            identity=[identity],
            levels=[13],
            lanes=lanes,
            source_revision="v2.41.4",
        )
    with meter.time("verify"):
        result = rebuild.verify(out, raw["edition"])
        require(result["complete"], "incomplete")
    meter.switch("end")
    doc = dict(
        identity=identity,
        origin=meter.start,
        phases=meter.spans,
        counts=meter.counts,
        calls=meter.iters,
        packets=meter.stats,
        entries=meter.bind,
        requests=[
            [kernel, n, s, [h.hex() for h in ids]]
            for kernel, n, s, ids in meter.requests
        ],
        menus=meter.gain,
        verified=result,
        measure=raw["counts"],
        certificate=certificate,
        algorithm=raw["algorithm"],
        rankEligible=False,
    )
    export(out / "timed.json", doc)
    print(
        identity,
        len(meter.stats),
        len(meter.iters),
        raw["counts"],
        result["scope_values_sha256"],
        flush=True,
    )


if __name__ == "__main__":
    profile(
        Path(sys.argv[1]),
        Path(sys.argv[2]),
        sys.argv[3],
        None if sys.argv[4] == "-" else Path(sys.argv[4]),
        lanes=sys.argv[5:] or None,
    )
