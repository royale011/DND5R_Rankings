"""Run the original complete ordinary SCC solver from a typed card and a price transport."""
from __future__ import annotations

import argparse
import ast
import gzip
import hashlib
import json
import platform
import sys
import time
from pathlib import Path
from types import ModuleType, SimpleNamespace

LOCAL = Path(__file__).resolve().parent
sys.path.insert(0, str(LOCAL))
from framing import receive, send


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def forbid(*args, **kwargs):
    raise RuntimeError("worker tried to read an unfrozen rule input or publish to a source store")


def inputs_only(root, card):
    sys.path[:0] = [str(root / "docs/work-notes/published-coverage"), str(root)]
    from dpr.resource_matrix import model

    facts = card["facts"]
    targets = {(card["lv"], l): t for l,t in facts["targets"].items()}
    model.targets = lambda: targets
    model.slots = lambda cls, lv: tuple(facts["slots"][cls][str(lv)])
    spells = {k: ({"name": k, "level": v[0], "school": v[1]}, set(v[2])) for k,v in facts["spell"].items()}
    model.spell_data = lambda: spells
    model.read = forbid
    from dpr.resource_matrix import engine
    from dpr.resource_matrix.subclasses import team_frequency
    team_frequency.population = lambda cr: tuple(
        (p, (hp, tuple(conditions), mag, lr, at)) for p,(hp,conditions,mag,lr,at) in facts["pop"][str(cr)])
    # The official score module also imports publishing/database entry points
    # which are unused by this computation. Keep the exact published key
    # function and make accidental access to either sink fail immediately.
    gate = ModuleType("official_damage_barbs_inputs")
    text = (root / "docs/work-notes/published-coverage/official_damage_barbs_inputs.py").read_text(encoding="utf8")
    fn = next(node for node in ast.parse(text).body if isinstance(node, ast.FunctionDef) and node.name == "key_digest")
    gate.__dict__.update(hashlib=hashlib, json=json, entry=forbid, SCRATCH=None)
    exec(compile(ast.Module(body=[fn], type_ignores=[]), "<signed key function>", "exec"), gate.__dict__)
    sys.modules[gate.__name__] = gate
    sink = ModuleType("official_damage_barbs_run")
    sink.write = forbid
    sys.modules[sink.__name__] = sink
    unused = ModuleType("official_damage_personal")
    unused.extend, unused.alternatives = engine.extend, engine.alternatives
    sys.modules[unused.__name__] = unused


def solve(root, card, transport):
    inputs_only(root, card)
    from dpr.area_conditions import PreparedScopes
    from dpr.resource_matrix import engine, model
    from dpr.resource_matrix.subclasses import measure
    from native_jobs.encoding import for_jobs
    from official_damage_barbs_actions import patched
    from official_dpr_party_policies import paired_capture, policy

    if policy() != card["policy"]:
        raise ValueError("party decision signature differs")
    cls, lv, lane = card["cls"], card["lv"], card["lane"]
    spec = SimpleNamespace(**card["spec"], key=card["who"]) if card["spec"] else None
    scope = PreparedScopes({v: {frozenset(flags): p for flags,p in groups}
                            for v,groups in card["variants"].items()}, cls, lv, spec, card["option"])
    ports = {l: [model.Route(**{**r, "access": model.Access(**r["access"])}) for r in routes]
             for l,routes in card["portfolios"].items()}
    cached = {}
    timing = {"calls": 0, "used": 0, "distinct": 0, "key_cpu": 0.}

    class PriceStore:
        __call__ = measure.JobCache.__call__

        def numeric(self, jobs, samples, seed):
            before = time.process_time()
            prefix = f"{samples}/{seed}/".encode()
            names = []
            new = {}
            for job in jobs:
                normal = {**job, "turns": [[measure.dice_event(e) for e in turn] for turn in job["turns"]]}
                body = measure.json.dumps(normal, sort_keys=True, separators=(",", ":")).encode()
                h = hashlib.blake2b(prefix + body, digest_size=16).hexdigest()
                names.append(h)
                if h not in cached:
                    new[h] = normal
            timing["key_cpu"] += time.process_time() - before
            timing["calls"] += 1
            timing["used"] += len(names)
            if new:
                answers = transport(list(new), new, samples, seed)
                if len(answers) != len(new) or any(v is None for v in answers):
                    raise ValueError("incomplete numeric price response")
                cached.update(zip(new, answers, strict=True))
            timing["distinct"] = len(cached)
            return [cached[k] for k in names]

    store = PriceStore()
    def project():
        return engine.solve_class_level(cls, lv, *card["sample"], portfolios=ports, lanes=[lane], party=True,
                                        deployments=scope, simulation=store)[2][lane]
    clock, cpu = time.perf_counter(), time.process_time()
    with for_jobs(), patched(cls, lv, card["own"], card["fee"], True):
        with paired_capture() as receipts:
            revised = project()
        detail = receipts[lane]
        original = project() if detail["changed"] else revised
    payload = {"value": original, "retained": detail["lost"], "amended": revised if detail["changed"] else None}
    timing.update(cpu=time.process_time()-cpu, wall=time.perf_counter()-clock, python=sys.version.split()[0],
                  platform=platform.platform())
    return {"hash": card["hash"], "rules": card["rules"], "dice": card["dice"], "policy": card["policy"],
            "sha256": hashlib.sha256(canonical(payload)).hexdigest(), "timing": timing, "payload": payload}


def serve(root):
    input_, output = sys.stdin.buffer, sys.stdout.buffer
    req,_ = receive(input_)
    if req.get("type") != "start":
        raise ValueError("missing card frame")
    if req["code"] != "local-control":
        manifest = (root / "cohort-manifest.json").read_bytes()
        if hashlib.sha256(manifest).hexdigest() != req["code"]:
            raise ValueError("different worker release")
        for name,h in json.loads(manifest).items():
            path = (root / name).resolve()
            if not path.is_relative_to(root.resolve()) or hashlib.sha256(path.read_bytes()).hexdigest() != h:
                raise ValueError(("worker code hash mismatch",name))
    def quote(keys, jobs, samples, seed):
        send(output, {"type": "price", "n": samples, "seed": seed, "h": keys})
        answer,_ = receive(input_)
        if answer.get("type") != "prices":
            raise ValueError("unexpected price response")
        missing = answer.get("missing", [])
        if missing:
            if any(type(i) is not int or not 0 <= i < len(keys) for i in missing):
                raise ValueError("invalid event index")
            send(output, {"type": "uncached", "rows": [jobs[keys[i]] for i in missing]})
            final,_ = receive(input_)
            if final.get("type") != "resolved" or len(final["values"]) != len(missing):
                raise ValueError("unconfirmed physical event")
            for i, value in zip(missing, final["values"], strict=True):
                answer["values"][i] = value
        return answer["values"]
    result = solve(root.resolve(), req["card"], quote)
    result.update(type="done", lease=req["lease"], input_sha=req["input_sha"], code=req["code"])
    send(output, result)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("solver_root", type=Path)
    opts = ap.parse_args()
    serve(opts.solver_root)
