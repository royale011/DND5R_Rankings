"""Verify 4C with a separate paid option to assist. Keep each outcome's original probability."""

import sys
import time
from collections import Counter
from pathlib import Path

import branch
import bridge
import ledger
import library
import play
import review
import settled
from junction import edit, safety

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs
from strength.storage import checksum

HERE = Path(__file__).parent


def prepare(cache, root):
    safety(root)
    root.mkdir()
    table, _ = library.validate(cache, "4C", branch.CACHE)
    folder = root / "runners"
    folder.mkdir()
    names = {}
    for key in sorted({r["unit"] for r in table if r["day"] == "4C"}):
        src = cache / key
        row = opened(src)
        config = play.read(src / "column.json")
        previous = config["parent"]
        parent = src.parent / previous
        pack = opened(parent)
        base = play.read(parent / "t5.json")["base"]
        if not (folder / base).exists():
            require(
                seal(folder, opened(parent.parent / base)).name == base,
                "different party",
            )
        code = pack["evacuation_t5.mjs"].decode()
        code = edit(
            code,
            "  speech('bargain',",
            (HERE / "assist.inc").read_text() + "\n  speech('bargain',",
        )
        code = edit(
            code,
            "...(adv.Persuasion?[dice.die(20)]:[])",
            "...(adv.Persuasion?[dice.die(20)]:assist(ctx.actorId)?[delta.second()]:[])",
        )
        pack["evacuation_t5.mjs"] = code.encode()
        pack["choice.mjs"] += b"""
let extra=null;
export function arm(d20){assert(Number.isSafeInteger(d20)&&d20>=0&&d20<=20);extra=d20;}
export function second(){assert(extra);const n=extra;extra=null;return n;}
"""
        config["parent"] = seal(folder, pack).name
        row["column.json"] = encode(config)
        row["evacuation_column.mjs"] = row["evacuation_column.mjs"].replace(
            previous.encode(), config["parent"].encode()
        )
        names[key] = seal(folder, row).name
    main = settled.prepare(cache, root)
    driver = main.read_text()
    driver = edit(
        driver,
        "let window=false;",
        """let window=false;
    if(allowHelp&&a.session.view('cleric').attempts.some(h=>h.kind==='offer-help')){
      a.window();window=true;
      const c=controllers[1];
      const help=c.candidates().find(h=>h.kind==='offer-help');
      assert(help&&help.target===a.session.view('cleric').observation.briefing.authorizer);
      busy.set('cleric',c.execute(help).due);
    }""",
    )
    driver = edit(
        driver,
        "assert.equal(faces.length, 1);",
        "assert.equal(faces.length,allowHelp?2:1);",
    )
    driver = edit(
        driver,
        "  assert.equal(!!price, term === 'bargain');",
        """  assert.equal(!!price,term==='bargain');
  const aid=prefix.filter(e=>e.adapterId==='offer-help'&&e.type==='completion');
  assert.equal(aid.length,Number(allowHelp));
  assert.equal(price.faces.length,allowHelp?2:1);
  if(allowHelp){
    const h=aid[0],tick=prefix.find(e=>e.adapterId==='bargain'&&e.type==='completion');
    assert(h.at<tick.at && h.actorId==='cleric' && h.channel==='main');
    assert.equal(h.information[0].target,spokesperson);
    assert.equal(tick.actorId,spokesperson);
  }""",
    )
    driver = (
        driver[: driver.index("for(const {q,die,file} of JSON.parse(process.argv[2]))")]
        + (HERE / "negotiation.inc").read_text()
    )
    main.write_text("import {readFileSync as get} from 'node:fs';\n" + driver)
    (root / "ids.json").write_bytes(encode({"map": names, "driver": checksum(main)}))


def cartesian(rows, mode, helped, quick=False):
    tasks = {}
    for i in range(516, 556):
        if quick and i not in (516, 535, 536, 555):
            continue
        q = rows[i]["request"]
        for face in (
            range(1, 21) if helped and not quick else (1, 20) if helped else (0,)
        ):
            for die in (
                range(1, 13)
                if mode == "team" and not quick
                else (1, 12)
                if mode == "team"
                else (1,)
            ):
                tasks.setdefault(rows[i]["unit"], []).append(
                    {"q": q, "slot": i, "face": face, "die": die, "mode": mode}
                )
    return tasks


def run(cache, root, mode, style, method, quick=False):
    require(
        style in ("support", "alone")
        and mode in ("parent", "orders", "team", "fixed")
        and method in ("direct", "share", "reverse"),
        "unknown scope",
    )
    safety(root)
    meta = play.read(root / "ids.json")
    code = root / "run.mjs"
    require(checksum(code) == meta["driver"], "controller changed")
    rows, _ = library.validate(cache, "4C", branch.CACHE)
    groups = cartesian(rows, mode, style == "support", quick)
    dst = root / f"{mode}-{style}-{method}{'-probe' if quick else ''}"
    dst.mkdir()
    tasks = []
    for unit, group in sorted(groups.items()):
        if method == "reverse":
            group.reverse()
        p = root / "runners" / meta["map"][unit]
        ident = bridge.index(p)
        stride = 40 if method == "direct" and len(group) > 1000 else 8
        for k in range(min(stride, len(group))):
            parts = group[k::stride]
            tag = str(len(tasks))
            file = dst / (tag + ".gz")
            raw = dst / (tag + ".json")
            raw.write_bytes(encode(parts))
            tasks.append(
                Job(
                    tag,
                    [
                        "node",
                        "--v8-pool-size=1",
                        str(code),
                        str(raw),
                        str(p),
                        encode(ident).decode(),
                        "audit",
                        "alone" if method == "direct" else "group",
                        style,
                        str(file),
                    ],
                    timeout=620,
                    env={"UV_THREADPOOL_SIZE": "1"},
                )
            )
    start = time.monotonic()
    replies = run_jobs(tasks, 16)
    wall = time.monotonic() - start
    entries = []
    for r in replies:
        require(
            not r.error and not r.exitcode and not r.timed_out,
            (r.key, r.stderr.decode(errors="replace")[-1080:]),
        )
        entries.extend(play.data(dst / (r.key + ".gz")))
    _, expected = review.index(review.load(review.DEST))
    out = []
    counts = Counter()
    for i, f, g, data, owner, hit in sorted(entries):
        if style == "alone":
            h, j, _, _ = expected[i, mode, g if mode == "team" else 1]
            require(
                ledger.identify(data) == h and j == data["journal"],
                ("different historical episode", i, g),
            )
        require(rows[i]["request"] == data["q"], "wrong seed")
        out.append([i, f, g, digest(data)])
        counts["hits"] += hit
        counts["delivered"] += data["record"]["delivered"]
        counts["success"] += int(data["record"]["price"]["success"])
    result = {
        "mode": mode,
        "style": style,
        "method": method,
        "seconds": wall,
        "jobs": [o.elapsed for o in replies],
        "n": len(entries),
        "stamp": digest(out),
        "rankEligible": False,
        "totals": counts,
    }
    print(
        result["n"],
        style,
        mode,
        method,
        round(wall, 3),
        counts,
        result["stamp"][:14],
        flush=True,
    )
    (dst / "result.json").write_bytes(encode(result))


if __name__ == "__main__":
    q, r = map(Path, sys.argv[1:3])
    if sys.argv[3] == "setup":
        prepare(q, r)
    else:
        run(q, r, *sys.argv[3:6], quick=len(sys.argv) > 6)
