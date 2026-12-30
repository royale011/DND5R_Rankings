"""2D legacy timing fixture. Reuse validated values, retaining every action and every time tick."""

import gzip
import json
import sys
import time
from pathlib import Path

from strength.adventure import capacity_report as prior
from strength.adventure import cove_trials as cove
from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import install, opened, seal
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT, checksum

HERE = Path(__file__).parent


def build(base, out):
    verify_bundle(base / cove.ADDRESS, cove.ADDRESS)
    verify_bundle(base / cove.NATIVE, cove.NATIVE)
    require(not out.resolve().is_relative_to(ROOT.resolve()), "outside repository")
    out.mkdir(exist_ok=True, parents=True)
    native = opened(base / cove.NATIVE)
    road = opened(base / cove.ADDRESS)
    source = cove.NODE.with_name("last_tree.mjs")
    native["adventure/last_tree.mjs"] = source.read_bytes()
    head = b"import {lastTree} from './last_tree.mjs';\n"
    for key in ("native_payments", "casting_inventory"):
        ref = "adventure/" + key + ".mjs"
        native[ref] = head + native[ref]
    install(
        native,
        "adventure/casting_inventory.mjs",
        [
            (
                "const view=Object.freeze({read:()=>copy(projection(id)),",
                "const rememberInventory=lastTree(copy);const view=Object.freeze({read:()=>rememberInventory(projection(id)),",
            )
        ],
    )
    install(
        native,
        "adventure/native_payments.mjs",
        [
            (
                "  function snapshot(){",
                """  const remember=lastTree(([nonce,epoch,accessRevision,inventoryRevision,body])=>{
    const state=structuredClone(body);
    return {state,inventoryRevision,version:digest([nonce,epoch,accessRevision,inventoryRevision,state])};
  });
  function snapshot(){""",
            ),
            ("const state=structuredClone({hp:a.hp", "const body={hp:a.hp"),
            (
                """inventory:visibleInventory});
    return {state,inventoryRevision,version:digest([nonce,epoch,access().revision,inventoryRevision,state])};""",
                "inventory:visibleInventory};return remember([nonce,epoch,access().revision,inventoryRevision,body]);",
            ),
        ],
    )
    # Freshness, masks and permitted recipients are resolved on every request.
    # Only a previously sanitized row can serve as its own key.
    install(
        native,
        "adventure/information.mjs",
        [
            (
                "function copy(x) {",
                """const cleaned=new WeakSet(),decisions=new WeakMap();
function copy(x){
  if(cleaned.has(x))return x;
  const result=clean(x);
  if(result!==null&&typeof result==='object')cleaned.add(result);
  return result;
}
function clean(x) {""",
            ),
            (
                "function decisionFact(f) {",
                "function decisionFact(f) {if(decisions.has(f))return decisions.get(f);",
            ),
            (
                "return {...visible,provenance:reported};",
                "const row=copy({...visible,provenance:reported});if(cleaned.has(f))decisions.set(f,row);return row;",
            ),
        ],
    )
    backend = seal(out, native)
    # Bind both own-turn imports and their evidence to the same actor class.
    token = "own-turn-binding.mjs"
    require(road[token].count(cove.NATIVE.encode()) == 3, "unknown owner")
    road[token] = road[token].replace(cove.NATIVE.encode(), backend.name.encode())
    info = json.loads(road["storm.json"])
    require(info["native"] == cove.NATIVE, "changed inventory")
    road["storm.json"] = encode({**info, "native": backend.name})
    code = "session.mjs"
    road[code] = b"import {isDeepStrictEqual as sameTree} from 'node:util';\n" + road[code]
    install(
        road,
        code,
        [
            (
                "function data(x) {",
                """const sanitized=new WeakSet();
function data(x){
  if(sanitized.has(x))return x;
  const out=plainData(x);
  if(out!==null&&typeof out==='object')sanitized.add(out);
  return out;
}
function plainData(x) {""",
            ),
            (
                "return Object.freeze(Object.fromEntries(Object.keys(x).sort().map(k => [k, data(x[k])])));",
                """const keys=Object.keys(x).sort();
  if(keys.includes('__proto__'))return Object.freeze(Object.fromEntries(keys.map(k=>[k,data(x[k])])));
  const out={};
  for(const k of keys)out[k]=data(x[k]);
  return Object.freeze(out);""",
            ),
            (
                """  #snapshot(id) {
    const s = data(callback(this.#actor(id).io, 'snapshot')());""",
                """  #snapshots = new Map();
  #snapshot(id) {
    const live=callback(this.#actor(id).io,'snapshot')();
    const old=this.#snapshots.get(id);
    if(old&&live?.version===old.version&&sameTree(live,old))return old;
    const s=data(live);""",
            ),
            (
                "    return s;\n  }\n  #all()",
                "    this.#snapshots.set(id,s);return s;\n  }\n  #all()",
            ),
            (
                "  position(id) { return data({...this.#ledger.get(id), at: this.#place(this.#ledger, id)}); }",
                """  #where = null;
  position(id){
    if(this.#where?.ledger!==this.#ledger)this.#where={ledger:this.#ledger,byId:new Map()};
    const cache=this.#where.byId;
    if(!cache.has(id))cache.set(id,data({...this.#ledger.get(id),at:this.#place(this.#ledger,id)}));
    return cache.get(id);
  }""",
            ),
        ],
    )
    return seal(out, road), backend


