"""Disentangle spelling/dispatch changes and spellbook changes. Never score these crossed arms."""

import itertools
import json
import sys
import time
from pathlib import Path

from drill import NEXT, OLD, Project, join_index, read
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode

from strength.function import cold

FIELDS = ("known", "longBook", "shortBook", "flex", "releasable", "ritual", "free")


def snapshot(home):
    with Project(home) as c:
        c.current_arm = "base"
        data = {}
        for w, g in itertools.product(range(4), repeat=2):
            data[f"{w}/{g}"] = [
                [v["weight"], v["profiles"]]
                for v in c.prepared(OLD[4], 4, w, g, cohort=1)
            ]
    (home / "book.json").write_bytes(encode(data))


class Cross(Project):
    def prepared(self, k, l, w, s, *, cohort):
        actual = super().prepared(k, l, w, s, cohort=cohort)
        if k != NEXT[4]:
            return actual
        require(l == 4 and cohort == 1, "unmatched branch")
        rows = []
        for a, (weight, old) in zip(actual, self.frozen[f"{w}/{s}"], strict=True):
            require(abs(a["weight"] - weight) < 1e-12, "mismatched mass")
            cards = []
            for former, latest in zip(old, a["profiles"], strict=True):
                require(
                    all(
                        encode(former.get(f)) == encode(latest.get(f))
                        for f in (
                            "gear",
                            "stat",
                            "speed",
                            "hp",
                            "slots",
                            "skills",
                            "save",
                        )
                    ),
                    "different role",
                )
                body = dict(latest)
                chosen = (
                    FIELDS
                    if self.arm == "books"
                    else ("publication", "flags")
                    if self.arm == "rules"
                    else (set(former) | set(latest))
                )
                for f in chosen:
                    if f in former:
                        body[f] = former[f]
                    else:
                        body.pop(f, None)
                cards.append(body)
            rows.append(
                dict(a, profiles=cards, profile_keys=[digest(c) for c in cards])
            )
        return rows


def run(home, before, after, out):
    a = read(before, 4, 4)
    b = read(after, 4, 4)

    def compare(x, y):
        return [
            sum(
                i["coordinate"][0] == kind
                and i["seats"]["candidate"]["mean"] != j["seats"]["candidate"]["mean"]
                for i, j in zip(x["observations"], y["observations"], strict=True)
            )
            for kind in ("day", "field")
        ]

    data = {"level": 4, "rankEligible": False, "actual": compare(a, b), "cross": []}
    with join_index(), Cross(home / "cross") as c:
        c.frozen = json.loads((home / "book.json").read_bytes())
        for arm in ("books", "rules", "whole"):
            c.arm = arm
            tick = time.perf_counter()
            raw = cold.measure(c.workspace, NEXT[4], 4, context=c)
            data["cross"].append(
                {
                    "restore": arm,
                    "seconds": time.perf_counter() - tick,
                    "proof": digest(raw["observations"]),
                    "vsOld": compare(raw, a),
                    "vsNew": compare(raw, b),
                }
            )
    out.write_bytes(encode(data))
    print(data)


if __name__ == "__main__":
    if sys.argv[1] == "export":
        snapshot(Path(sys.argv[2]))
    else:
        run(*map(Path, sys.argv[1:]))
