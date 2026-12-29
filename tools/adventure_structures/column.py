"""Verify the actual 4C transfer chain with the same session, cases and controller."""

import json
import sys
import time
from pathlib import Path

from milestones import replace
from strength.adventure.aid_edition import seal
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from strength.adventure.verified_bytes import read_edition as opened

HERE = Path(__file__).parent
SOURCE = "544d2da79402ffcff4e974148cf0b9105b8ef70e3a00a862115f372a12a1bfb3"
MODES = ("base", "snapshot", "sparse", "tiny", "direct")


def session(s):
    s = (HERE / "ledger.inc").read_text() + s
    s = replace(
        s,
        "function data(x) {",
        """function data(x){
  if(!snapshots)return copyValue(x);
  if(x===null||typeof x==='string'||typeof x==='boolean'||Number.isFinite(x)||proven.has(x))return x;
  return immutable(copyValue(x));
}
function copyValue(x) {""",
    )
    s = replace(
        s,
        "  return Object.freeze(Object.fromEntries(Object.keys(x).sort().map(k => [k, data(x[k])])));",
        """  if(snapshots){
    const keys=Object.keys(x).sort();
    if(!keys.includes('__proto__')){
      const v={};
      for(const key of keys)v[key]=data(x[key]);
      return Object.freeze(v);
    }
  }
  return Object.freeze(Object.fromEntries(Object.keys(x).sort().map(k => [k, data(x[k])])));""",
    )
    s = replace(
        s,
        "    this.#ledger = index([",
        """    if(small&&this.#actors.size===4)this.#actors=new Four(this.#actors);
    this.#ledger = index([""",
    )
    s = replace(
        s,
        "    for (const e of this.#ledger.values()) {",
        """    if(sparse)this.#ledger=new SlotLedger(this.#ledger);
    for (const e of this.#ledger.values()) {""",
    )
    s = replace(
        s,
        "  #positions() { return data([...this.#ledger.keys()].map(id => this.position(id))); }",
        "  " + (HERE / "positions.inc").read_text(),
    )
    s = replace(
        s,
        "  position(id) { return data({...this.#ledger.get(id), at: this.#place(this.#ledger, id)}); }",
        """  position(id) {
    if(snapshots&&this.#published&&this.#slots.has(id))return this.#published[this.#slots.get(id)];
    return this.#row(id);
  }""",
    )
    s = replace(
        s,
        "    const next = new Map(this.#ledger);",
        "    const next = sparse?new SlotLedger(this.#ledger):new Map(this.#ledger);",
    )
    s = replace(
        s,
        "        const moving = new Set();\n        for (const entity of next.values()) {",
        """        const simple=sparse&&next.held===0;
        const moving=simple?roots:new Set();
        if(!simple)for (const entity of next.values()) {""",
    )
    s = replace(
        s,
        "    const seen = new Set();\n    while (e.holder !== null) {",
        """    if(snapshots&&e.holder===null)return e.zone;
    const seen = new Set();
    while (e.holder !== null) {""",
    )
    s = replace(
        s,
        "if (this.#verification) for (const [id, row] of next) {",
        "if (this.#verification) for (const [id, row] of (sparse?next.changed(this.#ledger):next)) {",
    )
    return replace(s, "      this.#ledger = next;", "      this.#update(next,changes);")


