"""Shadow the four UA printings and one mapped path. No rating is issued.
Compare an independent run of the acquired inputs with an incremental run.
"""

from __future__ import annotations

import gzip
import json
import shutil
import sys
import time
from collections import Counter
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

import locate
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT
from ua_replay import OLD

from strength.function import cold

NEXT = (
    "Barbarian/Path of Irradiance",
    "Cleric/Freedom Domain",
    "Druid/Circle of Spores",
    "Wizard/Imaskarcanist",
    "Wizard/Theurgy/Freedom Domain",
)
NEXT = tuple(k + "/" + locate.TARGET for k in NEXT)
TERMS = {0: 6, 1: 6, 4: 10}


def grant(key, lv, card):
    # Only these two continuous, numerical effects are representable here.
    # The old barbarian also had expertise, on top of existing training.
    if key == OLD[0] and lv >= 6:
        base = card["stat"][4]
        pb = card["pb"]
        skills = list(card["skills"])
        require(
            skills[5] in (base, base + pb, base + 2 * pb),
            "unresolved perception bonuses",
        )
        skills[5] = base + 2 * pb
        return dict(
            card,
            skills=skills,
            trained=list(dict.fromkeys([*card["trained"], "Perception"])),
        )
    if key in (OLD[1], NEXT[1], OLD[4], NEXT[4]) and lv >= (
        10 if "/Theurgy/" in key else 6
    ):
        base = card["stat"][1]
        pb = card["pb"]
        saves = list(card["save"])
        equipment = sum(item in card["gear"] for item in ("cloak", "ring"))
        require(
            saves[0] - card["stat"][0] == equipment
            and saves[1] in (base + equipment, base + equipment + pb),
            "unresolved save bonuses",
        )
        # An existing trained save would require a separate replacement choice.
        require(saves[1] == base + equipment, "resolve replacement saving throw")
        saves[1] += pb
        return dict(card, save=saves)
    return card


class Project(cold.Cold):
    def prepared(self, k, l, w, s, *, cohort):
        items = super().prepared(k, l, w, s, cohort=cohort)
        if k not in OLD + NEXT:
            return items
        upgraded = []
        for row in items:
            data = [grant(k, l, c) for c in row["profiles"]]
            upgraded.append(
                dict(row, profiles=data, profile_keys=[digest(x) for x in data])
            )
        return upgraded


def join_index():
    _links, names, rows, _elapsed = locate.identify()
    require(set(names) == set(NEXT), "revalidate subjects")
    return patch.object(locate.rebuild_inputs, "seed", lambda: rows)


def read(root, i, lv):
    return json.loads(
        gzip.decompress((root / f"{i}-{(lv - 1) % 3}" / f"{lv}.gz").read_bytes())
    )


def work(home, mode, ix, part):
    new = mode != "correct"
    with join_index() if new else nullcontext(), Project(home) as c:
        rows = []
        for lv in range(part + 1, 21, 3):
            if mode == "increment" and lv < 3:
                continue
            if mode == "correct" and lv < TERMS[ix]:
                continue
            start = time.perf_counter()
            key = (NEXT if new else OLD)[ix]
            z = cold.measure(home, key, lv, context=c)
            n = time.perf_counter()
            (home / f"{lv}.gz").write_bytes(gzip.compress(encode(z), 1, mtime=0))
            rows.append([lv, n - start, time.perf_counter() - n])
        print(json.dumps(rows))


