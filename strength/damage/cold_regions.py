"""Paired generic and local damage windows from printed actors, no previous bridge or engine folder."""

from __future__ import annotations

import argparse
from collections import defaultdict
import gzip, hashlib, json, os, subprocess
from pathlib import Path
from ..function.core import PUB, CORE, REF, LINKED, packed, sha
from ..function.cold_context import Cold, SELECT
from ..function.source_world import definition, compressed
from ..function.source_programs import compile_program
from ..storage import atomic_bytes, write_json


def roster(plan):
    cells = defaultdict(set)
    for key, shelf, lv, cls, kind, zone, weight in plan["shelves"]:
        if weight and zone != "standard":
            name = key + {"same": "", "related": LINKED, "selective": SELECT}[shelf]
            cells[lv, zone].update((name, REF, *CORE))
    for lv, zone, name in plan.get("regional_comparators", ()):
        cells[lv, zone].update((name, REF, *CORE))
    return cells


def cards(c, lv, keys):
    profiles = []
    index = {}
    families = {}
    for key in sorted(keys):
        family = []
        for win in range(4):
            # These eight opportunities all use the baseline equipment branch.
            draws = []
            for row in c.prepared(key, lv, win, 0, cohort=1):
                ids = []
                for raw in row["profiles"]:
                    value = packed(raw)
                    if value not in index:
                        index[value] = len(profiles)
                        profiles.append(raw)
                    ids.append(index[value])
                draws.append([ids, row["weight"]])
            family.append([draws])
        families[key] = family
    return {"production": dict(lv=lv, profiles=profiles, families=families)}


def runner():
    script = (PUB / "setting_damage.mjs").read_text("utf8")
    root = "const tmp=path.resolve(here,'../../../tmp/published-coverage');"
    # parity_settings removed this second instance when beginTurn started paying it.
    sunlight = """     if(index<4&&state.directSunlight&&d.party[index].p.cls==='Kindred'&&!d.party[index].dead){
        const actor=d.party[index];actor.hit(5,d.rd[index]);
     }"""
    if script.count(root) != 1 or script.count(sunlight) != 1:
        raise ValueError("Regional clock definition changed")
    return script.replace(root, "const tmp=path.resolve(here,'..');").replace(sunlight, "")


RECIPE = Path(__file__).resolve().parents[1] / "function/model/region-editions.json"


def program(label):
    """Rebuild the regional JS revision from source edits only, never a saved rollout."""
    data = compile_program(label).copy()
    data["runner.mjs"] = runner().encode()
    for name, entry in json.loads(RECIPE.read_bytes())[label].items():
        text = data[name].decode("utf8").replace("\r\n", "\n")
        if hashlib.sha256(text.encode()).hexdigest() != entry["source"]:
            raise ValueError(("Regional JS base changed", label, name))
        lines = text.splitlines(True)
        for i, j, replacement in reversed(entry["edits"]):
            lines[i:j] = replacement
        data[name] = "".join(lines).encode()
        if hashlib.sha256(data[name]).hexdigest() != entry["target"]:
            raise ValueError(("Regional JS revision mismatch", label, name))
    return data


def needs_residual(lv, k):
    return (
        lv >= 5 and k.startswith(("Tamer/", "base:Tamer/")) and k.endswith("/HelianasGuidetoMonsterHunting")
    ) or (lv >= 7 and k == "Blood Hunter/Order of the Mutant/BH2022")


def run(plan, output, part=0, parts=1):
    from ..function.rebuild import validate_plan

    if not 0 <= part < parts:
        raise ValueError("invalid worker")
    plan = validate_plan(plan)
    targets = roster(plan)
    selected = {k: v for k, v in targets.items() if (k[0] - 1) % parts == part}
    root = Path(output).resolve() / f"part-{part}-of-{parts}"
    if not selected:
        return {}
    by_model = defaultdict(dict)
    for (lv, area), keys in selected.items():
        for k in keys:
            label = "residual" if needs_residual(lv, k) else "standard"
            if k == "Apothecary/Pathogenist/GuideDrakkenheim" and lv >= 15:
                label = "specialist"
            by_model[label].setdefault((lv, area), {REF, "Bard"}).add(k)
    return {label: roll(plan, root / label, subset, label) for label, subset in sorted(by_model.items())}


