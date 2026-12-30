"""Read current day denominators, physical receipts and outstanding coverage without writing scores."""

import json
import subprocess
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from functools import lru_cache
from itertools import combinations
from pathlib import Path
from types import MappingProxyType

from strength.adventure import current_bank as bank
from strength.adventure import fire_receipt as safety
from strength.adventure import response_value as archive
from strength.adventure import volunteer_balance as second
from strength.adventure import volunteer_outcomes as exits
from strength.adventure import wagon_report as wagon
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.portfolio_scan import roster
from strength.adventure.validation import verify_bundle
from strength.build_scope import admitted
from strength.contracts import GROUP_WEIGHTS

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/review-scope-20261225"
BINDINGS = {
    "1A": (
        "1edfa98c488fd3d0e3b42dfc571d19c0c45529f88fd816f7d99c9f758f91b9db",
        "adventure/card_contracts.mjs",
        "5d1be38135edcff9ccc189027dc752b32dbaf8bbac7d55aa6f2888092f07f016",
    ),
    "2D": (
        "1196f5f032830c22eac6a004eac4dff529cdc0f1db9150e200ebb57f0d545281",
        "card_contracts.mjs",
        "f00f66cd217aba5bb682d1b361a45b61faaf2eb4403766fab183d5d361d86680",
    ),
}


def query(source, *params):
    return json.loads(
        subprocess.check_output(
            ["node", "--input-type=module", "-e", source, *params], cwd=HERE, timeout=25
        )
    )


def compare(wagon_dir, cove_dir):
    for (key, (program, suffix, stamp)), folder in zip(
        BINDINGS.items(), (wagon_dir, cove_dir), strict=True
    ):
        require(
            folder.name == program and sha((folder / suffix).read_bytes()) == stamp,
            "wrong native",
        )
        verify_bundle(folder, program)
        # Check the historical content address first. The new live edition is
        # derived from those exact bytes in temporary storage outside the checkout.
        if key == "2D":
            from tempfile import TemporaryDirectory

            with TemporaryDirectory(prefix="5r-cove-proof-") as temp:
                updated = safety.build(folder, Path(temp))
                same_contract(updated / suffix, key)
        else:
            same_contract(folder / suffix, key)
    return True


def same_contract(path, key):
    require(
        query(
            """import {reviewGoal} from './review_goals.mjs';
            import {pathToFileURL} from 'node:url';import {isDeepStrictEqual} from 'node:util';
            const x=await import(pathToFileURL(process.argv[1])), id=process.argv[2];
            console.log(JSON.stringify(isDeepStrictEqual(x.cardContract(id),reviewGoal(id).monitor)));""",
            str(path.resolve()),
            key,
        ),
        "native condition differs",
    )


@lru_cache(None)
def shapes():
    rows = query("""import {domains} from './review_goals.mjs';
        console.log(JSON.stringify(domains()));""")
    targets = json.loads((HERE / "passage_targets.json").read_bytes())
    found = {}
    for r in rows:
        day = r["id"]
        key = day if r["level"] is None else f"{day}.{r['level']}"
        require(key not in found and (HERE / r["source"]).is_file(), "unknown selector")
        frame = {}
        for k, weight, n in r["parts"]:
            require(
                weight == targets[key][k][:2] and type(n) is int and n > 0,
                "wrong weight",
            )
            for index in range(n):
                part = k if n == 1 else f"{k}/{index + 1}"
                require(part not in frame, "duplicate target")
                frame[part] = F(*weight) / (100 * n)
        require(
            sum(frame.values()) == 1
            and set(targets[key]) == {p[0] for p in r["parts"]},
            "missing target",
        )
        if day != "1A":
            require(
                frame == archive.weights(day, r["level"] or 1), "unexpected denominator"
            )
        found[key] = (r, MappingProxyType(frame))
    require(
        found.keys() == targets.keys()
        and len(found) == 23
        and found["1A"][1] == {"cargo": F(3, 4), "guide": F(1, 4)},
        "unexpected layouts",
    )
    return MappingProxyType(found)


def weights(day, level):
    require(
        type(level) is int
        and 1 <= level <= 20
        and isinstance(day, str)
        and len(day) == 2,
        "invalid day",
    )
    key = day if day != "4E" else f"{day}.{level}"
    require(key in shapes(), "unknown day or level")
    return shapes()[key][1]


def confirmed_bounds(day, level, verdicts):
    parts = weights(day, level)
    require(
        type(verdicts) is dict
        and parts.keys() == verdicts.keys()
        and all(x is None or type(x) is bool for x in verdicts.values()),
        "need separate terminal outcomes",
    )
    return tuple(
        sum(
            (parts[k] for k, x in verdicts.items() if x is True or x is None and allow),
            F(),
        )
        for allow in (False, True)
    )


