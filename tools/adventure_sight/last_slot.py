"""Separate the loss of a later spell from any accidental shift of another turn's die stream."""

import sys
from pathlib import Path

import batch
import bench
import invalidate
import play
import receipts

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import digest, encode
from strength.storage import checksum


def package(src, out):
    require(checksum(src / "setup.json") == invalidate.VERIFIED, "different control")
    batch.check(out)
    out.mkdir()
    m = bench.load(src / "setup.json")
    (name,) = m["units"].keys()
    raw = opened(src / m["units"][name])
    key = "adventure/formation.mjs"
    text = bench.edit(
        raw[key].decode(),
        "  const s={site,arm,seed,rolls:0",
        "  audit.length=0;const s={site,arm,seed,rolls:0",
    )
    text = bench.edit(
        text,
        "        return word/4294967296;",
        """        if(tag.startsWith('turn/'))audit.push([tag,pool,i,word]);
        return word/4294967296;""",
    )
    raw[key] = ("export const audit=[];\n" + text).encode()
    key = "adventure/steading_turns.mjs"
    raw[key] = bench.edit(
        raw[key].decode(),
        "  if(!eligible(r)||r.actor.slotTurn)return false;",
        """  if(!eligible(r)||r.actor.slotTurn)return false;
  if(r.pc===1&&process.env.HOLD_LAST==='yes'&&r.actor.slots.reduce((x,y)=>x+y,0)===1)return false;""",
    ).encode()
    m["units"][name] = seal(out, raw).name
    old = src / "3A.mjs"
    require(checksum(old) == m["driver"]["3A"], "different comparison")
    driver = bench.edit(
        old.read_text(),
        "const seat=await load('seat');",
        "const {audit}=await load('formation');const seat=await load('seat');",
    )
    driver = bench.edit(
        driver, "entry,duty:reg.handoff()", "entry,duty:reg.handoff(),audit"
    )
    (out / "3A.mjs").write_text(driver)
    m["driver"]["3A"] = checksum(out / "3A.mjs")
    (out / "setup.json").write_bytes(encode(m))


def outcome(row):
    r = row["value"]["record"]
    return {
        "id": row["id"],
        "order": row["duty"],
        "entry": row["entry"],
        "aid": [v for v in r["treatment"]["aided"] if v[0] >= 9748],
        "paid": [v for v in r["treatment"]["fees"] if 9748 <= v[0] < 9760 and v[3] > 0],
        "end": r["report"]["actors"],
        "values": receipts.road_value(r),
        "gone": r["report"]["forces"][1]["passed"],
    }


def dice(row):
    entries = row.pop("audit")
    tokens = {(t, p, i): x for t, p, i, x in entries}
    require(len(tokens) == len(entries) and len(tokens) > 0, "ambiguous dice")
    return tokens


def exercise(root, cache):
    src = root / "spare-system"
    package(root / "h4", src)
    tests = [
        ((i,), (w, h, 0, 0)) for w in (0, 3) for i in (500, 510, 514) for h in (0, 1)
    ]
    for kind in ("free", "reserve"):
        bench.execute(
            cache,
            src,
            root / kind,
            "3A",
            "Cleric",
            tests,
            per=1,
            options={"ACT0": "mage", "HOLD_LAST": "yes" if kind == "reserve" else "no"},
        )
    summary = []
    for ids, h in tests[::2]:
        i = ids[0]
        other = (h[0], 1, 0, 0)
        pairs = []
        streams = []
        for hand, tag in ((h, "free"), (other, "free"), (other, "reserve")):
            row = play.data(batch.file(root / tag, i, hand))
            streams.append(dice(row))
            if tag == "free":
                require(
                    row == play.data(batch.file(root / "t4", i, hand)),
                    "diagnostic altered event",
                )
            pairs.append(outcome(row))
        common = streams[0].keys() & streams[1].keys() & streams[2].keys()
        require(
            common
            and all(streams[0][k] == streams[1][k] == streams[2][k] for k in common),
            "moved shared dice",
        )
        summary.append(
            {
                "i": i,
                "wizard": h[0],
                "common": len(common),
                "wordProof": digest([[*k, streams[0][k]] for k in sorted(common)]),
                "arms": pairs,
                "rankEligible": False,
            }
        )
    verify(summary)
    (root / "fixed-turns.json").write_bytes(encode(summary))
    print("complete", flush=True)


def verify(data):
    require(
        [(q["i"], q["wizard"]) for q in data]
        == [(i, w) for w in (0, 3) for i in (500, 510, 514)],
        "missing controls",
    )
    for record in data:
        a, b, c = record["arms"]
        require(
            a["entry"] == b["entry"] == c["entry"]
            and record["common"] > 0
            and not record["rankEligible"],
            "different start",
        )
        if record["i"] == 514 and record["wizard"] == 3:
            require(
                a["id"] == c["id"] != b["id"]
                and a["values"][3] == 100
                and b["values"][3] == 55
                and c["end"] == a["end"],
                "later outcome",
            )
            require(
                a["aid"][0] == [9754, "wizard", 6, 0, 32]
                and not b["aid"]
                and b["gone"] == ["u11-ogre-04"],
                "different rescue",
            )
        else:
            require(b == c, "another change")


if __name__ == "__main__":
    exercise(*map(Path, sys.argv[1:]))
