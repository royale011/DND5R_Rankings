"""Use actual clocks and positions. The controller receives the latest paid look, never a visit schedule."""

from pathlib import Path

from . import gala_report as source
from . import gemstone_batch as base
from . import gemstone_service as assist
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change

HERE = Path(__file__).parent


def build(root, plan, staff, magic):
    if magic:
        f = opened(source.ward.build(root, plan, staff))
    else:
        f = opened((assist.code if staff else base.build)(root, plan))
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
    mark = "  const room=cases("
    changes = [
        (mark, (HERE / "bayvisit_storage.js.inc").read_text() + "\n" + mark),
        ("foot:balance(),watchDuty:", "storage:storage(),foot:balance(),watchDuty:"),
        (
            "looseEgg:!onPedestal&&p.at===z",
            "shift:actorId===traveler?heard:null,bayCheck:actorId===traveler?lastLook:null,looseEgg:!onPedestal&&p.at===z",
        ),
        (
            "need(briefed&&peered&&at(traveler)==='bay'",
            "need(defense()===rr.actualArmor&&briefed&&peered&&at(traveler)==='bay'",
        ),
    ]
    if not magic:
        changes.extend(
            [
                ("(face+3>=13)===(damage>0)", "(face+3>=defense())===(damage>0)"),
                (
                    "(face+3>=ac)===(damage>0)",
                    "ac===defense()&&(face+3>=ac)===(damage>0)",
                ),
            ]
        )
    change(f, "museum.mjs", changes)
    return seal(root / "museum-code", f)


def driver(plan, staff, magic):
    raw = (
        source.ward.driver(plan, staff)
        if magic
        else (assist.driver if staff else base.driver)(plan)
    )
    begin = raw.index("  if(x.expedition.prep.resources.native")
    end = raw.index("  if(local(receiver).looseEgg", begin)
    code = (HERE / "bayvisit_driver.js.inc").read_text()
    if plan == "grasp":
        split = """  p.wait(x.expedition.song.start);
  if(p.stopped())return finish('contact');
  assert.ok(take(p,'one','recap'));
  for(const id of ids)if(id!==guide&&id!==traveler)
    if(!runOp(id,'split-after-survey'))return finish('contact');"""
    else:
        split = """  for(const id of ids)if(id!==guide&&id!==traveler)assert.ok(move(id,'street','public-visit'));"""
    raw = raw[:begin] + code.replace("  // SPLIT", split) + raw[end:]
    return raw.replace("foot:r.foot,", "storage:r.storage,foot:r.foot,").replace(
        "['roof-step','receipt','recover-egg','augment'].includes(y[2])",
        "['roof-step','receipt','recover-egg','augment','enter-bay','split-after-survey','take-post','leave-bay','hand-suit','fetch-suit','stage-suit','recover-suit','fit-suit'].includes(y[2])",
    )


def packet(q, method, visit=None, notice=None):
    e = q["expedition"]
    expected = 16 if "ward" in e else 15 if e.get("stash") else 13
    require(
        method in ("cache", "exchange", "dress", "spell")
        and (method == "spell") == ("ward" in e),
        "wrong declared role",
    )
    return q | {
        "expedition": e
        | {
            "storage": {"method": method, "visit": visit, "notice": notice},
            "actualArmor": expected,
        }
    }
