"""4C. Reconsider the speaker, replay the authorisation and all price checks.
Do not assume that two equal prices imply the same remaining resources.
"""

import sys
import time
from pathlib import Path

import after_offer
import bridge
import drivers
import ledger
import play
from assemble import edit

from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs


def prepare(root, folder):
    original = root / "cases/4C" / bridge.BASE["camp"]
    raw = after_offer.script(original, folder)
    src = edit(
        raw.read_text(),
        "const { total, faces, ...rest } = row;",
        "const { total, faces, die=0, ...rest } = row;",
    )
    src = edit(
        src, "+ row.modifier - 2 * row.exhaustion);", "+ row.modifier - 2 * row.exhaustion+die);"
    )
    src = edit(
        src,
        "const key = JSON.stringify([",
        """const remaining=12-Number(price.die&&price.success||false);
  const key=JSON.stringify([remaining,""",
    )
    tail = src.index("for (const q of JSON.parse(process.argv[2]))")
    text = (
        drivers.EMIT
        + src[:tail]
        + """
const delta=await import(pathToFileURL(join(root,'..',address[1],'choice.mjs')));
for(const {q,die,file} of JSON.parse(process.argv[2])){
  delta.begin('team',q.seed,12,die);
  const [record,proof,owner,hit]=execute({term:'bargain',spokesperson:'rogue',feet:60,seed:q.seed});
  const journal=delta.close();
  assert.equal(journal.tests[0][3].team,'rogue');
  assert.equal(journal.remaining,12-Number(record.price.die&&record.price.success||false));
  send(file,{q,record,proof,journal,owner,hit});
}
"""
    )
    raw.write_text(text)
    return raw


def run(root, fast, out, reverse):
    ledger.check_space(out)
    out.mkdir()
    start = time.perf_counter()
    rows = play.read(root / "catalog.json")
    key = ledger.key(root, rows, "4C")
    pin = play.read(fast / "4C/binding.json")["entry"]
    bank = ledger.load(root, "4C", fast / "4C/bank", pin, key)
    work, refs = ledger.plan(rows, "4C", "team", bank, ledger.PAIR)
    driver = prepare(root, out)
    tasks = []
    items = []
    # Two disjoint resource histories. Break the queue into small groups
    # with no cross-start ownership and preserve the original d20 × d12 masses.
    for label in ("old", "camp"):
        tests = [r for r in work if rows[r[0]]["request"]["start"] == label]
        if reverse:
            tests.reverse()
        chunks = [[] for _ in range(8)]
        for k, x in enumerate(tests):
            chunks[k % 8].append(x)
        for batch in chunks:
            p = root / rows[batch[0][0]]["unit"]
            req = []
            for i, m, f in batch:
                require(root / rows[i]["unit"] == p, "mixed editions")
                path = ledger.file(out, i, m, f)
                req.append({"q": rows[i]["request"], "die": f, "file": str(path)})
                items.append([i, f])
            tasks.append(
                Job(
                    str(len(tasks)),
                    [
                        "node",
                        "--v8-pool-size=1",
                        str(driver),
                        encode(req).decode(),
                        str(p),
                        encode(bridge.index(p)).decode(),
                        "audit",
                        "group",
                    ],
                    timeout=120,
                )
            )
    ready = time.perf_counter()
    outcomes = run_jobs(tasks, 16)
    for r in outcomes:
        require(
            not (r.error or r.timed_out or r.exitcode or r.stdout_truncated),
            r.stderr.decode()[-1100:],
        )
    timing = time.perf_counter()
    counts = 0
    for i, m, f in work:
        result = play.data(ledger.file(out, i, m, f))
        counts += result["hit"]
        require(result["q"] == rows[i]["request"], "input changed")
    done = time.perf_counter()
    summary = {
        "key": key,
        "reverse": reverse,
        "seconds": done - start,
        "execute": timing - ready,
        "active": [v.elapsed for v in outcomes],
        "count": len(work),
        "shared": counts,
        "inherited": refs,
        "order": items,
        "rankEligible": False,
    }
    (out / "index.json").write_bytes(encode(summary))
    print(round(done - start, 4), len(refs), len(work), counts, flush=True)


if __name__ == "__main__":
    base = Path(sys.argv[1])
    for i in (0, 1):
        run(base, base / "fast", base / (sys.argv[2] + str(i)), bool(i))
