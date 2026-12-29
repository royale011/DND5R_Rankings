"""Strict numerical experiment for the actual level-13 attack vocabulary only."""

from pathlib import Path
import sys, json
from collections import Counter
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from reissue import stamp
from totals import rolls, load

ALLOWED = set(
    "kind dice bonus flat count edge weapon studied tattoo nat vorpal mastery elf crit rerollFirstMiss rerollOne graze withinFive teamAttackAdvantage longThrowDisadv teamAutoCritMask teamNextAdvMask".split()
)
FLAGS = (
    "edge",
    "studied",
    "tattoo",
    "elf",
    "rerollFirstMiss",
    "rerollOne",
    "teamAttackAdvantage",
    "longThrowDisadv",
    "teamAutoCritMask",
    "teamNextAdvMask",
)


def supported(item):
    if (
        set(item) - {"target", "turns", "boon", "luck", "salt"}
        or item.get("boon")
        or item.get("luck")
    ):
        return None
    t = item["target"]
    if (
        t["count"] != 1
        or type(t["hp"]) is not int
        or not 0 < t["hp"] < 1000
        or not 0 < t["ac"] < 100
    ):
        return None
    if not 1 <= len(item["turns"]) <= 3:
        return None
    out = []
    ink = 0
    steer = False
    guided = False
    prior = None
    for turn in item["turns"]:
        retried = False
        for j, e in enumerate(turn):
            if (
                set(e) - ALLOWED
                or e["kind"] != "attack"
                or e.get("mastery") not in (None, "", "vex")
            ):
                return None
            if any(e.get(v, False) not in (True, False, 1, 0) for v in FLAGS):
                return None
            if e.get("rerollFirstMiss") and not e.get("rerollOne"):
                return None
            if any(
                type(v) is not int or not 0 <= v <= 100
                for v in (e["flat"], e["bonus"], e.get("graze", 0), e.get("nat", 0))
            ):
                return None
            if type(e.get("count", 1)) is not int or not 1 <= e.get("count", 1) <= 10:
                return None
            if e.get("crit", 20) not in (19, 20):
                return None
            if not all(
                1 <= a <= 12
                and 1 <= b <= 20
                and 1 <= c <= b
                and all(type(v) is int for v in (a, b, c))
                for a, b, c in e["dice"]
            ):
                return None
            for i in range(e.get("count", 1)):
                flash = bool(e.get("teamNextAdvMask") and not guided)
                guided |= flash
                static = bool(e.get("edge") or e.get("teamAttackAdvantage") or flash)
                if not static and prior is None and out:
                    steer = True
                if retried and e.get("rerollFirstMiss"):
                    steer = True
                retried |= bool(e.get("rerollFirstMiss"))
                vex = e.get("mastery") == "vex"
                prior = vex if vex == bool(e.get("studied")) else None
                ink += int(bool(e.get("tattoo")))
                out.append(
                    [
                        int(not j and not i),
                        e["flat"],
                        e["bonus"],
                        e.get("graze", 0),
                        e.get("crit", 20),
                        e.get("nat", 0),
                        int(vex),
                        int(static),
                        *[
                            int(e.get(f, 0))
                            for f in (
                                "studied",
                                "tattoo",
                                "elf",
                                "rerollFirstMiss",
                                "longThrowDisadv",
                                "teamAutoCritMask",
                            )
                        ],
                        len(e["dice"]),
                        *(n for g in e["dice"] for n in g),
                    ]
                )
    if not out or len(out) > 36:
        return None
    return ("dp" if steer or ink > 10 else "convolution"), out


def line(item, n, dec=None):
    if dec is None:
        dec = supported(item)
    require(dec is not None, "unsupported transition")
    _, parts = dec
    a = [n, item["target"]["hp"], item["target"]["ac"], len(item["turns"]), len(parts)]
    for fields in parts:
        a.extend(fields)
    return " ".join(map(str, a)) + "\n"


def generate(base, root, cold, clock, out):
    out.mkdir()
    shared = rolls(base)
    reference = rolls(cold)
    records = load(root / "types.json")
    guard = load(clock)
    require(not guard["status"], "incomplete")
    pauses = [(a + guard["origin"], b + guard["origin"]) for a, b in guard["intervals"]]
    output = []
    costs = Counter()
    with (root / "work.jsonl").open() as fp, (out / "jobs").open("x") as msg:
        for (k, branch, t, ns), s in zip(records["times"], fp, strict=True):
            key, n, seed, item = json.loads(s)
            handle = bytes.fromhex(key)
            require(
                key == k and handle == stamp(item, n, seed) and handle in reference,
                "different job",
            )
            pause = sum(max(0, min(t + ns, b) - max(t, a)) for a, b in pauses)
            if branch in ("exact", "empty"):
                stage = branch
            else:
                spec = supported(item)
                stage = spec[0] if spec is not None else "other"
                if spec is not None:
                    msg.write(line(item, n, spec))
            if handle in shared:
                require(reference[handle] == shared[handle], "conflicting parent")
            output.append([key, stage, ns - pause, n, int(handle in shared)])
            costs[stage] += ns - pause
    require(
        len(output) == len(reference) == len({r[0] for r in output}) == 20213,
        "coverage",
    )
    (out / "class.json").write_bytes(encode(output))
    print(
        Counter(v[1] for v in output), {k: round(v / 1e9, 2) for k, v in costs.items()}
    )
    print(Counter(v[1] for v in output if not v[-1]))


if __name__ == "__main__":
    generate(*map(Path, sys.argv[1:6]))
