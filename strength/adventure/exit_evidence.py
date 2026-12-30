"""Public deduplicated workshop evidence. Each itinerary reopens as an independent record."""

import json

from . import aftermath_evidence as parent
from . import exit_trials as trials
from .field_profiles import require
from .live_pilot import ROOT, encode
from .validation import digest, verify_bundle

PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence/exit-20261215"
STREAMS = parent.STREAMS | {"points", "statuses"}


def prior():
    result = {}
    for item in parent.decode_rows(parent.PUBLIC, "4D"):
        q = item["input"]
        if q["plan"] not in trials.PLANS:
            continue
        k = digest(q)
        require(k not in result, "duplicate previous case")
        result[k] = item["observation"]
    require(len(result) == 512, "wrong previous coverage")
    return result


def raw(work):
    label = json.loads((work / "index.json").read_bytes())
    seals = json.loads((work / "complete.json").read_bytes())
    require(
        label == trials.contract() and digest(label) == seals["index"],
        "changed programme",
    )
    versions = trials.programs()
    for name in versions.values():
        verify_bundle(work / "bases" / "workshop_exit" / name, name)
    for q, pin in zip(trials.requests(), seals["runs"], strict=True):
        item = trials.previous.load(work / "episodes" / (digest(q) + ".json.gz"))
        require(
            trials.validate_job(q, item, versions[trials.address(q)]) == pin,
            "replaced action records",
        )
        yield item


class Archive:
    def __init__(self):
        self.objects = {}
        self.index = []

    def put(self, x):
        return self.objects.setdefault(encode(x), len(self.objects))

    def add(self, item):
        paths = []
        for key in trials.NAMES:
            branch = item["result"][key]
            fields = {
                **branch["observation"],
                "statuses": branch["statuses"],
                "points": branch["points"],
            }
            path = {
                k: [self.put(x) for x in v] if k in STREAMS else self.put(v)
                for k, v in sorted(fields.items())
            }
            paths.append(self.put(path))
        self.index.append(encode([item["input"], item["edition"], paths]))

    def files(self):
        return {
            "index.jsonl": b"\n".join(self.index) + b"\n",
            "actions.jsonl": b"\n".join(self.objects) + b"\n",
        }


def restore(folder=PUBLIC):
    data = (folder / "actions.jsonl").read_bytes().splitlines()

    def read(n):
        require(type(n) is int and 0 <= n < len(data), "invalid action index")
        return json.loads(data[n])

    for line in (folder / "index.jsonl").read_bytes().splitlines():
        q, version, paths = json.loads(line)
        result = {}
        for key, n in zip(trials.NAMES, paths, strict=True):
            fields = {
                k: list(map(read, v)) if k in STREAMS else read(v)
                for k, v in read(n).items()
            }
            result[key] = {
                "points": fields.pop("points"),
                "statuses": fields.pop("statuses"),
                "observation": fields,
            }
        yield {"input": q, "edition": version, "result": result, "rankEligible": False}
