"""Recover only the previous public adapters that are transformed this time."""

import json
from functools import lru_cache

from . import signal_ledger as old
from .field_profiles import require
from .live_pilot import HERE, sha
from .validation import digest, encode

FILE = HERE / "tabletop_parent.json"
BASE = (
    "signal_scene.mjs",
    "signal_party.mjs",
    "bearing_alarm.mjs",
    "wing_flight.mjs",
    "cove_west_run.mjs",
    "signal_hail.mjs",
    "contest_day.mjs",
    "cove_west.mjs",
)
REFERENCE = (
    "perch_day.mjs",
    "backup_scout.mjs",
    "dens_home.mjs",
    "dens_inbound.mjs",
    "storm_cove.mjs",
    "treasury_return.mjs",
    "vigil_relay.mjs",
    "vigil_sequence.mjs",
)


def manifests():
    def index(p, key):
        raw = (p / key).read_bytes()
        require(
            sha(raw) == json.loads((p / "summary.json").read_bytes())["files"][key],
            "unbound parent",
        )
        return json.loads(raw)

    x = index(old.PUBLIC, "limit.json")
    b = index(old.crew.prior.PUBLIC, "bard.json")[0]
    return ((x["programs"], x["plan"][1]), (b["programs"], b["info"][1][2:]))


@lru_cache(maxsize=1)
def sources():
    blocks = old.values(FILE.read_bytes())
    answer = []
    for files, names, (known, heads) in zip(
        blocks, (BASE, REFERENCE), manifests(), strict=True
    ):
        require(set(files) == set(names) and len(heads) == 2, "unverified adapter")
        data = {n: v.encode() for n, v in files.items()}
        for m, _, _, uid, _ in heads:
            require(
                digest(known[uid]) == uid
                and all(sha(value) == known[uid][k] for k, value in data.items()),
                "program drift",
            )
        answer.append(data)
    return answer


def inputs(mode):
    raw = sources()[0]
    return {k: raw[k] for k in (BASE if mode == "bard" else BASE[:5])}


def export(signal, lookout):
    payload = []
    for folder, names, (_, heads) in zip(
        (signal / "limit", lookout / "bard"),
        (BASE, REFERENCE),
        manifests(),
        strict=True,
    ):
        payload.append(
            encode(
                {
                    k: (folder / heads[0][3] / k).read_text(encoding="utf-8")
                    for k in names
                }
            )
        )
    return old.block(payload)
