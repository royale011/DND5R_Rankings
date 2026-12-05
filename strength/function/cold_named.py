"""Regenerate manuscript days, fields and controlled questions from fresh printed cards."""

from __future__ import annotations
import argparse, gzip, hashlib, json, os
from contextlib import closing
from pathlib import Path
from .cold_context import Cold
from .core import packed, sha
from .kernel import materialize
from .named_control import measure as controlled
from .named_scenes import request, program_for
from .replay import execute
from .store import connection
from ..damage.named_cards import PERSONAL_ARCHIVE
from ..storage import atomic_bytes, write_json


def run(cards, output, *, keys=(), levels=(), part=0, parts=1):
    cards, output = Path(cards).resolve(), Path(output).resolve()
    if parts < 1 or part not in range(parts):
        raise ValueError("Invalid partition")
    if cards == output or (output / "release.json").exists():
        raise ValueError("Use separate working directories")
    os.environ["DND5R_SOURCE_ONLY_ROSTER"] = "1"
    with closing(connection(cards / PERSONAL_ARCHIVE)) as db:
        jobs = list(
            map(tuple, db.execute("select id,variant,level,proof from build order by id,variant,level"))
        )
    wanted = set(keys)
    if wanted - {key for key, _, _, _ in jobs}:
        raise ValueError("Unknown build identity")
    jobs = [j for j in jobs if (not wanted or j[0] in wanted) and (not levels or j[2] in levels)]
    if not jobs:
        raise ValueError("No matching printed level")
    evidence = []
    with Cold(output / "work" / str(part)) as store:
        store.root = cards
        store.ensure_world(1)
        store.ensure_program("standard")
        for i, (key, variant, lv, proof) in enumerate(jobs):
            if i % parts != part:
                continue
            directory = output / hashlib.sha256(packed((key, variant, lv)).encode()).hexdigest()
            directory.mkdir(parents=True, exist_ok=True)
            source, spec, labels = request(store, key, variant, lv, 512)
            program = program_for(source)
            physical = materialize(store, program).name
            # Compute both comparison seats from the same newly prepared world.
            for job in spec["jobs"]:
                job["seats"] = (
                    ["candidate", "reference"] if job["kind"] == "day" else ["candidate", "reference", "bard"]
                )
            character = hashlib.sha256(packed(source).encode()).hexdigest()
            inputs = hashlib.sha256(packed([proof, character, spec, physical]).encode()).hexdigest()
            scene = directory / "scenes.json.gz"
            if not scene.exists() or json.loads(gzip.decompress(scene.read_bytes()))["input_sha"] != inputs:
                results = execute(store, (program, spec))
                actual = [[*coord, row["seats"]] for coord, row in zip(labels, results, strict=True)]
                if len(actual) != 112:
                    raise ValueError("Incomplete manuscript battery")
                data = dict(
                    identity=key,
                    variant=variant,
                    level=lv,
                    source=source["source_sha256"],
                    character_sha=character,
                    physical=physical,
                    input_sha=inputs,
                    samples=512,
                    screen=48,
                    absolute=actual,
                    errors=[],
                )
                atomic_bytes(scene, gzip.compress(packed(data).encode(), mtime=0))
            control = directory / "controlled.json.gz"
            controlled(cards, key, variant, lv, output=control)
            evidence.append(
                dict(
                    identity=key,
                    variant=variant,
                    level=lv,
                    character_sha=character,
                    card_proof=proof,
                    directory=directory.name,
                    scene_sha256=sha(scene),
                    control_sha256=sha(control),
                )
            )
            write_json(directory / "receipt.json", evidence[-1])
            print(key, variant, lv, flush=True)
    result = dict(part=part, parts=parts, planned=len(jobs), measured=len(evidence), rows=evidence)
    write_json(output / f"named-{part}-of-{parts}.json", result)
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cards", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--keys", nargs="+", default=())
    ap.add_argument("--levels", nargs="+", type=int, default=())
    ap.add_argument("--part", type=int, default=0)
    ap.add_argument("--parts", type=int, default=1)
    run(**vars(ap.parse_args()))
