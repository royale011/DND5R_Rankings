"""Check quoted price versus accepted passengers and surviving guard groups. No extra credit."""

import sys
from pathlib import Path

from milestones import replace

from strength.adventure import continuity_column as column
from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import encode


def seats(root):
    root.mkdir(exist_ok=True)
    stock = column.build(root, True)
    doc = opened(stock)
    script = doc["continuity_column.mjs"].decode()
    # The player does not see any future roll. Only the capacity is varied.
    script = replace(
        script,
        "openColumn({seed,authorizer:",
        "openColumn({capacity:q.capacity,alternateCapacity:q.alternate,seed,authorizer:",
    )
    check = "assert.ok(ids.length===8 && new Set([...ids,...r.eaten,...r.accepted.delivered]).size===1008 && r.closed);"
    script = replace(
        script,
        check,
        """const arrived=new Set(r.accepted.delivered),dead=new Set(r.eaten);
  const others=r.position.filter(b=>!arrived.has(b.id)&&!dead.has(b.id));
  assert.ok(ids.length===8&&r.closed&&r.position.length===1000&&new Set(r.position.map(b=>b.id)).size===1000);
  assert.ok(r.position.every(b=>b.alive===!dead.has(b.id)));
  assert.ok(new Set([...ids,...r.eaten,...r.accepted.delivered,...others.map(b=>b.id)]).size===1008);
  assert.equal(paid+delivered+others.length,1000);
  if(q.capacity===1000){"""
        + check
        + """}""",
    )
    script = replace(
        script,
        "price,paid,delivered,guards,debt:",
        """price,paid,delivered,guards,aliveNotAdmitted:others.length,
    guardStatus:r.guards.map(x=>x.safe),crossed:r.crossedT5.length,denied:r.refused.length,
    occupancy:createHash('sha256').update(JSON.stringify(r.position)).digest('hex'),debt:""",
    )
    script = replace(script, "until:t+9600", "until:t+q.seconds")
    script = replace(
        script,
        "guardStatus:r.guards.map(x=>x.safe)",
        "guardStatus:r.guards.map(x=>x.safe),unresolvedZones:others.reduce((m,v)=>{m[v.at]=(m[v.at]??0)+1;return m},{}),locations:r.guards.map(g=>g.members.map(x=>x.at))",
    )
    doc["continuity_column.mjs"] = script.encode()
    runner = seal(root, doc)
    entries = [
        dict(q, capacity=n, alternate=a, seconds=limit)
        for n, a, limit in (
            (1000, 0, 9600),
            (500, 0, 9600),
            (500, 250, 9600),
            (500, 0, 19200),
            (500, 250, 19200),
        )
        for q in column.questions()[1:5]
    ]
    results = column.jobs(
        [*column.NODE, str(runner / "continuity_column.mjs")], entries, 10, 1
    )
    require([r["q"] for r in results] == entries, "partial transfer")
    for r in results:
        require(
            not r["debt"]
            and not r["spellPassengers"]
            and r["paid"] == (250 if r["price"]["success"] else 500)
            and r["delivered"] <= r["q"]["capacity"] + r["q"]["alternate"],
            "wrong contract",
        )
    require(
        all(
            r["price"] == s["price"]
            and r["paid"] == s["paid"]
            and r["opened"] == s["opened"]
            for r, s in zip(results[:4] * 4, results[4:], strict=True)
        ),
        "different negotiations",
    )
    require(
        all(
            r["occupancy"] == s["occupancy"] and r["guardStatus"] == s["guardStatus"]
            for r, s in zip(results[4:12], results[12:], strict=True)
        ),
        "observation still moving",
    )
    return {
        "parent": stock.name,
        "program": runner.name,
        "observed": results,
        "rankEligible": False,
    }


if __name__ == "__main__":
    dest = Path(sys.argv[1])
    a = seats(dest)
    (dest / "delivery.json").write_bytes(encode(a))
    for r in a["observed"]:
        print(r["q"]["capacity"], r["paid"], r["delivered"], r["guards"], r["score"])
