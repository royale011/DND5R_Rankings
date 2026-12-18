"""Validated role inputs for field experiments. No direct grant or score from raw names."""

from __future__ import annotations

import argparse
import json
import multiprocessing
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from strength.function.source_world import definition

from . import inputs, source_census
from . import study_baseline as study
from .live_pilot import ROOT, encode, sha, write
from .source_access import stamp

EDITION = "field-profiles-v1"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def _pin(cpus):
    if cpus is not None:
        os.sched_setaffinity(0, set(cpus))


def physical_set(workers):
    if type(workers) is not int or workers < 1:
        raise ValueError("need a positive worker count")
    if not hasattr(os, "sched_getaffinity"):
        require(workers == 1, "physical core discovery unavailable, use one worker")
        return None
    cores = {}
    for cpu in sorted(os.sched_getaffinity(0)):
        sibling = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology/thread_siblings_list")
        cores.setdefault(sibling.read_text().strip(), cpu)
    require(workers <= len(cores), "invalid physical worker limit")
    return list(cores.values())[:workers]


def _check_profile(raw, level):
    require(
        raw["level"] == level
        and raw["hp"] > 0
        and raw["speed"] > 0
        and len(raw["skills"]) == 13
        and len(raw["stat"]) == 6
        and all(type(i) is int for i in (*raw["skills"], *raw["stat"])),
        "incomplete physical or skill input",
    )


def _augmented(key, level, rows):
    """Reopen the exact paid build. Never infer Acrobatics training from Dexterity."""
    from strength.resources import cold_cards

    extra = {}
    ordered = []
    with inputs.full_vocabulary() as modules:
        generator = modules[2].inputs
        original = generator.SKILLS
        require(len(original) == 13 and "Acrobatics" not in original, "skill schema changed")
        try:
            generator.SKILLS = {**original, "Acrobatics": "dex"}
            fresh = cold_cards.options(key, level, 0, 0, variant="same", paid=False)
        finally:
            generator.SKILLS = original
    require(
        [(r["f"], r["a"], r["weight"]) for r in rows]
        == [(f, a, w) for f, (w, alts) in enumerate(fresh) for a in range(len(alts))],
        "extended skill changed alternatives or weights",
    )
    for _, alternatives in fresh:
        for extended in alternatives:
            require(len(extended["skills"]) == 14, f"missing extended skill {key} {level}")
            base = {
                **extended,
                "skills": extended["skills"][:13],
                "trained": [v for v in extended["trained"] if v != "Acrobatics"],
            }
            ordered.append(stamp(base))
            witness = (extended["skills"][13], "Acrobatics" in extended["trained"])
            require(extra.setdefault(stamp(base), witness) == witness, f"ambiguous alternative {key} {level}")
    require(ordered == [r["digest"] for r in rows], f"moved alternative {key} {level}")
    require(set(extra) == {r["digest"] for r in rows}, f"projected card drift {key} {level}")
    for r in rows:
        new = fresh[r["f"]][1][r["a"]]
        require(
            extra[r["digest"]] == (new["skills"][13], "Acrobatics" in new["trained"]),
            "extended skill cannot be traced to the same option",
        )
        r["acrobatics"] = extra[r["digest"]]


def packet_rows(key, level, census):
    packet = inputs.produce(key, level)
    source = stamp(packet)
    require(
        (
            packet["identity"],
            packet["level"],
            packet["window"],
            packet["stock"],
            packet["paid"],
            packet["variant"],
        )
        == (key, level, 0, 0, False, "same"),
        "wrong opening",
    )
    rows = []
    for i, family in enumerate(packet["profiles"]):
        for j, profile in enumerate(family["alternatives"]):
            _check_profile(profile, level)
            rows.append(
                dict(
                    key=key,
                    level=level,
                    variant="same",
                    f=i,
                    a=j,
                    weight=family["weight"],
                    profile=profile,
                    digest=stamp(profile),
                    cohort=packet["cohort"],
                    source=source,
                )
            )
    require(rows, "empty profile family")
    if key != "Ref":
        ref = source_census.stamp(dict(identity=key, level=level))
        record = json.loads((census / "cases" / (ref + ".json")).read_bytes())
        require(
            (record["identity"], record["level"], record["input_sha256"]) == (key, level, source),
            f"input drift at {key} {level}",
        )
        require(
            [(r["f"], r["a"], r["weight"], r["digest"]) for r in rows]
            == [
                (r["family"], r["alternative"], r["weight"], r["profile_sha256"])
                for r in record["alternatives"]
            ],
            f"alternative drift at {key} {level}",
        )
    _augmented(key, level, rows)
    return rows


