"""Prepare a sealed, source-only input, or verify a returned pack before resuming on Linux."""

from pathlib import Path
import json, gzip, zipfile, sys, os, hashlib, subprocess
import door_order as gate
from strength.adventure.validation import encode, digest
from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened
from strength.storage import ROOT
from priority import STRATEGIES, panels
from pair_plan import INPUT, sha
from twins import archive
from totals import load

HERE = Path(__file__).parent


def pieces(root):
    rows = load(root / "v2/all.json")
    require(digest(rows) == INPUT, "fixed orders")
    jobs = [(q, panels()[q["index"]]) for q in rows if q["role"] in gate.ROLES]
    require(len(jobs) == 5720, "scope")
    study = [(q, v) for q, v in jobs if gate.FOCUS.get(q["index"]) == q["ruler"]]
    require(len(study) == 15, "controls")
    return [study, *[jobs[n : n + 20] for n in range(0, len(jobs), 20)]]


def pack(root, destination):
    bundle = root / "ruleTwo"
    address = (bundle / "address").read_text().strip()
    edition = bundle / address
    opened(edition)
    files = list(bundle.rglob("*"))
    libs = list((root / "vr").glob("*.py")) + [
        ROOT / "strength/node_memory.py",
        HERE / "gate_node.py",
    ]
    version = subprocess.check_output(["node", "--version"], text=True).strip()
    results = dict(edition=address, files={}, cases={}, node=version)
    with zipfile.ZipFile(destination, "x", zipfile.ZIP_DEFLATED) as archive_file:
        for src in [*files, *libs]:
            if not src.is_file():
                continue
            require(not src.is_symlink(), "unknown source")
            rel = (
                src.name
                if src in libs
                else "program/" + src.relative_to(bundle).as_posix()
            )
            require(rel not in results["files"], "conflict")
            results["files"][rel] = sha(src)
            archive_file.write(src, rel)
        for k, block in enumerate(pieces(root)):
            data = encode(
                dict(arms=STRATEGIES, mode="all" if k else "witness", tasks=block)
            )
            archive_file.writestr(f"cases/{k}", data)
            results["cases"][str(k)] = hashlib.sha256(data).hexdigest()
        archive_file.writestr("manifest.json", encode(results))
    print("packed", len(results["cases"]), sha(destination))


def verify(root, source, offset):
    pack = load(source / f"{offset}.json")
    envelope = source / "input.zip"
    require(sha(envelope) == pack["program"], "unbound response")
    with zipfile.ZipFile(envelope) as z:
        meta = json.loads(z.read("manifest.json"))
        bundle = root / "ruleTwo"
        require(
            meta["edition"] == (bundle / "address").read_text().strip()
            and meta["files"]["program/runner.mjs"] == sha(bundle / "runner.mjs")
            and meta["node"] == pack["node"],
            "stale worker",
        )
    raw = (source / f"{offset}.gz").read_bytes()
    require(
        pack["trialOnly"]
        and pack["first"] == offset
        and pack["count"] == len(pack["work"])
        and pack["checksum"] == hashlib.sha256(raw).hexdigest(),
        "archive",
    )
    blocks = pieces(root)
    old = archive()
    pos = 0
    for n, (name, ns, h, size) in enumerate(pack["work"], offset):
        require(str(n) == name and ns > 0, "swapped job")
        data = gzip.decompress(raw[pos : pos + size])
        pos += size
        require(hashlib.sha256(data).hexdigest() == h, "changed reply")
        replies = json.loads(data)
        require(
            meta["cases"][name]
            == digest(
                dict(arms=STRATEGIES, mode="all" if n else "witness", tasks=blocks[n])
            ),
            "foreign orders",
        )
        mode = "all" if n else "witness"
        for (control, _), (q, observations) in zip(blocks[n], replies, strict=True):
            require(q == control, "different source")
            gate.validate(q, observations, old, mode)
        # The host's own runner always revalidates the entire cohort.
        folder = root / ("orderGate-data" if n else "pcSpot-data")
        folder.mkdir(exist_ok=True)
        bundle = root / "ruleTwo"
        stamp = digest(
            [
                (bundle / "address").read_text().strip(),
                sha(bundle / "runner.mjs"),
                INPUT,
                STRATEGIES,
                mode,
                sha(HERE / "door_order.py"),
                sha(HERE / "priority.py"),
            ]
        )
        if (folder / "plan").exists():
            require((folder / "plan").read_text() == stamp, "conflict")
        else:
            require(not any(folder.iterdir()), "no manifest")
            (folder / "plan").write_text(stamp)
        i = max(0, 20 * (n - 1))
        target = folder / f"{i}.gz"
        envelope = dict(rows=replies, ns=ns, proof=digest([stamp, i, replies]))
        if target.exists():
            require(
                json.loads(gzip.decompress(target.read_bytes()))["rows"] == replies,
                "replica mismatch",
            )
            continue
        payload = encode(envelope)
        partial = target.with_suffix(".checked")
        with partial.open("xb") as f:
            f.write(gzip.compress(payload, 1, mtime=0))
            f.flush()
            os.fsync(f.fileno())
        require(gzip.decompress(partial.read_bytes()) == payload, "readback")
        partial.rename(target)
    require(pos == len(raw), "trailing")
    print("verified", offset, len(pack["work"]), pack["wall"] / 1e9, flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "pack":
        pack(*map(Path, sys.argv[2:4]))
    else:
        verify(*map(Path, sys.argv[2:4]), int(sys.argv[4]))
