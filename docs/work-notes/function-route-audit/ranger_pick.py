"""Sensitivity of the unassigned Ranger skill. Never mutate the character or the release."""

from __future__ import annotations
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import argparse, gzip, json, sys, tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from strength.function import named_profiles as np, named_loadout as nl, named_control as nc
from strength.function.named_scenes import request, program_for
from strength.function.named_results import ManuscriptReader
from strength.function.core import sha, packed
from strength.function.replay import execute
from strength.storage import atomic_bytes
from strength.release import hydrate

KEY = "build:战士 ／ 游侠：远程武器专家"
EDITION = "v2.41.4-strength-7d59715616171aff"
SKILLS = ("Athletics", "Insight", "Nature", "Animal Handling")
# Day.move falls back to Athletics. 2C uses Insight to select the character
# making the memory save. Take both pressure windows and the full day.
DAYS = {"Athletics": {5, 8, 11, 13, 16, 18, 19}, "Insight": {7, 16, 19}}
DUTIES = {
    "Athletics": {(8, 0), (10, 0), (14, 1), (16, 0), (16, 1)},
    "Insight": {(8, 1), (12, 0), (13, 0)},
    "Nature": {(15, 1)},
}


def base():
    return hydrate(
        patterns=(
            "function.sqlite3",
            "function-current.sqlite3",
            "function-l??.sqlite3",
            "function-builds.sqlite3",
            "damage-build-cards.sqlite3",
            "build-score-basis.sqlite3",
            "build-roster.sqlite3",
        ),
        version=EDITION,
    )


def toggled(source, skill):
    v = nl.literary(source, ranger_skill=None)
    if skill:
        assert source["levels"].get("Ranger", 0) > 0 and skill not in v["trained"]
        v["trained"] = sorted(v["trained"] + [skill])
        if skill in nl.SKILLS:
            v["skills"][skill] += source["proficiency"]
    return v


def options(lab):
    if lab[0] == "day":
        return [k for k, v in DAYS.items() if lab[1] in v]
    return [k for k, v in DUTIES.items() if lab[1:3] in v]


def controlled(path, store, lv, skill):
    old_addr = nc.addr
    original = np.literary
    with tempfile.TemporaryDirectory() as tmp:
        try:
            nc.addr = lambda *args: Path(tmp) / "isolated.gz"
            np.literary = lambda card: toggled(card, skill)
            nc.measure(path, KEY, "default", lv)
            return json.loads(gzip.decompress(nc.addr().with_suffix(".controlled.gz").read_bytes()))
        finally:
            nc.addr = old_addr
            np.literary = original


def one(pair):
    path, lv = pair
    with ManuscriptReader(path, KEY, "default") as store:
        original = np.literary
        try:
            np.literary = lambda card: nl.literary(card, ranger_skill=None)
            source, spec, labels = request(store, KEY, "default", lv, 512)
        finally:
            np.literary = original
        ds, fs, ct = store._data(1, store.alias, lv, "standard", 0)
        orig = np.literary
        try:
            for skill in SKILLS:
                np.literary = lambda card: toggled(card, skill)
                hero = np.raw(source, spec["world"])
                i = len(spec["profiles"])
                spec["profiles"].append(hero)
                spec["identities"][skill] = KEY
                spec["families"][skill] = [[[[[i], 1.0]] for _ in range(4)] for _ in range(4)]
        finally:
            np.literary = orig
        chosen = [
            (lab, dict(job, seats=["candidate", *options(lab)]))
            for lab, job in zip(labels, spec["jobs"], strict=True)
            if options(lab)
        ]
        spec["jobs"] = [job for _, job in chosen]
        result = execute(store, (program_for(source), spec))
        out = {k: {"day": [], "field": [], "control": []} for k in SKILLS}
        for (lab, job), row in zip(chosen, result, strict=True):
            party = row["seats"]
            b = party["candidate"]["mean"][0]
            kind, *parts = lab
            old = ds[tuple(parts)]["success"] if kind == "day" else fs[tuple(parts[:-1])]["ab"[parts[-1]]]
            if abs(old - b) > 1e-8:
                raise ValueError(("scene baseline", lv, lab, old, b))
            for skill in options(lab):
                after = party[skill]["mean"][0]
                if abs(after - b) > 1e-10:
                    out[skill][kind].append([*parts, b, after])
        panels = controlled(path, store, lv, None)
        for key in ("panel", "ward", "civil", "alarm", "joint"):
            if panels[key] != ct[key]:
                raise ValueError(("control baseline", lv, key))
        for sk in SKILLS:
            q = controlled(path, store, lv, sk)
            for key in ("ward", "civil", "alarm", "joint"):
                if q[key] != ct[key]:
                    raise ValueError(("unanticipated auxiliary impact", sk, lv, key))
            for i, (old, new) in enumerate(zip(ct["panel"], q["panel"], strict=True)):
                for j, (x, y) in enumerate(zip(old, new, strict=True)):
                    if abs(x - y) > 1e-10:
                        out[sk]["control"].append([i, j, x, y])
        return dict(level=lv, base_checks=len(chosen), base_control=44, skills=out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--quick", action="store_true")
    a = parser.parse_args()
    p = base()
    rows = []
    with ProcessPoolExecutor(a.workers) as pool:
        for r in pool.map(one, [(p, l) for l in ([6, 14, 18] if a.quick else range(6, 21))]):
            print(
                r["level"],
                r["base_checks"],
                {k: sum(map(len, v.values())) for k, v in r["skills"].items()},
                flush=True,
            )
            rows.append(r)
    if not a.quick:
        atomic_bytes(
            HERE / "ranger_pick.json.gz",
            gzip.compress(
                packed(dict(edition=EDITION, identity=KEY, source=sha(Path(__file__)), rows=rows)).encode(),
                mtime=0,
            ),
        )


if __name__ == "__main__":
    main()