def setup(root):
    original = root / SOURCE
    fs = opened(original)
    params = json.loads(fs["column.json"])
    parent = opened(root / params["parent"])
    parent["session.mjs"] = session(parent["session.mjs"].decode()).encode()
    parent["evacuation_t5.mjs"] = replace(
        parent["evacuation_t5.mjs"].decode(),
        "at=id=>session?session.position(id).at:BANK",
        "at=id=>session?session.zoneOf(id):BANK",
    ).encode()
    # The grant/history evidence and initial inventory come from the original
    # episode, not the new program image. They are part of the Actor version.
    name = "evacuation_t5.mjs"
    parent[name] = replace(
        parent[name].decode(),
        "const sourceRef=address+'#surveyed-T5-episode'",
        f"const sourceRef='{params['parent']}#surveyed-T5-episode'",
    ).encode()
    params["parent"] = seal(root, parent).name
    fs["column.json"] = encode(params)
    drive = fs["continuity_column.mjs"].decode().split("const [q,fastFirst]=")[0]
    drive = replace(
        drive, "JSON.stringify([a.session.verificationHeader(),history,r])", "raw"
    )
    drive = replace(
        drive,
        "return {meter,events:history.length,",
        """const raw=JSON.stringify([a.session.verificationHeader(),history,r])
    .replaceAll(process.argv[3],process.argv[4]).replaceAll(process.argv[5],process.argv[6]);
  return {meter,events:history.length,""",
    )
    fs["measure.mjs"] = (
        drive
        + """
import {writeFileSync} from 'node:fs';
const {q:question}=JSON.parse(process.env.TRIAL_CASE);
writeFileSync(process.argv[2],JSON.stringify(replay(question,true)),{flag:'wx'});
"""
    ).encode()
    return seal(root, fs)


def single(root, mode, nums, out, profile=False):
    require(mode in MODES and not out.exists(), "new trial")
    cases = json.loads((root / "delivery.json").read_bytes())["observed"]
    original = json.loads(
        (ROOT / "docs/work-notes/panel-20261229/waits.json").read_bytes()
    )
    require(original["program"] == SOURCE and len(cases) == 20, "different runtime")
    out.mkdir()
    runner = setup(root)
    tasks = []
    for i in nums:
        q = cases[i]["q"]
        argv = ["node", "--v8-pool-size=1"]
        if profile:
            argv += [
                "--cpu-prof",
                "--cpu-prof-interval=400",
                "--cpu-prof-dir=" + str(out),
                "--cpu-prof-name=" + str(i) + ".cpuprofile",
            ]
        argv.extend(
            [
                str(runner / "measure.mjs"),
                str(out / f"{i}.json"),
                runner.name,
                SOURCE,
                json.loads((runner / "column.json").read_bytes())["parent"],
                json.loads((root / SOURCE / "column.json").read_bytes())["parent"],
            ]
        )
        tasks.append(
            Job(
                str(i),
                argv,
                env={
                    "UV_THREADPOOL_SIZE": "1",
                    "TRIAL_CASE": json.dumps({"mode": mode, "q": q}),
                },
                timeout=300,
            )
        )
    started = time.perf_counter()
    results = run_jobs(tasks, min(16, len(nums)))
    duration = time.perf_counter() - started
    rows = []
    for r in results:
        require(
            not r.exitcode and not r.error and not r.timed_out,
            r.stderr.decode(errors="replace")[-640:],
        )
        i = int(r.key)
        v = json.loads((out / f"{i}.json").read_bytes())
        meta = v.pop("meter")
        require(
            v.pop("log") == original["rows"][i]["log"]
            and v.pop("events") == original["rows"][i]["events"]
            and v == cases[i],
            ("history changed", mode, i),
        )
        require(
            all(meta[k] == original["rows"][i]["b"][k] for k in ("visits", "skipped")),
            "different waits",
        )
        rows.append([i, meta["ms"], r.elapsed])
    doc = {
        "program": runner.name,
        "mode": mode,
        "seconds": duration,
        "profile": profile,
        "records": sorted(rows),
        "rankEligible": False,
    }
    (out / "timing.json").write_bytes(encode(doc))
    print(
        mode,
        len(nums),
        round(duration, 3),
        round(sum(r[1] for r in rows) / 1000, 3),
        flush=True,
    )


if __name__ == "__main__":
    root, out = map(Path, sys.argv[1:3])
    if sys.argv[3] == "setup":
        print(setup(root))
    else:
        single(
            root,
            sys.argv[3],
            [int(v) for v in sys.argv[4].split(",")],
            out,
            "profile" in sys.argv,
        )