def witness(out):
    # Never normalize the version of a character, a spell or a source.
    # Only the two actual sealed program addresses differ.
    program = cove.NODE.read_text()
    marker = "  const trail=s.session.audit();"
    require(program.count(marker) == 1, "driver changed")
    path = out / "witness.mjs"
    path.write_text(
        "import {createHash} from 'node:crypto';\n"
        + program.replace(
            marker,
            marker
            + """
  const stamp=createHash('sha256');
  for(const e of trail){
    const bytes=JSON.stringify(e).replaceAll(folder.split('/').at(-1),'<driver>').replaceAll(process.argv[4],'<backend>');
    stamp.update(String(bytes.length)+':'+bytes);
  }
  console.log(JSON.stringify([trail.length,stamp.digest('hex')]));""",
        )
    )
    return path


def run(base, out):
    require(not out.exists(), "new results")
    pair = build(base, out)
    drivers = (cove.NODE, witness(out))
    prior_rows = json.loads(gzip.decompress((prior.PUBLIC / "timing.json.gz").read_bytes()))[
        "native"
    ]["linux16"]["2D"]["items"]
    require(len(prior_rows) == 16, "incomplete source")
    samples = cove.cases()[:64]
    series = []
    for detail, fast in (
        (True, True),
        (True, False),
        (False, False),
        (False, True),
        (False, True),
        (False, False),
    ):
        main, native = pair if fast else (base / cove.ADDRESS, base / cove.NATIVE)
        for folder in (main, native):
            verify_bundle(folder, folder.name)
        script = drivers[int(detail)]
        jobs = [
            Job(
                str(i),
                [
                    "node",
                    "--v8-pool-size=1",
                    str(script),
                    str(main),
                    encode(samples[4 * i : 4 * i + 4]).decode(),
                    native.name,
                ],
                timeout=220,
                env={"UV_THREADPOOL_SIZE": "1"},
            )
            for i in range(16)
        ]
        t = time.perf_counter()
        result = run_jobs(jobs, 16)
        elapsed = time.perf_counter() - t
        rows = []
        for i, (worker, ref) in enumerate(zip(result, prior_rows, strict=True)):
            require(
                worker.key == str(i)
                and worker.exitcode == 0
                and not worker.stdout_truncated
                and not worker.timed_out
                and not worker.error,
                (i, worker.stderr.decode(errors="replace")[-450:]),
            )
            lines = list(map(json.loads, worker.stdout.splitlines()))
            proofs = lines[::2] if detail else []
            trials = lines[1::2] if detail else lines
            require(
                len(proofs) == (4 if detail else 0)
                and len(trials) == 4
                and digest(trials) == ref["result"],
                "2D different return",
            )
            for k, item in enumerate(trials):
                cove.check(samples[i * 4 + k], item)
            rows.append([i, round(worker.elapsed, 6), digest(trials), proofs])
        print("cove", detail, fast, elapsed, flush=True)
        if detail and series:
            for new, old in zip(rows, series[0]["rows"], strict=True):
                require(new[3] == old[3], ("2D event drift", old[0], new[3][:1], old[3][:1]))
        series.append(
            {
                "program": main.name,
                "backend": native.name,
                "fast": fast,
                "audit": detail,
                "driver": checksum(script),
                "seconds": round(elapsed, 6),
                "rows": rows,
            }
        )
        (out / "time.json").write_bytes(
            encode({"source": digest(samples), "rankEligible": False, "runs": series})
        )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:3]))
