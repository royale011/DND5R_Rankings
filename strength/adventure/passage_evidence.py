"""Canonical, ordered archive. Reuse immutable action values, never a mutable game state."""

import json
from itertools import chain

from . import exit_evidence as parent
from . import passage_matched as paired
from . import passage_trials as run
from .field_profiles import require
from .live_pilot import HERE, ROOT
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence/passage-20261215"
VERSIONS = json.loads((HERE / "passage_programs.json").read_bytes())
PLANS = run.trials.NAMES
OLD = ("plain", "vessel")


def version(q, arm):
    return VERSIONS[q["plan"] + ("-ref" if q["control"] else "-cleric")][arm]


def header():
    return {
        "plain": run.contract(run.schedule(), False),
        "vessel": run.contract(run.schedule(True), True),
        "matched": paired.contract(),
        "programs": VERSIONS,
    }


def base():
    for item in run.openings():
        require(
            item["edition"] == version(item["input"], "plain"), "unbound parent edition"
        )
        yield item["input"], item["result"], OLD
    for q in paired.inputs():
        yield q, None, paired.ARMS


def signature(q, arm, item):
    batch = run.select(item["main"])[0] if arm == "plain" else run.LAST
    raw = {k: v for k, v in item.items() if arm != "plain" or k != "main"}
    return run.validate(q, batch, raw, version(q, arm))


def raw(root):
    checks = {}
    for task, label in header().items():
        if task == "programs":
            continue
        p = root / task
        require((p / "index.json").read_bytes() == encode(label), "wrong trial code")
        files = run.scripts(task != "plain")
        require(
            all((p / k).read_bytes() == v for k, v in files.items()),
            "different runtime",
        )
        editions = json.loads((p / "editions.json").read_bytes())
        expected = []
        for arm in (paired.ARMS if task == "matched" else [task]):
            for plan, control in sorted(run.trials.programs()):
                v = version({"plan": plan, "control": control}, arm)
                verify_bundle(p / "bases/workshop_exit" / v, v)
                expected.append(
                    [*([arm] if task == "matched" else []), plan, control, v]
                )
        require(editions == sorted(expected), "different programmes")
        seals = json.loads((p / "complete.json").read_bytes())
        require(seals["index"] == digest(label), "wrong schedule")
        checks[task] = iter(seals["runs"])
    for q, prior, arms in base():
        pair = {}
        for arm in arms:
            source, stem = (arm, "episodes/") if arm in OLD else ("matched", arm + "-")
            item = run.trials.previous.load(
                root / source / (stem + digest(q) + ".json.gz")
            )
            if arm == "plain":
                require("main" not in item, "replaced previous observations")
                item["main"] = prior
            require(
                next(checks[source], None) == signature(q, arm, item),
                "changed continuation",
            )
            pair[arm] = item
        yield q, pair
    require(not list(chain.from_iterable(checks.values())), "unmatched records")


def parent_objects():
    return (parent.PUBLIC / "actions.jsonl").read_bytes().splitlines()


class Writer:
    def __init__(self):
        old = parent_objects()
        self.index = []
        self.initial = len(old)
        self.objects = dict(zip(old, range(len(old)), strict=True))
        require(self.initial == len(self.objects), "duplicate upstream data")

    def put(self, x):
        return self.objects.setdefault(encode(x), len(self.objects))

    def save(self, b):
        fields = {**b["observation"], "points": b["points"], "statuses": b["statuses"]}
        return self.put(
            {
                k: [self.put(x) for x in v] if k in parent.STREAMS else self.put(v)
                for k, v in sorted(fields.items())
            }
        )

    def add(self, q, pair):
        paths = []
        for arm, item in pair.items():
            primary = (
                [] if arm == "plain" else [self.save(item["main"][n]) for n in PLANS]
            )
            probes = [self.save(b) for b in item["result"].values()]
            paths.append([arm, primary, probes])
        self.index.append(encode([digest(q), paths]))

    def files(self):
        # Keep reproducible text receipts small enough for ordinary Git.
        payload = [k for k, i in self.objects.items() if i >= self.initial]
        files = {"index.jsonl": b"\n".join(self.index) + b"\n"}
        for i in range(0, len(payload), 64000):
            files[f"actions-{i//64000:03}.jsonl"] = (
                b"\n".join(payload[i : i + 64000]) + b"\n"
            )
        return files


def reader(where=PUBLIC):
    data = parent_objects()
    for i, path in enumerate(sorted(where.glob("actions-*.jsonl"))):
        require(path.name == f"actions-{i:03}.jsonl", "missing action block")
        data.extend(path.read_bytes().splitlines())

    def read(i):
        require(type(i) is int and 0 <= i < len(data), "bad passage reference")
        return json.loads(data[i])

    def open_branch(i):
        fields = {
            k: list(map(read, v)) if k in parent.STREAMS else read(v)
            for k, v in read(i).items()
        }
        return {
            "points": fields.pop("points"),
            "statuses": fields.pop("statuses"),
            "observation": fields,
        }

    return open_branch


def restore(where=PUBLIC):
    open_branch = reader(where)
    lines = (where / "index.jsonl").read_bytes().splitlines()
    for (q, prior, arms), line in zip(base(), lines, strict=True):
        token, paths = json.loads(line)
        require(token == digest(q), "changed input order")
        pair = {}
        for arm, (label, primary, continuations) in zip(arms, paths, strict=True):
            require(
                label == arm and bool(primary) == (arm != "plain"), "wrong sensitivity"
            )
            main = (
                prior
                if arm == "plain"
                else dict(zip(PLANS, map(open_branch, primary), strict=True))
            )
            keys = [k for k, _, _ in run.select(main)[0]]
            result = dict(zip(keys, map(open_branch, continuations), strict=True))
            pair[arm] = {
                "input": q,
                "result": result,
                "main": main,
                "rankEligible": False,
                "edition": version(q, arm),
            }
        yield q, pair