def _named(directory, index, level, names):
    from contextlib import closing

    from strength.damage import named_cards
    from strength.function.named_profiles import literary, raw
    from strength.storage import read_only

    from .named_selection import _isolated

    manifest = _isolated()
    target = directory / "named"
    target.mkdir()
    named_cards.build_cards(target, source_dir=index, original_inputs=True)
    with closing(read_only(target / named_cards.PERSONAL_ARCHIVE)) as db:
        proofs = {(r["id"], r["variant"], r["level"]): r["proof"] for r in db.execute("SELECT * FROM build")}
    require({s["identity"] for s in manifest["identities"]} == names, "named subject drift")
    with inputs.full_vocabulary():
        world = definition(1)
    for subject in manifest["identities"]:
        key = subject["identity"]
        for course in subject["trajectories"]:
            variant = course["variant"]
            digest = course["levels"][level - 1]["card_sha256"]
            card = named_cards.card(target, key, level, variant)
            require(
                proofs[key, variant, level] == digest
                and (card["id"], card["level"], card["variant"], card["source_sha256"])
                == (key, level, variant, subject["manuscript"]["sha256"]),
                "different named card",
            )
            profile = raw(card, world, historical=True)
            _check_profile(profile, level)
            ability = literary(card)
            proficient = "Acrobatics" in ability["trained"]
            pb = card["proficiency"]
            bonus = pb * (int(proficient) + int("Acrobatics" in ability["expertise"]))
            if card["levels"].get("Bard", 0) >= 2 and not proficient:
                bonus += pb // 2
            bonus += ability["extra_skill_modifiers"].get("Acrobatics", 0)
            yield dict(
                key=key,
                level=level,
                variant=variant,
                f=0,
                a=0,
                weight=None,
                acrobatics=(card["modifiers"]["dex"] + bonus, proficient),
                profile=profile,
                digest=stamp(profile),
                cohort=1,
                source="named:" + digest,
            )


def _level(job):
    level, index, census, out, names, keys = job
    directory = out / str(level)
    directory.mkdir()
    rows = []
    for key in ["Ref", *keys]:
        rows.extend(packet_rows(key, level, census))
    rows.extend(_named(directory, index, level, names))
    require({r["key"] for r in rows} == {*keys, *names, "Ref"}, "incomplete release subjects")
    require(len({(r["key"], r["variant"], r["f"], r["a"]) for r in rows}) == len(rows), "duplicate address")
    data = b"".join(encode(r) + b"\n" for r in rows)
    proof = dict(
        level=level,
        regular=len(keys),
        subjects=len(keys) + len(names),
        named=sum(r["key"] in names for r in rows),
        options=len(rows) - 1,
        sha256=sha(data),
    )
    write(directory / "cards.jsonl", data)
    print(level, proof, flush=True)
    return proof


def build(index, census, out, workers, levels=range(1, 21)):
    levels = list(levels)
    require(
        len(set(levels)) == len(levels) and levels and all(type(l) is int and 1 <= l <= 20 for l in levels),
        "invalid level list",
    )
    index, census, out = (p.resolve() for p in (index, census, out))
    require(
        not out.exists() and not any(out.is_relative_to(p) for p in (index, census, ROOT)),
        "use a new external output",
    )
    release = study.publication()
    require(
        all(sha((index / f).read_bytes()) == h for f, h in release["index"]["verified_hashes"].items()),
        "public source index drift",
    )
    roster = source_census.selected(index)
    names = set(release["formal_only"])
    require(
        len(roster) == release["cold_admitted_count"]
        and not names.intersection(roster)
        and len(roster) + len(names) == release["formal_count"],
        "roster mismatch",
    )
    out.mkdir(parents=True)
    jobs = [
        (l, index, census, out, names, sorted(k for k, v in roster.items() if v["limit_level"] >= l))
        for l in levels
    ]
    cpus = physical_set(workers)
    with ProcessPoolExecutor(
        workers, mp_context=multiprocessing.get_context("spawn"), initializer=_pin, initargs=(cpus,)
    ) as pool:
        result = list(pool.map(_level, jobs))
    write(
        out / "manifest.json",
        encode(
            dict(
                edition=EDITION,
                producer=sha(Path(__file__).read_bytes()),
                rankingEligible=False,
                levels=result,
                roster=release["formal_count"],
            )
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for flag in ("index", "census", "out"):
        p.add_argument("--" + flag, type=Path, required=True)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--levels", type=int, nargs="+", default=list(range(1, 21)))
    build(**vars(p.parse_args()))
