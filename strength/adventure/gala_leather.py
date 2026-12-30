"""A conditional covert visit before the gala closes, not a second item budget."""

import sys
from pathlib import Path

from . import gala_complete as team
from . import gemstone_batch as base
from . import gemstone_service as assist
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

HERE = Path(__file__).parent


def rules():
    start = read(
        "class/class-ranger.json", "/class/1/startingEquipment/defaultData/0/A"
    )
    item = read("items-base.json", "/baseitem/201")
    require(
        start[0]["item"] == "studded leather armor|xphb"
        and item["ac"] == 12
        and item["type"] == "LA|XPHB"
        and item["weight"] == 13,
        "wrong armor",
    )
    return digest([item, start])


def build(root, plan, active):
    f = opened((assist.code if active else base.build)(root, plan))
    change(
        f,
        "session.mjs",
        [
            (
                "'outer-2','outer-3'].includes(id)",
                "'outer-2','outer-3','studded'].includes(id)",
            )
        ],
    )
    marker = "  const room=cases("
    change(
        f,
        "museum.mjs",
        [
            (marker, (HERE / "gala_leather.js.inc").read_text() + "\n" + marker),
            (
                "foot:balance(),watchDuty:",
                "suit:{dressing,location:pos(suit)},foot:balance(),watchDuty:",
            ),
            (
                "(face+3>=13)===(damage>0)",
                "dressing.length===6&&pos(suit).holder===traveler&&(face+3>=15)===(damage>0)",
            ),
            (
                "(face+3>=ac)===(damage>0)",
                "dressing.length===6&&ac===15&&pos(suit).holder===traveler&&(face+3>=ac)===(damage>0)",
            ),
        ],
    )
    return seal(root / "museum-code", f)


def driver(plan, active):
    s = (assist.driver if active else base.driver)(plan)
    marker = "  assert.ok(take(p,traveler,'compare-exits'));"
    s = s.replace(
        marker,
        marker
        + """
  assert.ok(move(guide,'bay'));
  for(const op of ['unpack-suit','leave-suit','return-from-bay','describe-stash'])assert.ok(take(p,guide,op));""",
    )
    marker = "  p.wait(close);"
    require(s.count(marker) == 1, "ambiguous closing")
    return s.replace(
        marker,
        marker
        + """
  const pickup=p.view(traveler).attempts.find(a=>a.adapterId==='retrieve-suit');
  assert.ok(pickup);
  p.start(traveler,pickup);
  const rig=p.view(guide).attempts.find(a=>a.adapterId==='prepare-exit');
  assert.ok(rig);
  const tick=p.start(guide,rig);
  assert.ok(tick>=close+6);
  p.wait(close+6);
  const wear=p.view(traveler).attempts.find(a=>a.adapterId==='don-suit');
  assert.ok(wear);
  p.start(traveler,wear);
  if(p.now()<tick)p.wait(tick);""",
    ).replace("foot:r.foot,", "suit:r.suit,foot:r.foot,")


def run(root, n):
    rules()
    base.earlier.prepare(root, n)
    cards = base.earlier.party()
    jobs = {}
    for key, q, s in team.ward.starts(cards):
        prefix = team.opening(key, q, s, cards)
        for role in ("base", "skip"):
            _h, _v, _r, packet = team.route(key, q, prefix, role, cards, leather=True)
            hulk = "suit-" + team.ward.group(key, role, packet)
            jobs.setdefault(hulk, []).append(packet)
    for tag, packets in jobs.items():
        active = "service" in tag
        plan = tag.split("-")[-1]
        base.gate.receipt.execute(
            root, n, build(root, plan, active), tag, driver(plan, active), packets
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