def verify(plan, output):
    """Require exactly one pair of physical windows for each declared seat."""
    from math import isfinite

    expected = {
        (k, lv, area, i) for (lv, area), seats in roster(plan).items() for k in seats for i in range(8)
    }
    total = len(expected)
    for receipt in sorted(Path(output).glob("part-*-of-*/*/receipt.json")):
        note = json.loads(receipt.read_bytes())
        if (
            note["plan"] != plan["plan_id"]
            or note["samples"] != 128
            or note["seeds"] != [301150119, 883581013]
        ):
            raise ValueError(("Different regional plan", receipt))
        site = receipt.parent / "setting-damage"
        for lv, claim in note["levels"].items():
            bridge = site / f"bridge-{lv}.json.gz"
            actual = site / "samples" / f"level-{lv}.json.gz"
            actors = site / f"cards-{lv}.json.gz"
            if any(
                sha(q) != claim[k]
                for k, q in (("samples", actual), ("cards", actors), ("observations", bridge))
            ):
                raise ValueError(("Regional inputs or observations changed", site, lv))
            values = json.loads(gzip.decompress(bridge.read_bytes()))
            if len(values) != claim["pairs"]:
                raise ValueError(("Window count", lv))
            for who, l, area, i, *v in values:
                if str(l) != lv or len(v) != 8 or not all(map(isfinite, v)):
                    raise ValueError(("Bad regional result", who, l, area, i))
                expected.remove((who, l, area, i))
                if any(abs(v[j + 2] - v[j] - (v[j + 4] + v[j + 6]) / 2) > 1e-8 for j in (0, 1)):
                    raise ValueError(("Unmatched local and generic observations", who, l, area, i))
    if expected:
        raise ValueError(("Missing regional pairs", len(expected), sorted(expected)[:3]))
    return total


def roll(plan, root, selected, label):
    site = root / "setting-damage"
    if not selected:
        return {}
    os.environ["DND5R_SOURCE_ONLY_ROSTER"] = "1"
    with Cold(root / "actors", publisher=True) as c:
        from setting_damage import design, SEEDS
        from setting_damage_targets import mobility

        world = definition(1)
        panels = design(world, selected)
        mobility(panels)
        atomic_bytes(root / "production/world.json.gz", compressed(1))
        write_json(site / "panels.json", panels)
        write_json(
            site / "roster.json",
            {
                f"{l}/{area}": {k: ["参照" if k in (*CORE, REF) else "受评"] for k in sorted(v)}
                for (l, area), v in selected.items()
            },
        )
        js = site / "runner.mjs"
        scripts = program(label)
        atomic_bytes(js, scripts.pop("runner.mjs"))
        for name, body in scripts.items():
            atomic_bytes(site / "runtime" / name, body)
        (site / "samples").mkdir(parents=True, exist_ok=True)
        receipts = {}
        for lv in sorted({lv for lv, _ in selected}):
            keys = set().union(*(v for (l, _), v in selected.items() if l == lv))
            actor_file = site / f"cards-{lv}.json.gz"
            atomic_bytes(actor_file, gzip.compress(packed(cards(c, lv, keys)).encode(), mtime=0))
            command = ["node", str(js), str(lv), "128", *map(str, SEEDS)]
            subprocess.run(command, env={**os.environ, "DND5R_BARBS": "on"}, check=True)
            samples = site / "samples" / f"level-{lv}.json.gz"
            actual = json.loads(gzip.decompress(samples.read_bytes()))
            if set(actual["regions"]) != {z for l, z in selected if l == lv}:
                raise ValueError(lv)
            payments = []
            for area, people in actual["regions"].items():
                if set(people) != selected[lv, area]:
                    raise ValueError((lv, area))
                for key, windows in people.items():
                    if label != "standard" and key in (REF, "Bard"):
                        continue
                    if len(windows) != 8:
                        raise ValueError((lv, area, key))
                    for i, window in enumerate(windows):

                        def pp(rep, mode, shell):
                            a, b = window[rep][mode][shell], people[REF][i][rep][mode][shell]
                            if abs(a[6] - sum(a[1:5])) > 1e-6:
                                raise ValueError("damage attribution")
                            return 100 * (a[0] - b[0])

                        means = [(pp(0, m, s) + pp(1, m, s)) / 2 for m in (0, 1) for s in (0, 1)]
                        paired = [pp(r, 1, s) - pp(r, 0, s) for r in (0, 1) for s in (0, 1)]
                        payments.append([key, lv, area, i, *means, *paired])
            out = site / f"bridge-{lv}.json.gz"
            atomic_bytes(out, gzip.compress(packed(payments).encode(), mtime=0))
            receipts[lv] = dict(
                samples=sha(samples), observations=sha(out), pairs=len(payments), cards=sha(actor_file)
            )
        write_json(
            root / "receipt.json", dict(plan=plan["plan_id"], levels=receipts, seeds=SEEDS, samples=128)
        )
        return receipts


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--part", type=int, default=0)
    p.add_argument("--parts", type=int, default=1)
    print(run(**vars(p.parse_args())))
