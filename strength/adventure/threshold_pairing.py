"""A second coupling of the same policies. Inserting one wait must not move every later die."""

import json

from . import signal_ledger as frames
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, sha

SOURCE = HERE / "threshold_watch.json"
STARTS = HERE / "threshold_draws.json"


def watch(base):
    (source,) = frames.values(SOURCE.read_bytes())
    raw = source.encode()
    require(sha(raw) == base["wing_watch.mjs"], "different spores")
    return raw


def selected():
    rows = json.loads(STARTS.read_bytes())
    require(
        rows == sorted(rows) and len(rows) == len(set(map(tuple, rows))),
        "duplicate activation",
    )
    return set(map(tuple, rows))


def activated(r):
    pause = r["route"]["pause"]
    # No changed random input is possible before the extra enemy turn.
    # Include even a recharge roll never followed by an attack.
    return any(
        x["round"] >= pause["k"] and (x["hit"] is not None or x["recharge"] is not None)
        for x in r["route"]["watch"]
    )


def align(files):
    install(
        files,
        "wing_flight.mjs",
        [
            (
                "h.situation.threshold==='edge'?'wait':'through'",
                "['wait','edge'].includes(h.situation.threshold)?'wait':'through'",
            ),
            (
                "()=>watch.act(i,k)",
                "()=>watch.act(i,k,!stopAt?k:k===stopAt.k?'insert':k-1)",
            ),
        ],
    )
    install(
        files,
        "wing_watch.mjs",
        [
            ("function act(i, round)", "function act(i, round, slot=round)"),
            ("        round,", "        round,drawGroup:slot,"),
            ("'wing/' + round + '/' + k", "'wing/' + slot + '/' + k"),
        ],
    )
    return files
