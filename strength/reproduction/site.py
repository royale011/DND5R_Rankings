"""Create a separate public tree, publish locally there, and run the existing manuscript checks."""

from __future__ import annotations
import argparse, gzip, json, subprocess
from pathlib import Path
from ..storage import ROOT, PUBLIC, checksum, write_json, atomic_bytes
from .. import release, repeatability
from ..reviews.original import INPUTS, source_path
from ..formal_measures import FILES
from .observations import read
from .archive import AUTHORED
from .reader import Measurements


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args]).decode("utf8").strip()


def create_tree(dest):
    dest = Path(dest).resolve()
    if dest.exists():
        raise FileExistsError("Choose a fresh, separate output directory")
    dest.parent.mkdir(exist_ok=True, parents=True)
    git(ROOT, "clone", "-q", "--shared", "--no-checkout", "--no-recurse-submodules", str(ROOT), str(dest))
    git(dest, "config", "core.longpaths", "true")
    # No current pointer, release, score, old Markdown review or previously generated page.
    git(
        dest,
        "sparse-checkout",
        "set",
        "--no-cone",
        "/strength/",
        "/tools/",
        "/dpr/",
        "/.codex/skills/",
        "/.gitmodules",
        "/.gitattributes",
        "/.gitignore",
        "/README.md",
        "/docs/work-notes/",
        "!/docs/work-notes/overall-percentiles/清单/",
        "/data/strength/inputs/",
        "!/data/strength/inputs/physical-v1/",
        "!/docs/work-notes/from-observations/expected.json",
        "!/docs/work-notes/dpr-class-matrix/official/deployment-ex.csv",
        "/data/strength/corrections/",
        "/data/strength/percentiles/",
    )
    git(dest, "checkout", "-q", "--detach", git(ROOT, "rev-parse", "HEAD"))
    for sub in ("5etools-src", "5etools-homebrew", "5etools-unearthed-arcana"):
        path = dest / sub
        if not (ROOT / sub / ".git").exists():
            raise FileNotFoundError("Initialize the printed-source submodules")
        git(ROOT, "clone", "-q", "--shared", "--no-checkout", str(ROOT / sub), str(path))
        git(path, "config", "core.longpaths", "true")
        git(path, "sparse-checkout", "set", "--no-cone", "**/*.json")
        git(path, "checkout", "-q", "--detach", git(ROOT, "rev-parse", "HEAD:" + sub))
    if (dest / "Rankings").exists() or any(
        (dest / "data/strength" / n).exists()
        for n in ("objects", "local", "current.json", "releases", "score-tables")
    ):
        raise ValueError("Publication sandbox already contains previous outputs")
    write_json(
        dest / ".reproduction-workspace.json",
        dict(commit=git(dest, "rev-parse", "HEAD"), directory=str(dest)),
    )
    return dest


def batches(raw, stage, manifest, version):
    from ..contracts import LEVELS

    with Measurements(raw, stage) as m:
        read_terms = repeatability.batch_reader(m)
        rows = []
        for named, bank, r in repeatability.targets(stage):
            start = LEVELS[r.tier - 1][0]
            env = r.primary.environment
            vals = [
                [read_terms(r.subject.key, l, env, j, 2) for j in (0, 1)]
                for l in range(start, start + r.levels)
            ]
            rows.append([r.subject.key, r.tier, env, vals])
        body = dict(
            edition=version,
            manifest=checksum(manifest),
            axes=["level", "team: mixed,bard", "group: days,field", "batch: A,B"],
            rows=rows,
        )
        atomic_bytes(
            PUBLIC / "repeatability" / version / "batches.json.gz",
            gzip.compress(
                json.dumps(body, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode(), mtime=0
            ),
        )


def install(stage, raw):
    info = read(ROOT / ".reproduction-workspace.json")
    if Path(info["directory"]) != ROOT or info["commit"] != git(ROOT, "rev-parse", "HEAD"):
        raise ValueError("Isolated checkout required")
    proof = read(stage / "matrices.json")
    signature = checksum(raw / "observations.json")
    version = "reproduced-" + signature[:16]
    required = sorted(
        set(FILES)
        | {
            "baseline.sqlite3",
            "score-basis.sqlite3",
            "explanations.sqlite3",
            "damage-class-ready.json",
            "damage-class-tiers.sqlite3",
        }
    )
    if info["commit"] != proof["commit"] or signature != proof["measurements"]:
        raise ValueError("Publication inputs changed after compilation")
    for key in ("score-basis.sqlite3", "build-score-basis.sqlite3"):
        if proof[key]["matrix_sha256"] != checksum(stage / key):
            raise ValueError(("Changed matrix", key))
    if (PUBLIC / "current.json").exists():
        raise FileExistsError("Only an empty isolated publication root is supported")
    write_json(
        stage / "score-update.json",
        dict(
            complete=True,
            matrix_sha256=checksum(stage / "score-basis.sqlite3"),
            all_compared_environments=2 * proof["score-basis.sqlite3"]["stages"],
            origin="observations",
            source=signature,
        ),
    )
    manifest = release.publish(
        stage,
        version,
        names=required,
        verification=dict(
            kind="class-and-subclass-strength",
            complete=True,
            reconstruction=proof,
            observations=signature,
            scope="independently rebuilt public projections",
        ),
    )
    batches(raw, stage, manifest, version)
    from ..build_scope import admitted
    eligible = admitted()
    for k, details in read(INPUTS / "sources.json").items():
        if (k, 'default') not in eligible:
            continue
        target = (ROOT / details["original_path"]).resolve()
        if not target.is_relative_to(ROOT / "Rankings" / "构筑"):
            raise ValueError(k)
        atomic_bytes(target, source_path(k).read_bytes())
    hubs = AUTHORED / "hubs"
    for f in hubs.rglob("*.md"):
        dest = (ROOT / f.relative_to(hubs)).resolve()
        if not dest.is_relative_to(ROOT / "Rankings"):
            raise ValueError(f)
        atomic_bytes(dest, f.read_bytes())
    return version


def render(stage, raw):
    from ..reviews.refresh import refresh

    version = install(stage, raw)
    result = refresh()
    if result["edition"] != version:
        raise ValueError("Wrong publication")
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", type=Path)
    ap.add_argument("raw", type=Path)
    a = ap.parse_args()
    print(render(a.stage.resolve(), a.raw.resolve()))
