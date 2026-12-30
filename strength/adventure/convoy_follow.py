"""Who actually made it home? Contrast the same three people when a fourth leaves."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import convoy_inputs as info
from . import junction_clock as clock
from .chain_catalog import require
from .ritual_trials import load, record
from .validation import digest


def status(x):
    result = []
    for member, traveler, state in zip(info.PEOPLE, x["final"], x["remaining"], strict=True):
        require(traveler[0] == member == state[0], "traveler changed")
        result.append("D" if state[2] else "S" if traveler[1] == "village" else "U")
    return "".join(result)


def build(old, verified, first, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "outside sync")
    out.mkdir(parents=True, exist_ok=True)
    report = info.prior.public()
    previous = info.j.parent.public()
    prior = info.a.runs.gate.public()
    for side in info.SIDES:
        key = "pursue-" + side
        current = load(first / "hold", key)
        late = load(old / "clock", key)
        require(
            prior["runs"]["clock/" + key] == [len(late), digest(late)]
            and report["raw"][key] == [len(current), digest(current)],
            "unverified opening",
        )
        base = clock.rows(verified, old / "day", "pursue", side, previous)
        newer = {info.a.addr(r): r for r in late}
        rows = []
        for src, seq in (("archive", [newer.get(info.a.addr(v), v) for v in base]), ("repeat", current)):
            for v in seq:
                lv, s, m = info.a.addr(v)
                rows.append(
                    {
                        "level": lv,
                        "grid": m,
                        "seed": s,
                        "source": src,
                        "side": side,
                        "baseStatus": status(v),
                        "trace": digest(v),
                        "departed": int(not v["checkpoint"]["road"]["lost"]),
                    }
                )
        if (out / (side + ".gz")).is_file():
            require(load(out, side) == rows, "other result")
        else:
            record(out, side, rows)
        print(side, len(rows), flush=True)


def compare(split, whole, states):
    route = states[split["source"], split["level"], split["grid"], split["seed"], split["side"]]
    require(route["departed"] and route["trace"] == whole["execution"], "different witness")
    before = route["baseStatus"]
    require((before.count("S"), before.count("D")) == (whole["safe"], whole["dead"]), "stale status")
    idx = info.PEOPLE.index(split["plan"])
    return {
        k: split[k] - whole[k] - int(label == "S") + int(before[idx] == label)
        for label, k in zip("SDU", ("safe", "dead", "unknown"), strict=True)
    }


if __name__ == "__main__":
    build(*(Path(k) for k in sys.argv[1:]))
