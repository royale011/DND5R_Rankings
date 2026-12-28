"""Test both allocation policies when the same Life effects are already paid."""

import shutil

import boundaries
import branch
import ledger
import play
import trials

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import encode

edit = branch.edit


def prepare(cache, base, dest):
    ledger.check_space(dest)
    dest.mkdir()
    setup = play.read(base / "setup.json")
    boundaries.prepare(cache, dest, dest)
    root = dest / "programs"
    root.mkdir()
    entry = setup["doors"]
    src = base / "programs" / entry["unit"]
    native = play.read(src / "doomvault.json")["native"]
    shutil.copytree(src.parent / native, root / native)
    files = opened(src)
    code = files["choice.mjs"].decode()
    code = edit(
        code,
        "  run.tests=old;",
        """  assert(['team','fixed'].includes(run.mode));
  assert(['team','fixed'].includes(previous.mode)&&previous.mode!==run.mode);
  assert.equal(run.initial,0);
  // At this boundary every earlier trigger is an already resolved heal.
  // A different kind of cost or a choice in between requires a new proof.
  for(let i=0;i<n;i++){
    const [event,at,seen]=old[i];
    const bill=previous.paid[i];
    assert.equal(event,'slot-heal');
    assert.equal(bill.kind,'life');
    assert.equal(bill.at,at);
    assert.equal(bill.cost,0);
    assert.equal(bill.left,0);
    for(const [key,value] of Object.entries(seen))assert.deepEqual(bill[key],value);
    run.paid.push({...bill});
  }
  run.tests=old;""",
    )
    files["choice.mjs"] = code.encode()
    new = seal(root, files)
    (dest / "setup.json").write_bytes(encode({"doors": dict(entry, unit=new.name)}))
    original = (dest / "doors-order.mjs").read_text()
    for mode in ("team", "fixed"):
        text = edit(
            original,
            "assert(!source.prior.paid.length);",
            """assert.equal(source.prior.initial,0);
     assert(!source.result.changed,'cannot hide a second roster');
     assert(source.prior.paid.every(bill=>bill.kind==='life'&&bill.cost===0));""",
        )
        for key in ("'orders'", "/orders.gz", "first.orders"):
            text = edit(text, key, key.replace("orders", mode), 2 if key == "'orders'" else 1)
        (dest / ("doors-" + mode + ".mjs")).write_text(text)


def run(world, out, reverse=False):
    ids = list(range(244, 500))
    if reverse:
        ids.reverse()
    modes = ("team", "fixed") if reverse else ("fixed", "team")
    require(len(ids) == 256, "unknown batch")
    return trials.one(world, out, ids, modes, extension="-" + modes[-1])
