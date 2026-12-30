"""2E. Derive a new execution package. All plans and receipts are independently checked."""

import json
import sys
from dataclasses import replace as alter
from pathlib import Path

import cases
from milestones import replace
from strength.adventure.aid_edition import seal
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.storage import checksum

from strength.adventure.verified_bytes import read_edition as opened

HERE = Path(__file__).parent


def change(data):
    import hashlib

    require(
        hashlib.sha256(data["adventure/information.mjs"]).hexdigest()
        in (
            "2f7b3c569be4016c1e114a218b1cb562c2f876ded70dc1b32e9d8b7467b2fe0e",
            "bdf90b88450c6fd0a60f3c54d79882f1531e72c5dd9993de98203f173b5f199b",
        ),
        "review identity and expiry",
    )
    head = "  function projectDecision(actor) {\n    const facts = known(actor, now()).map(decisionFact);"
    source = data["adventure/information.mjs"].decode()
    require(
        source.count("store.set(actor, [...(store.get(actor) ?? []), ...rows]);") == 1
        and source.count("masks.set(event.actor,") == 1,
        "unknown writers",
    )
    source = replace(source, head, (HERE / "knowledge.inc").read_text())
    data["adventure/information.mjs"] = source.encode()
    return data


def child(src, dest, mode):
    files = opened(src)
    prior = json.loads(files["doomvault.json"])["native"]
    native = opened(src.parent / prior)
    if "views" in mode:
        change(native)
    if "shared" in mode:
        key = "session.mjs"
        text = files[key].decode()
        text = replace(
            text,
            "    if(!Array.isArray(list))return list;",
            """    if(!Array.isArray(list))return list;
    if(wasDisclosed(list)){
      if(!this.#seenFacts.has(list))this.#seenFacts.set(list,data(list));
      return this.#seenFacts.get(list);
    }""",
        )
        files[key] = text.encode()
    sid = seal(dest, native).name
    files = {
        name: text.replace(prior.encode(), sid.encode()) for name, text in files.items()
    }
    return seal(dest, files)


def build(src, out, mode):
    require(
        mode in ("plain", "views", "views-shared")
        and checksum(src / "index.json")
        == "735149a14e40308dfc8840a944614ec446347697cef89018719b305ecca1739c",
        "changed receiver",
    )
    cases.restrict(out)
    out.mkdir()
    (out / "programs").mkdir()
    table = json.loads((src / "index.json").read_bytes())
    new = {
        n: child(src / "programs" / p, out / "programs", mode).name
        for n, p in table.items()
    }
    for f in ("2E.mjs", "doors.mjs"):
        (out / f).write_bytes((src / f).read_bytes())
    (out / "index.json").write_bytes(encode(new))
    return out


def profiling(path):
    earlier = cases.run_jobs
    path.mkdir()

    def sample(jobs, n):
        return earlier(
            [
                alter(
                    job,
                    argv=[
                        job.argv[0],
                        "--cpu-prof",
                        "--cpu-prof-interval=600",
                        "--cpu-prof-dir=" + str(path),
                        "--cpu-prof-name=" + str(i) + ".cpuprofile",
                        *job.argv[1:],
                    ],
                )
                for i, job in enumerate(jobs)
            ],
            n,
        )

    cases.run_jobs = sample


if __name__ == "__main__":
    src, cache, out = map(Path, sys.argv[1:4])
    mode, kind = sys.argv[4:6]
    if "profile" in sys.argv[6:]:
        profiling(out.with_name("samples-" + out.name))
    build(src, out, mode)
    cases.run(cache, out, "2E", kind, "tiny" in sys.argv[6:])
    print("checked", flush=True)
