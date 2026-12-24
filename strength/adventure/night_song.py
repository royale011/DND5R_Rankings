"""A relief option during the survey. Also test the earlier, expired die."""

from . import museum_credit as credit
from . import museum_outfit as kit
from . import night_edition as ed
from . import night_retry as carry
from . import night_second as second
from . import ruling_seat as seat
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change


def build(root):
    f = opened(ed.build(root, False))
    change(
        f,
        "museum.mjs",
        [
            (
                "  const room=cases(",
                (ed.HERE / "night_song.js.inc").read_text() + "\n  const room=cases(",
            ),
            ("return {night:departure(),gate:", "return {gift,night:departure(),gate:"),
        ],
    )
    change(
        f,
        "museum.mjs",
        [
            (
                "  for(const [t]of rr.path)timed(t,'roof-step',CARD);",
                """
  // On the same turn, a save precedes leaving the affected room.
  // item launch (enter), augment, take, move are independent events.
  const [firstEntry,...restOfTrip]=rr.path;
  timed(firstEntry[0],'roof-step',CARD);
  if(rr.song.roll)timed(rr.song.roll[0],'augment','XPHB:5etools-src/data/class/class-bard.json#/classFeature/28');
  for(const [t]of restOfTrip)timed(t,'roof-step',CARD);
""",
            )
        ],
    )
    return seal(root / "museum-code", f)


def driver():
    raw = ed.driver(False)
    start = raw.index("  assert.ok(take(p,guide,'stay-upstairs'));")
    end = raw.index("  p.wait(close);", start)
    return (
        (
            raw[:start]
            + """  p.wait(x.expedition.song.start);
  assert.ok(take(p,'one','recap'));
  for(const id of ids)assert.ok(take(p,id,'split-after-survey'));
"""
            + raw[end:]
        )
        .replace("const packet={q,night:", "const packet={q,gift:r.gift,night:")
        .replace("'night-step','runner-post'", "'night-step','augment','runner-post'")
    )


def requests(cards, smoke=False):
    for name, when in [
        ("grasp", 5400),
        ("first", 5400),
        ("climb", 5400),
        ("first", 3400),
    ]:
        for alt in (False, True):
            for base in seat.candidates():
                for i in range(seat.batch.RUNS):
                    v = second.trial(
                        base, i, cards, alt, climbs=64, inspire=name, granted=when + 6
                    )
                    if v["stop"] != "street":
                        continue
                    # Only the deliberately expired control is subsampled.
                    for subject in ("Wizard", "Ref"):
                        q = base | dict(subject=subject)
                        req = carry.request(q, i, cards, alt, v)
                        spent = [e for e in v["events"] if e[1] == "inspire"]
                        require(len(spent) <= 1, "duplicate grant")
                        req["expedition"]["song"] = dict(
                            plan=name, start=when, roll=spent[0] if spent else None
                        )
                        yield req
                    if when < 3600 or smoke:
                        break


def run(root, workers, smoke=False):
    options = list(requests(kit.profiles(root), smoke))
    credit.execute(root, workers, build(root), "encourage", driver(), options)
