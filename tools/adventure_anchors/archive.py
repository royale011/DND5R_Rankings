"""Jobs from previously recorded missions. Only read verified paths in the external program archive."""

import collections
import gzip
import json
import lzma
import subprocess
import sys
import tarfile
from pathlib import Path

from strength.adventure import bedside_day as ward
from strength.adventure import joined_archive as joined
from strength.adventure import raiders_aid_move as aid
from strength.adventure import raiders_groups as groups
from strength.adventure import raiders_report as town
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode, verify_bundle
from strength.storage import ROOT, checksum

PIN = "c9dde1da02c41525a7a69fb606b0cc9bcc14f00e0d82f94c597075fcc58ae1cc"
HALL = ROOT / "docs/work-notes/adventure-policy-evidence/joined-20261215"


def archive(source, folder):
    require(
        checksum(source) == PIN
        and not folder.resolve().is_relative_to(ROOT.resolve())
        and not folder.exists(),
        "different saved packs",
    )
    wanted = {
        r["program"]: ("s1" if r["side"] == "ref" else "s5")
        for r in town.rows("battles")
        if r["trial"] == "advance"
    }
    require(len(wanted) == 4, "different editions")
    folder.mkdir(parents=True)
    total = 0
    with subprocess.Popen(
        ["zstd", "-q", "-d", "--single-thread", "-c", str(source)], stdout=subprocess.PIPE
    ) as stream:
        with tarfile.open(fileobj=stream.stdout, mode="r|") as data:
            for entry in data:
                bits = entry.name.split("/")
                if (
                    len(bits) < 4
                    or bits[1] not in ("programs", "results")
                    or wanted.get(bits[2]) != bits[0]
                    or entry.isdir()
                ):
                    continue
                total += entry.size
                target = folder.joinpath(*bits)
                require(
                    entry.isfile()
                    and all(k not in ("", ".", "..") for k in bits)
                    and target.resolve().is_relative_to(folder.resolve())
                    and total < 1024**3,
                    "archive scope",
                )
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as handle:
                    handle.write(data.extractfile(entry).read())
        require(stream.wait() == 0, "damaged program archive")
    for k, which in wanted.items():
        verify_bundle(folder / which / "programs" / k, k)
    print("recovered", total, flush=True)


def export(root, day, path, params, driver, text):
    require(not root.resolve().is_relative_to(ROOT.resolve()), "external programs")
    path.mkdir(parents=True, exist_ok=True)
    for name, content in text.items():
        dest = path / name
        if not dest.exists():
            dest.write_bytes(content)
        require(dest.read_bytes() == content, "changed driver")
    out = []
    for program, q, data, plan in params:
        out.append([str(program.relative_to(root)), q, digest(data), plan])
    result = {
        "day": day,
        "jobs": out,
        "program": str((path / driver).relative_to(root)),
        "files": {k: checksum(path / k) for k in text},
        "rankEligible": False,
    }
    print(day, len(out), collections.Counter(x[3] for x in out), flush=True)
    return result


def street(root):
    t = root / "2A"
    town.verify()
    targets = {
        (r["program"], int(r["seed"])): r for r in town.rows("battles") if r["trial"] == "advance"
    }
    require(len(targets) == 192, "changed timing book")
    output = []
    for group, side, body in [(groups, "s1", "ref"), (aid, "s5", "party")]:
        samples = []
        for key in sorted({k for k, s in targets if targets[k, s]["side"] == body}):
            prog = t / side / "programs" / key
            verify_bundle(prog, key)
            for file in sorted((t / side / "results" / key).glob("*.gz")):
                item = json.loads(gzip.decompress(file.read_bytes()))
                q = item["input"]
                if (key, q["seed"]) not in targets:
                    continue
                row = targets[key, q["seed"]]
                value = item["choices"]["pass/same"]
                require(
                    digest(value) == row["trace"]
                    and item["rankEligible"] is False
                    and bool(q["control"]) == (body == "ref"),
                    "different resident or party",
                )
                samples.append((prog, q, value, "pass/same"))
        require(len(samples) == 96, "missing street")
        samples.sort(key=lambda s: (s[1]["seed"], s[1]["mode"]))
        output.append(
            export(root, "2A", t / side, samples, "raid.mjs", {"raid.mjs": group.driver().encode()})
        )
    return output


def vault(root):
    folder = root / "2E"
    ward.verify()
    prog = folder / "vault" / ward.CODE
    verify_bundle(prog, ward.CODE)
    script = ward.resume.case.driver()
    with lzma.open(ward.PUBLIC / ward.TAPE) as tape:
        rows = list(map(json.loads, tape))
    require(
        all(x["code"] == prog.name and x["driver"] == digest(script) for x in rows), "changed check"
    )
    offer = [
        (prog, r["q"], {k: v for k, v in r.items() if k not in ("code", "driver")}, "bed")
        for r in rows
    ]
    return [export(root, "2E", folder, offer, "resume.mjs", {"resume.mjs": script.encode()})]


def palace(root):
    versions, items = joined.restore(HALL, lambda q: q["variant"] == "follow")
    data = list(items)
    require(len(data) == 512, "unmatched follow")
    prog = {}
    for *_, tag in versions[0]:
        place = root / "4A/icecrown_finish" / tag
        verify_bundle(place, tag)
        prog[tag] = place
    offers = [(prog[x["edition"]], x["input"], x, "follow") for x in data]
    return [export(root, "4A", root / "4A" / "trials", offers, "run.mjs", joined.study.scripts())]


def collect(root, day):
    packets = {"2E": vault, "2A": street, "4A": palace}[day](root)
    where = root / day / "catalog.json"
    where.write_bytes(encode(packets))


if __name__ == "__main__":
    work = Path(sys.argv[1])
    if sys.argv[2] == "cache":
        archive(Path(sys.argv[3]), work / "2A")
    else:
        collect(work, sys.argv[2])