def check_road():
    proof = json.loads((wagon.PUBLIC / "proof.json").read_bytes())
    records = {}
    for filename, n, h in proof["files"]:
        if filename not in ("entries.csv.gz", "paired.csv"):
            continue
        f = wagon.PUBLIC / filename
        require(sha(f.read_bytes()) == h, "changed 1A trial")
        records[filename] = data(f)
        require(len(records[filename]) == n, "missing delivery")
    groups = defaultdict(dict)
    for r in records["entries.csv.gz"]:
        if r["arm"] == "two":
            continue
        require(
            r["source"] != "two"
            and bool(r["atShop"]) == bool(int(r["cargo"]))
            and bool(r["atHome"]) == bool(int(r["escort"])),
            "no witness",
        )

        def state(done, unknown, row=r):
            value, undecided = int(row[done]), int(row[unknown])
            require(
                value in (0, 1) and undecided in (0, 1) and not (value and undecided),
                "not a final finding",
            )
            return None if undecided else bool(value)

        bounds = confirmed_bounds(
            "1A",
            int(r["level"]),
            {"cargo": state("cargo", "cargoUnknown"), "guide": state("escort", "open")},
        )
        a, b = bounds
        require(
            4 * a == int(r["total"]) and 4 * (b - a) == int(r["uncertain"]),
            "one cart scored twice",
        )
        p = groups[r["grid"], r["level"], r["arm"], r["side"]]
        require(r["seed"] not in p, "duplicate 1A")
        p[r["seed"]] = bounds
    out = []
    for row in records["paired.csv"]:
        if row["part"] != "all" or row["arm"] == "two":
            continue
        grid, level, arm = [row[x] for x in ("grid", "level", "arm")]
        own, ref = [groups.pop((grid, level, arm, s)) for s in wagon.trial.SIDES]
        require(own.keys() == ref.keys() and len(own) == int(row["n"]), "not paired")
        low = sum(own[i][0] - ref[i][1] for i in own)
        high = sum(own[i][1] - ref[i][0] for i in own)
        require(
            4 * low == int(row["low"]) and 4 * high == int(row["high"]),
            "unpaired uncertainty",
        )
        out.append(
            {
                "grid": grid,
                "level": level,
                "condition": arm,
                "n": len(own),
                "lower": str(low / len(own)),
                "upper": str(high / len(own)),
            }
        )
    require(not groups and len(out) == 52, "missing road conditions")
    return out


def schedules():
    accepted = roster()
    fixed = tuple(admitted())
    case_rows = []
    domain = []
    for key, (row, parts) in shapes().items():
        for k, cost, n in row["parts"]:
            domain.append(
                {
                    "day": key,
                    "part": k,
                    "weight": str(F(*cost) / 100),
                    "receipts": n,
                    "source": row["source"],
                    "separate": int(row["independent"]),
                }
            )
    for stage in (1, 2, 3, 4):
        plan = bank.plan(stage)
        units = plan.allocation()
        for choice in plan.cases:
            level = choice.level
            kinds = Counter(
                role for _, (role, high) in accepted.items() if high >= level
            )
            key = choice.key
            if choice.status == "reference":
                weights(key, level)
            case_rows.append(
                {
                    "tier": stage,
                    "level": level,
                    "key": key,
                    "source": choice.book,
                    "kind": choice.status,
                    "assigned": str(units[level, key]),
                    "base": kinds["base"],
                    "subclass": kinds["subclass"],
                    "fixed": len(fixed),
                    "total": kinds.total() + len(fixed),
                    "thisStudy": 40
                    if level == 13 and key in ("pyarados", "colossus")
                    else 0,
                    "rankEligible": 0,
                }
            )
    require(
        len(domain) == 55 and len(case_rows) == 53 and len({k for k, _ in fixed}) == 9,
        "review day bank",
    )
    return domain, case_rows


def joined():
    # Only the two L13 slots. Never a new career ranking or group calibration.
    table = exits.scenarios(second.SITE)
    a = bank.plan(3).allocation()
    require(a[13, "pyarados"] == a[13, "colossus"] == F(1, 12), "different focus")
    out = []
    for wave in ("range", "confirmation"):
        for g in exits.GRIDS:
            x, y = (table[wave, "all", g, d] for d in ("station", "colossus"))
            for road, holder in (
                (0, 0),
                (10, 0),
                (25, 0),
                (50, 0),
                (0, 25),
                (25, 25),
                (0, 100),
            ):

                def period(i, town, exit_, x=x, y=y):
                    return exits.mixed(x[i], "station", town) + exits.mixed(
                        y[i], "colossus", exit_
                    )

                values = [period(i, road, holder) for i in range(41)]
                before = [period(i, 0, 0) for i in range(41)]
                q = sum(
                    (before[i] - before[j]) * (values[i] - values[j]) < 0
                    for i, j in combinations(range(1, 41), 2)
                )
                emit = {
                    "grid": g,
                    "wave": wave,
                    "rescue": road,
                    "acquisition": holder,
                    "flips": q,
                }
                for i in (4, 16, 24, 38):
                    emit["both" + str(i)] = str(
                        F(values[i] - values[0], 3 * 572)
                        * a[13, "pyarados"]
                        * F(str(GROUP_WEIGHTS["days"]))
                    )
                out.append(emit)
    return out


def tables():
    domains, case_rows = schedules()
    return {
        "objectives": domains,
        "bank": case_rows,
        "receipts": check_road(),
        "paired": joined(),
    }


def publish(out=None):
    fresh = tables()
    if out is not None:
        require(
            not out.resolve().is_relative_to(ROOT.resolve()) and not out.exists(),
            "external data only",
        )
        out.mkdir()
        for name, rows in fresh.items():
            save(out, name, rows)
    else:
        for name, rows in fresh.items():
            require(
                data(PUBLIC / (name + ".csv"))
                == [{k: str(v) for k, v in row.items()} for row in rows],
                "stale " + name,
            )
    return {n: len(v) for n, v in fresh.items()}


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "--compare":
        print(compare(*map(Path, args[1:])))
    else:
        print(publish(*map(Path, args)))
