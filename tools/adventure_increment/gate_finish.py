"""Finish a stopped V3 control queue with the identical sealed program on Windows."""

from pathlib import Path
import gzip, json, zipfile, sys, os, hashlib
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode, digest
from strength.adventure.continuity_edition import opened
from strength.storage import ROOT
from gate_pool import key, accepted
from twins import archive
from pair_plan import sha, INPUT, RUNNER
from gate_turns import swap
from cast_ledger import book
from totals import load
from stage_opening import SUB

HERE = Path(__file__).parent


def partition(root):
    jobs = load(root / "v3/all.json")
    require(
        digest(jobs) == INPUT and sha(root / "v3/run.mjs") == RUNNER, "different scope"
    )
    items = [q for q in jobs if q["role"] == SUB[0]]
    require(len(items) == 1144, "incomplete rotation")
    return [items[n : n + 32] for n in range(0, len(items), 32)]


def program(root):
    # Only the path separator and the transport wrapper may differ.
    src = (root / "v3/run.mjs").read_text()
    src = swap(
        src,
        "resolve(base).split('/').at(-1)",
        "resolve(base).split(String.fromCharCode(92)).join('/').split('/').at(-1)",
    )
    return swap(
        src,
        "const tasks=JSON.parse(readFileSync(raw));",
        "const tasks=JSON.parse(readFileSync(raw)).tasks.map(([q])=>q);",
    ).encode()


def pack(root, out, from_packet):
    groups = partition(root)
    require(0 <= from_packet < len(groups), "bad cursor")
    ep = book()["edition"]
    folder = root / "ed16" / ep
    opened(folder)
    files = {
        "program/" + ep + "/" + s.relative_to(folder).as_posix(): s.read_bytes()
        for s in folder.rglob("*")
        if s.is_file()
    }
    files.update(
        {
            s.name: s.read_bytes()
            for s in [
                *list((root / "vr").glob("*.py")),
                ROOT / "strength/node_memory.py",
                HERE / "gate_node.py",
            ]
        }
    )
    files["program/runner.mjs"] = program(root)
    tasks = {
        str(i): encode(dict(tasks=[[q] for q in group]))
        for i, group in enumerate(groups)
        if i >= from_packet
    }

    def stamps(data):
        return {k: hashlib.sha256(b).hexdigest() for k, b in data.items()}

    with zipfile.ZipFile(out, "x", zipfile.ZIP_DEFLATED) as stream:
        for name, payload in files.items():
            stream.writestr(name, payload)
        for k, v in tasks.items():
            stream.writestr("cases/" + k, v)
        stream.writestr(
            "manifest.json",
            encode(
                dict(
                    edition=ep,
                    node="v26.15.1",
                    files=stamps(files),
                    cases=stamps(tasks),
                    canonical=RUNNER,
                )
            ),
        )
    print(sha(out), len(tasks), flush=True)


def recover(root, source, before, out):
    active = partition(root)
    old = archive()
    ep = book()["edition"]
    require(out.resolve().is_relative_to("/tmp") and not out.exists(), "fresh output")
    out.mkdir()
    file = source / "input.zip"
    signature = sha(file)
    with zipfile.ZipFile(file) as z:
        m = json.loads(z.read("manifest.json"))
        require(
            m["edition"] == ep
            and m["canonical"] == RUNNER
            and program(root) == z.read("program/runner.mjs"),
            "wrong checker",
        )
    incoming = {}
    times = []
    for p in sorted(source.glob("*.json"), key=lambda s: int(s.stem)):
        item = load(p)
        raw = p.with_suffix(".gz").read_bytes()
        require(
            sha(p.with_suffix(".gz")) == item["checksum"]
            and item["program"] == signature
            and item["node"] == m["node"],
            "incomplete load",
        )
        pos = 0
        for k, elapsed, h, length in item["work"]:
            b = gzip.decompress(raw[pos : pos + length])
            i = int(k)
            require(
                i not in incoming
                and hashlib.sha256(b).hexdigest() == h
                and k in m["cases"]
                and digest(dict(tasks=[[q] for q in active[i]])) == m["cases"][k],
                "different inputs",
            )
            incoming[i] = (elapsed, json.loads(b))
            pos += length
        require(pos == len(raw) and item["trialOnly"], "incomplete")
        times.append(
            {
                k: item[k]
                for k in (
                    "first",
                    "count",
                    "wall",
                    "cores",
                    "gpuPeak",
                    "checksum",
                    "localStart",
                    "localReceived",
                )
            }
        )
    proofs = []
    for i, block in enumerate(active):
        name = f"{i * 32}.gz"
        claim = digest([block, ep, RUNNER, "no", "fixed"])
        if i in incoming:
            require(not (before / name).exists(), "overlap")
            elapsed, rows = incoming[i]
            data = dict(
                rows=rows,
                claim=claim,
                proof=digest(rows),
                ns=elapsed,
                transport=signature,
            )
        else:
            data = json.loads(gzip.decompress((before / name).read_bytes()))
            rows = data["rows"]
        require(
            data["claim"] == claim
            and data["proof"] == digest(rows)
            and [q for q, _ in rows] == block,
            "mismatch",
        )
        for q, r in rows:
            accepted(q, r)
            require(
                old[key(q)] == digest({k: v for k, v in r.items() if k != "casting"}),
                "changed history",
            )
        proofs.append(data["proof"])
        payload = encode(data)
        with (out / name).open("xb") as f:
            f.write(gzip.compress(payload, 1, mtime=0))
            f.flush()
            os.fsync(f.fileno())
        require(gzip.decompress((out / name).read_bytes()) == payload, "storage")
    body = dict(
        group=SUB[0],
        size=1144,
        batch=32,
        source=RUNNER,
        program=ep,
        proof=digest(proofs),
        rankEligible=False,
        local=len(active) - len(incoming),
        remote=len(incoming),
        transport=signature,
        worker=times,
    )
    (out / "done.json").write_bytes(encode(body))
    print(body["local"], body["remote"], body["proof"])


if __name__ == "__main__":
    if sys.argv[1] == "pack":
        pack(*map(Path, sys.argv[2:4]), int(sys.argv[4]))
    else:
        recover(*map(Path, sys.argv[2:6]))
