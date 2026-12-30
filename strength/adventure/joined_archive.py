"""One evidence object per distinct value, with complete independent paths on readback."""

import json
from itertools import chain

from . import joined_prep as prep
from . import joined_priority as focus
from . import joined_trials as study
from .aftermath_trials import load
from .field_profiles import require
from .frontier_crown import validate
from .validation import digest, encode, verify_bundle

SETS = (study, focus, prep)
SERIES = {"words", "events", "views", "paid", "edges"}
CHUNK = 40000


def plan():
    return {
        "main": study.label(False),
        "priority": focus.label(),
        "protection": prep.label(),
        "rankEligible": False,
    }


def schedule():
    return chain.from_iterable(s.schedule() for s in SETS)


def bindings(path, trial):
    home = path / "trials"
    seal = json.loads((home / "complete.json").read_bytes())
    label = trial.label(False) if trial is study else trial.label()
    require(
        seal["label"] == digest(label)
        and (home / "plan.json").read_bytes() == encode(label)
        and all((home / k).read_bytes() == v for k, v in trial.scripts().items()),
        "different recording",
    )
    versions = json.loads((home / "actors.json").read_bytes())
    require(len(versions) == 4, "missing party")
    for *_, edition in versions:
        verify_bundle(path / "bases" / "icecrown_finish" / edition, edition)

    def read():
        for q, value in zip(trial.schedule(), seal["records"], strict=True):
            x = load(home / (digest(q) + ".json.gz"))
            require(digest(x) == value, "changed observation")
            yield x

    return versions, read()


def raw(main, priority, protection):
    a, b = bindings(main, study)
    x, y = bindings(priority, focus)
    c, d = bindings(protection, prep)
    return [a, x, c], chain(b, y, d)


def pack(editions, records):
    # Object IDs only refer to earlier values. A repeated path still has
    # its own input, edition, random namespace and place in the denominator.
    objects = {}

    def ref(value):
        return objects.setdefault(encode(value), len(objects))

    index = []
    for row in records:
        r = row["observation"]
        record = {}
        for k, v in sorted(r.items()):
            if k in SERIES:
                record[k] = ref([ref(i) for i in v])
            else:
                record[k] = ref(v)
        index.append(encode([row["input"], row["edition"], ref(record)]))
    data = {
        "versions.json": encode(editions),
        "plan.json": encode(plan()),
        "index.jsonl": b"\n".join(index) + b"\n",
    }
    values = list(objects)
    for i in range(0, len(values), CHUNK):
        data[f"values-{i//CHUNK:02}.jsonl"] = b"\n".join(values[i : i + CHUNK]) + b"\n"
    return data


def restore(path, include=None):
    versions = json.loads((path / "versions.json").read_bytes())
    values = []
    require((path / "plan.json").read_bytes() == encode(plan()), "variant mismatch")
    for i, p in enumerate(sorted(path.glob("values-*.jsonl"))):
        require(p.name == f"values-{i:02}.jsonl", "missing values")
        values.extend(p.read_bytes().splitlines())

    def get(i):
        require(type(i) is int and 0 <= i < len(values), "invalid object id")
        return json.loads(values[i])

    def read():
        with (path / "index.jsonl").open("rb") as f:
            for line in f:
                q, edition, record = json.loads(line)
                if include is not None and not include(q):
                    continue
                obs = {
                    k: ([get(i) for i in get(v)] if k in SERIES else get(v))
                    for k, v in get(record).items()
                }
                yield {
                    "input": q,
                    "edition": edition,
                    "observation": obs,
                    "rankEligible": False,
                }

    return versions, read()


def validate_paths(editions, rows):
    refs = [{tuple(k): v for *k, v in group} for group in editions]
    require(
        len(refs) == 3
        and all(len(d) == len(v) == 4 for d, v in zip(refs, editions, strict=True)),
        "duplicate build",
    )
    for q, x in zip(schedule(), rows, strict=True):
        validate(
            q,
            x,
            refs[
                (
                    2
                    if q["variant"] in prep.ORDERS
                    else int(q["variant"].startswith("focus"))
                )
            ][study.base.parent.key(q)],
        )
        yield q, x
