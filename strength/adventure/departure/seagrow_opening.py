"""Compare the same two ordinary preparations in the newer 1B encounter."""

import json
import shutil
import sys
import tempfile
from pathlib import Path

from strength.adventure import career_replay as trial
from strength.adventure import field_edition
from strength.adventure import fungi_edition as f
from strength.adventure.field_profiles import require
from strength.storage import ROOT

from .salsvault import BOOK, PICK, assignments

HERE = Path(__file__).parent


def build(work):
    require(not work.resolve().is_relative_to(ROOT), "external scratch")
    work.mkdir()
    roles = assignments()
    growth = [[n + ("|SCC" if n == "Silvery Barbs" else "|XPHB") for n in row] for row in BOOK]
    standard = [f"{c}:2:0:0:0:0" for c in f.CLASSES]
    actors = standard + [PICK]
    studies = {}
    for key in ("regular", "translation"):
        parent = f.party.build(
            work,
            actors,
            growth_choices={PICK: dict(growth=growth, prepared=roles[key])},
            cantrip_choices={
                p: [n + "|XPHB" for n in f.CHOICES[p.split(":")[0]]]
                for p in actors
                if p.split(":")[0] in f.CHOICES
            },
        )
        packet = json.loads((parent / "packet.json").read_bytes())
        studies[key] = (parent, packet)
    return {k: bind(work, k, *v) for k, v in studies.items()}


def bind(work, key, parent, packet):
    roster = [f"{c}:2:0:0:0:0" for c in f.CLASSES]
    data = f.sources()
    original = roster[0]
    # Original audited chassis first. Only the prep, unprepared entries and
    # cantrip-backed source identities are allowed to differ.
    approved = f.qualify(packet, data, {2: roster})
    auth = packet["selections"][PICK]
    old = packet["selections"][original]
    p = auth["profile"]
    control = old["profile"]
    fields = {"known", "longBook", "releasable"}
    require(
        {k: v for k, v in p.items() if k not in fields}
        == {k: v for k, v in control.items() if k not in fields},
        "changed chassis",
    )
    names = set(assignments()[key])
    require(
        set(p["known"]) == names | set(f.CHOICES["Wizard"])
        and set(p["releasable"]) == names
        and set(p["longBook"]) == {n for row in BOOK for n in row} - names
        and len(names) == 5,
        "unmatched ready list",
    )
    require(
        auth["classFeatures"] == old["classFeatures"]
        and not any(auth[k] for k in ("paid", "cohort", "stock", "window")),
        "altered equipment or feature",
    )
    approved[PICK] = dict(
        approved.pop(original), profileRef=auth["sourceId"], profileSha256=f.sha(f.encode(p))
    )
    roster[0] = PICK
    data.update(
        picks={2: roster},
        qualified=f.bind_fungi_focus(packet, data, approved),
        base=parent.name,
        producer=f.sha(Path(__file__).read_bytes()),
        template=f.sha(Path(f.__file__).read_bytes()),
        assignment=key,
    )
    old_tree = f.tree(parent)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        dest = Path(tmp) / "edition"
        shutil.copytree(parent, dest)
        (dest / "manifest.json").unlink()
        f.install(dest, packet)
        (dest / "adventure/fungi-binding.json").write_bytes(f.encode(data))
        f.refresh_runtime_manifests(dest)
        manifest = f.encode(f.tree(dest))
        out = work / f.sha(manifest)
        (dest / "manifest.json").write_bytes(manifest)
        require(f.tree(parent) == old_tree, "parent changed")
        dest.rename(out)
        field_edition.verify(out)
    return out


def play(work, workers):
    import gzip

    from strength.physical_workers import Job, run_jobs

    script = HERE / "seagrow_trial.mjs"
    (work / "shards").mkdir()
    tasks = [
        Job(
            str(i), ("node", "--v8-pool-size=1", str(script), str(work), str(i), str(workers)), timeout=1800
        )
        for i in range(workers)
    ]
    rows = []
    for r in run_jobs(tasks, workers):
        require(
            not r.error and not r.timed_out and r.exitcode == 0,
            str((r.key, r.error, r.stderr.decode(errors="replace")[-900:])),
        )
        block = json.loads((work / "shards" / (r.key + ".json")).read_bytes())
        require(not r.stdout_truncated and int(r.stdout) == len(block), "incomplete worker")
        rows.extend(block)
    vals = {(r["pursuit"], r["geometry"], r["armor"], r["policy"], r["seed"], r["key"]): r for r in rows}
    require(len(rows) == len(vals) == 4096, "missing or duplicate trial")
    payload = dict(
        rankEligible=False,
        parents=json.loads((work / "folders.json").read_bytes()),
        script=f.sha(script.read_bytes()),
        results=[vals[k] for k in sorted(vals)],
    )
    (work / "seagrow.json.gz").write_bytes(gzip.compress(trial.encode(payload), mtime=0))
    print(len(rows))


if __name__ == "__main__":
    root = Path(sys.argv[1]).resolve()
    require(not root.is_relative_to(ROOT), "external scratch")
    d = build(root)
    (root / "folders.json").write_bytes(trial.encode({k: p.name for k, p in d.items()}))
    play(root, int(sys.argv[2]))
