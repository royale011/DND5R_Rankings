"""Rebuild expansion sheets while retaining the signed daily decks and paid comparison characters."""
import argparse
import re
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from pathlib import Path

from library import CORE, TMP, catalogue, write_bytes
from prepare import prepare_level, readzip, writezip
from casting_book import base_subject
from book_parents import register
from physiology import monsters
from task_permissions import action_permissions
from barbs_profiles import normalize_profile


WORK = TMP / "parity"
GROUPS = ("production", "shelves")
LINKED = " [关联出版物]"


@cache
def subjects(group):
    if group == "shelves":
        register()
    return catalogue()[0]


def rebuild_keys(lv, group, family):
    records = subjects(group)
    return sorted({name.removesuffix(LINKED) for name in family
                   if (record := records.get(name.removesuffix(LINKED))) and record.cls not in CORE
                   and record.limit >= lv})


@cache
def hit_dice(cls, level, template):
    if cls == "Ref":
        return 8, level
    if template:
        formula = monsters()[template]["hp"]["formula"]
        match = re.match(r"(\d+)d(\d+)", formula)
        if not match:
            raise ValueError(("sidekick starting Hit Dice", template, formula))
        return int(match[2]), int(match[1]) + level - 1
    dice = base_subject(cls).obj["hd"]
    return dice["faces"], dice["number"] * level


def annotate_profile(raw, win):
    """Pure normalization shared by old/new barbs modes and both comparison teams."""
    participant = raw.copy()
    participant["taskPermissions"] = action_permissions(participant, win)
    chassis = raw.get("publication", {}).get("chassis", {})
    faces, dice = hit_dice(raw["cls"], raw["level"], chassis.get("template", ""))
    participant.update(hitDieFaces=faces, hitDieCount=dice)
    return participant


def assemble(old, new, keys):
    chosen = set(keys)
    profiles, positions, families = [], {}, {}
    for k, previous in old["families"].items():
        use = k.removesuffix(LINKED) in chosen
        doc = new if use else old
        family = doc["families"][k] if use else previous
        windows = []
        for win, stocks in enumerate(family):
            offers = []
            for draw in stocks:
                alternatives = []
                if abs(sum(share for _, share in draw) - 1) > 1e-8:
                    raise ValueError(("career mass", k, old["lv"], win))
                for indices, share in draw:
                    selected = []
                    for n in indices:
                        source = doc["profiles"][n]
                        origin = (use, n, win == 3)
                        if origin not in positions:
                            participant = normalize_profile(annotate_profile(source, win), "on")
                            positions[origin] = len(profiles)
                            profiles.append(participant)
                        selected.append(positions[origin])
                    alternatives.append([selected, share])
                offers.append(alternatives)
            windows.append(offers)
        families[k] = windows
    return {**old, "profiles": profiles, "families": families}


def build_level(task):
    lv, group, root = task
    source = TMP / ("final-" + group)
    old = readzip(source / f"level-{lv}.json.gz")
    wanted = rebuild_keys(lv, group, old["families"])
    if not wanted:
        raise ValueError(("no published expansion participants", group, lv))
    partial = root / group / "expansion-only"
    prepare_level((lv, wanted, partial))
    new = readzip(partial / f"level-{lv}.json.gz")
    full = assemble(old, new, wanted)
    if full["gearWeights"] != old["gearWeights"] or full["families"].keys() != old["families"].keys():
        raise ValueError(("lost signed seats or gear distribution", group, lv))
    writezip(root / group / f"level-{lv}.json.gz", full)
    print(f"{group} L{lv}: {len(wanted)} rebuilt expansion identities, {len(full['families'])} total", flush=True)
    return len(wanted)


def stage_world(root, group):
    source = TMP / ("final-" + group)
    destination = root / group
    destination.mkdir(parents=True, exist_ok=True)
    for name in ("world.json.gz", "targets.json"):
        write_bytes(destination / name, (source / name).read_bytes())
    # Source-book versions of spell effects still pass through the book binder.
    # The pre-existing regression harness expects this directory on each input root.
    (destination / "legacy").mkdir(exist_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=WORK)
    parser.add_argument("--group", choices=GROUPS, default="production")
    parser.add_argument("--levels", nargs="+", type=int, default=list(range(1, 21)))
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    stage_world(args.root, args.group)
    jobs = [(lv, args.group, args.root) for lv in args.levels]
    if args.workers == 1:
        for job in jobs:
            build_level(job)
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            list(pool.map(build_level, jobs))


if __name__ == "__main__":
    main()
