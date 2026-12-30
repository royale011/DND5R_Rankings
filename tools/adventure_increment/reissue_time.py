"""Tag the actual JS branch, not a guess based on a card name."""

import json, sys, subprocess, hashlib
from pathlib import Path
from time import perf_counter_ns
from strength.adventure.validation import encode
from strength.adventure.chain_catalog import require
from totals import rolls
from reissue import stamp


def run(root, data, output):
    [kernel] = (root / "damage-work/kernels").glob("*/simulate.mjs")
    require(
        not output.exists() and kernel.resolve().is_relative_to(Path("/tmp")),
        "temporary input",
    )
    raw = kernel.read_text()
    require(
        hashlib.sha256(raw.encode()).hexdigest()
        == "56a2b12bf1e0c8c385be35cb2d0f14ae256274db3271bbc619da3bfeb58f81b3",
        "version",
    )
    hooks = (
        raw.replace(
            "function exact(job,e,rounds){",
            "let branch;function exact(job,e,rounds){branch='exact';",
        )
        .replace("function sim(job) {", "function sim(job) {branch='sample';")
        .replace(
            "if(!plan.length)return job.actorReport?",
            "if(!plan.length)branch='empty'; if(!plan.length)return job.actorReport?",
        )
    )
    tail = """import {readFileSync as ledger} from 'node:fs';
    for(const line of ledger(process.argv[2],"utf8").trimEnd().split('\\n')){
      const [key,trials,seed,obj]=JSON.parse(line);
      const at=process.hrtime.bigint();
      const [r]=evaluate({jobs:[obj],trials,seed});
      const elapsed=Number(process.hrtime.bigint()-at);
      process.stdout.write(JSON.stringify([key,r,branch,Number(at),elapsed])+'\\n');
    }"""
    script = kernel.with_name("timed-branch.mjs")
    script.write_text(
        hooks[: hooks.index('if(process.argv.includes("--stream"))')] + tail
    )
    old = rolls(root)
    start = perf_counter_ns()
    with output.with_suffix(".raw").open("xb") as stream:
        subprocess.run(["node", str(script), str(data)], stdout=stream, check=True)
    end = perf_counter_ns()
    observed = []
    with output.with_suffix(".raw").open() as f, data.open() as g:
        for l, t in zip(f, g, strict=True):
            h, result, branch, clock, ns = json.loads(l)
            k, n, seed, item = json.loads(t)
            require(
                branch in ("exact", "sample", "empty")
                and h == k
                and bytes.fromhex(k) == stamp(item, n, seed)
                and encode(result) == encode(json.loads(old[bytes.fromhex(k)])),
                "different native result",
            )
            observed.append([k, branch, clock, ns])
    require(
        len(old) == len(observed) == len(set(t[0] for t in observed)) == 20213,
        "missing",
    )
    output.write_bytes(encode(dict(times=observed, start=start, end=end)))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]))
