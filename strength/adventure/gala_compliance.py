"""Return to V13 under the officer's direction; the first entry and the eventual receipt use the same party."""

import sys
from collections import defaultdict
from pathlib import Path

from strength.adventure import artwing_batch as base
from strength.adventure import artwing_report as old
from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.convoy_edition import change
from strength.adventure.validation import digest
from strength.storage import ROOT

HERE = Path(__file__).parent
WINDOWS = (0, 30, 60, "close")
EXPOSED = ("bad-tip", "north")


def build(root, label):
    previous = base.ed.build(root, label)
    require(previous.name == old.SOURCES[base.tag(label)][0], "unknown shift")
    files = opened(previous)
    oversight = (HERE / "gala_escort.js.inc").read_text()
    change(
        files,
        "museum.mjs",
        [
            ("  const staffProof=", oversight + "\n  const staffProof="),
            (
                "payload:{busy:threshold||at(porter)==='bay'}",
                "payload:{busy:threshold||at(porter)==='bay'||looking(),watched:looking()}",
            ),
            (
                "saw(d.payload.busy?'occupied':'quiet',ctx.actorId);",
                """saw(d.payload.busy?'occupied':'quiet',ctx.actorId);
         if(released!==null)guestLog('clearance',{actor:ctx.actorId,busy:d.payload.busy,watched:d.payload.watched});""",
            ),
            (
                "beforeClose(o)&&actualDoor(o.actorId)&&briefed?[{}]:[]",
                "beforeClose(o)&&actualDoor(o.actorId)&&briefed&&!looking()?[{}]:[]",
            ),
        ],
    )
    return seal(root / "museum-code", files)


def driver(label):
    script = base.ed.driver(label)

    def swap(x, y):
        nonlocal script
        require(script.count(x) == 1, "guest policy: " + x)
        script = script.replace(x, y)

    needle = "    if(assigned==='appeal'){"
    swap(needle, (HERE / "gala_guest.js.inc").read_text() + "\n" + needle)
    swap(
        "      if(local(traveler).bayCheck.busy)continue;",
        """      if(local(traveler).bayCheck.busy){
        if(p.now()+60<close&&p.now()+66>=close)return backup();
        continue;
      }""",
    )
    swap(
        "'appeal-to-guard','return-to-gala',",
        "'accept-escort','turn-over-suit','appeal-to-guard','return-to-gala',",
    )
    return script


def tag(label):
    return "attend-" + label.split("-", 1)[1]


def plans():
    group = {
        (key, case, arm): (method, label, packet, route)
        for key, case, arm, method, order, _, _, label, packet, *route in base.cases()
        if order == "appeal"
    }
    for (key, case, arm), (method, label, packet, route) in group.items():
        exposed = method == "exchange" and case in EXPOSED
        for look in WINDOWS:
            # The observer picks the matching continuation; this never selects
            # a plan for a player. Recheck the actual AC and every clock.
            for custody in (
                ("accept", "exclude") if exposed and not look else ("accept",)
            ):
                plain = arm.removesuffix("-kit")

                def unarmored(plain=plain, key=key, case=case):
                    _, label_alt, other, rest = group[key, case, plain]
                    require(
                        other["expedition"]["actualArmor"] == 13, "unavailable clothing"
                    )
                    return label_alt, other, rest

                use_dress = method == "exchange" and (
                    exposed or look == "close" or (look == 60 and case == "inside")
                )
                if use_dress:
                    label2, basecase, after = unarmored()
                    nxt = basecase["expedition"] | {
                        "storage": packet["expedition"]["storage"]
                    }
                else:
                    label2, nxt, after = label, packet["expedition"], route
                q = packet | {
                    "expedition": nxt
                    | {
                        "oversight": {"look": look, "gear": custody},
                        "responseToStaff": "comply",
                    }
                }
                yield key, case, arm, look, custody, label, packet, label2, q, after


def run(root, n, small=False):
    require(
        1 <= n <= 16 and not root.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    packets = defaultdict(list)
    for key, case, arm, look, custody, prev, packet, label, x, route in plans():
        if small and key[0] != 29122310:
            continue
        packets[label].append(x)
    for label, batch in sorted(packets.items()):
        program = build(root, label)
        require(len({digest(x) for x in batch}) == len(batch), "duplicate action")
        base.museum_credit.execute(root, n, program, tag(label), driver(label), batch)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]), len(sys.argv) > 3)