def launch(root, mode):
    require(mode in ("correct", "increment", "clean"), "mode")
    if mode != "correct":
        require(
            ROOT.is_relative_to("/tmp"),
            "revision candidates must only use an independent checkout",
        )
    require(
        root.resolve().is_relative_to("/tmp")
        and shutil.disk_usage(root.parent).free > 14 << 30
        and shutil.disk_usage(Path.home()).free > 317 << 30,
        "external workspace",
    )
    start = time.perf_counter()
    root.mkdir()
    jobs = []
    for ix in TERMS if mode == "correct" else range(len(OLD)):
        for part in range(3):
            k = f"{ix}-{part}"
            jobs.append(
                Job(
                    k,
                    [
                        sys.executable,
                        "-B",
                        str(Path(__file__).resolve()),
                        "worker",
                        str(root / k),
                        mode,
                        str(ix),
                        str(part),
                    ],
                    timeout=1500,
                )
            )
    rows = []
    for r in run_jobs(jobs, len(jobs)):
        require(
            not r.error and not r.timed_out and not r.exitcode,
            (r.key, r.stderr.decode(errors="replace")[-620:]),
        )
        rows.append([r.key, r.elapsed, json.loads(r.stdout)])
    result = {
        "scope": mode,
        "workers": len(jobs),
        "seconds": time.perf_counter() - start,
        "rankEligible": False,
        "timing": rows,
    }
    (root / "timing.json").write_bytes(encode(result))
    print(mode, result["seconds"], len(rows), flush=True)


def verify(before, patched, new, clean, dest):
    start = time.perf_counter()
    summary = []

    def cells(a):
        require(
            a["complete"] and a["environment"] == "standard", "incomplete observations"
        )
        obs = a["observations"]
        require(
            len(obs) == 112
            and all(r["samples"] == 512 and r["screen"] == 48 for r in obs),
            "changed publication budget",
        )
        return obs

    for i in range(len(OLD)):
        for lv in range(1, 21):
            a = read(before, i, lv)
            b = read(patched, i, lv) if i in TERMS and lv >= TERMS[i] else a
            c = read(new, i, lv) if lv >= 3 else b
            d = read(clean, i, lv)
            require(
                a["identity"] == b["identity"] == OLD[i]
                and d["identity"] == NEXT[i]
                and c["identity"] == (NEXT[i] if lv >= 3 else OLD[i]),
                "wrong identity",
            )
            require(
                cells(c) == cells(d),
                "incremental observations differ from independent execution",
            )

            def changes(x, y):
                delta = Counter()
                for p, q in zip(cells(x), cells(y), strict=True):
                    require(
                        all(
                            p[k] == q[k]
                            for k in (
                                "coordinate",
                                "seed",
                                "train",
                                "screen",
                                "samples",
                            )
                        ),
                        "different comparison",
                    )
                    kind = p["coordinate"][0]
                    if (
                        p["seats"]["candidate"]["policy_by_funded_body"]
                        != q["seats"]["candidate"]["policy_by_funded_body"]
                    ):
                        delta["policy"] += 1
                    if (
                        p["seats"]["candidate"]["mean"]
                        != q["seats"]["candidate"]["mean"]
                    ):
                        delta[kind] += 1
                    require(
                        {k: v for k, v in p["seats"].items() if k != "candidate"}
                        == {k: v for k, v in q["seats"].items() if k != "candidate"},
                        "other seat changed",
                    )
                return dict(delta)

            summary.append(
                {
                    "subject": i,
                    "level": lv,
                    "repair": changes(a, b),
                    "revision": changes(b, c),
                    "reuse": lv < 3,
                    "proof": digest(c["observations"]),
                }
            )
    result = {
        "rankEligible": False,
        "actors": NEXT,
        "records": summary,
        "batches": [
            json.loads((p / "timing.json").read_bytes()) for p in (patched, new, clean)
        ],
        "verify": time.perf_counter() - start,
    }
    dest.write_bytes(encode(result))
    for i, k in enumerate(NEXT):
        print(
            k,
            *(
                dict(
                    sum(
                        (Counter(v[t]) for v in summary if v["subject"] == i), Counter()
                    )
                )
                for t in ("repair", "revision")
            ),
        )


if __name__ == "__main__":
    kind = sys.argv[1]
    if kind == "worker":
        work(Path(sys.argv[2]), sys.argv[3], int(sys.argv[4]), int(sys.argv[5]))
    elif kind == "verify":
        verify(*map(Path, sys.argv[2:]))
    else:
        launch(Path(sys.argv[2]), kind)
