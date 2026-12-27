"""Compare identical native events. Re-use only values validated by the session itself."""

import json
import subprocess
import sys
import time
from pathlib import Path

from strength.adventure import giant_posts as posts
from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import install, opened, seal
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest, encode, verify_bundle


def optimize(work, src):
    require(src.name == posts.PACKS["XMM"], "unreviewed trial")
    f = opened(src)
    slot = "adventure/session.mjs"
    f[slot] = b"import {isDeepStrictEqual} from 'node:util';\n" + f[slot]
    install(
        f,
        slot,
        [
            (
                "function data(x) {",
                """// Only this module can mark a recursively checked snapshot. A
// frozen external wrapper can still contain mutable children or a Set.
const checked = new WeakSet();
function data(x) {
  if(checked.has(x))return x;""",
            ),
            (
                """  #snapshot(id) {
    const s = data(callback(this.#actor(id).io, 'snapshot')());""",
                """  #last = new Map();
  #snapshot(id) {
    const input = callback(this.#actor(id).io,'snapshot')();
    const previous=this.#last.get(id);
    if(previous && input?.version===previous.version && isDeepStrictEqual(input,previous))return previous;
    const s=data(input);""",
            ),
            (
                """    return s;
  }
  #all() { return Object.fromEntries([...this.#actors.keys()].map(id => [id, this.#snapshot(id)])); }""",
                """    checked.add(s);
    this.#last.set(id,s);
    return s;
  }
  #all() {
    const rows=Object.freeze(Object.fromEntries([...this.#actors.keys()].sort().map(id=>[id,this.#snapshot(id)])));
    checked.add(rows);
    return rows;
  }""",
            ),
        ],
    )
    return seal(work, f)


def witness():
    early = posts.road_drivers.driver("field")
    # Stream rows to avoid making a second copy of a long game. The one
    # thing expected to differ is the derived executable's own address.
    return (
        early
        + """
const rows=t.session.audit();
const stamp=createHash('sha256');
for(const row of rows){
  const line=JSON.stringify(row).replaceAll(folder.split(/[\\\\/]/).at(-1),'<edition>');
  stamp.update(String(line.length)+':'+line);
}
console.log(JSON.stringify({count:rows.length,stamp:stamp.digest('hex')}));
"""
    )


def probe(work, reference, base, ed, measure, folder):
    require(
        not work.resolve().is_relative_to(ROOT.resolve()) and ed in ("base", "shared"),
        "external only",
    )
    work.mkdir(exist_ok=True, parents=True)
    path = optimize(work, base) if ed == "shared" else base
    verify_bundle(path, path.name)
    play = work / "watch.mjs"
    play.write_text(witness() if measure else posts.road_drivers.driver("field"))
    original = json.loads(reference.read_bytes())
    require(
        original["runner"] == digest(posts.road_drivers.driver("field"))
        and original["program"] == base.name,
        "wrong comparison",
    )
    import os

    start = time.perf_counter()
    job = subprocess.run(
        [
            "node",
            "--v8-pool-size=1",
            str(play),
            str(path),
            json.dumps(original["spec"]),
        ],
        capture_output=True,
        check=False,
        timeout=900,
        env={**os.environ, "CONTACT_CONTROL": "continue"},
    )
    duration = time.perf_counter() - start
    require(job.returncode == 0, job.stderr.decode(errors="replace")[:600])
    rows = list(map(json.loads, job.stdout.splitlines()))
    require(
        len(rows) == 1 + int(measure)
        and rows[0]
        == {k: v for k, v in original.items() if k not in ("program", "runner")},
        "behavioral drift",
    )
    result = {
        "edition": ed,
        "verified": measure,
        "script": path.name,
        "view": digest(rows[0]),
        "seconds": duration,
        "audit": rows[1] if measure else None,
    }
    (folder / "result.json").write_bytes(encode(result))
    print(result, flush=True)


if __name__ == "__main__":
    base = Path(sys.argv[1])
    case = Path(sys.argv[2])
    directory = Path(sys.argv[3])
    probe(directory, case, base, sys.argv[4], sys.argv[5] == "check", directory)
