"""Test an alternative order for the same early cleric plans. No post-hoc selection."""

import sys
from pathlib import Path

import batch
import contrasts
import observations as obs
import play

from strength.adventure.chain_catalog import require
from strength.adventure.grid_policy import choose
from strength.adventure.validation import encode


def collect(cache, root):
    requests = play.read(cache / "catalog.json")
    branches = {"square": {}, "alternating": {}}
    samples = []
    c = (0, 1, 0, 0)
    for i in range(96, 192):
        z = play.data(batch.file(root / "earlier", i, c))
        r = obs.measure(z, i, c, "2A", "brief", requests)
        mode = requests[i]["request"]["mode"]
        row = z["value"]["record"]
        area = contrasts.check_cast(row, c, False)
        branches[mode][i % 48] = area
        old = play.data(batch.file(root / "controls/fire", i, c))["value"]["record"]
        spells = [
            (at, name, n)
            for at, _, paid in old["paid"]
            for who, name, n in paid
            if n and who == "cleric"
        ]
        down = [v[0] for v in old["down"] if v[1] == "cleric"]
        r.append([area[1], spells, down])
        samples.append(r)
    stamp = choose(branches, contrasts.validate_fire)
    require(not stamp["quarantined"], "repeat under the usable ruler")
    (root / "priority.json").write_bytes(encode(samples))


def compare(trial, prior):
    earlier = {i: r for r in trial for i in (r[0],)}
    original = {r[0]: r for r in prior if r[1] == [0, 1, 0, 0]}
    require(
        len(trial) == 96 and set(earlier) == set(original) == set(range(96, 192)),
        "missing priority trial",
    )
    result = []
    for k in sorted(earlier):
        a, b = original[k], earlier[k]
        price, paid, down = b[-1]
        require(a[1] == b[1] and b[6][2] <= 1, "mixed hand")
        result.append(
            {
                "slot": k,
                "prior": a[-1][2],
                "changed": price[2],
                "earlyAid": int(bool(paid) and paid[0][1] == "Aid"),
                "words": sum(name == "Healing Word" for _, name, _ in paid),
                "knockedOut": int(bool(down)),
                "departures": int(a[5][:4] != b[5][:4] or a[5][7:9] != b[5][7:9]),
                "deaths": b[5][6] - a[5][6],
                "rankEligible": False,
            }
        )
    return result


if __name__ == "__main__":
    collect(*map(Path, sys.argv[1:]))
