"""Keep turns alive during an escort's contact-stone interaction."""

import sys
from pathlib import Path

from . import roving
from . import soul_court as scope
from . import soul_gates as gates
from . import soul_reserve as reserve
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

HERE = Path(__file__).parent


def build(root, strict=False):
    orig = reserve.build(root, strict)
    require(
        orig.name
        == (
            "5bc104cadb6a27ce79ca46d503bd3d7727e6eaf579163b3cba5d26e3259da953"
            if strict
            else "1728758f292936a6d3a9aa480feede06aabb79a289ddca125f402afc4e49fd8e"
        ),
        "wrong preservation",
    )
    f = opened(orig)
    file = "doomvault_approach_policy.mjs"
    raw = f[file].decode()
    a = raw.index("  if(!walkTo(p,'wizard','stone32')")
    b = raw.index("export function reachLaboratory", a)
    replace = (HERE / "soul_watch.js.inc").read_text()
    change(
        f,
        file,
        [
            (raw[a:b], replace + "\n"),
            (
                "export function reachCourt(p,{linger=false,post='near'}={}){",
                "export function reachCourt(p,options={}){\n  const {linger=false,post='near'}=options;",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    code = gates.driver()
    require(code.count("let stop=reachLaboratory(p,{clockwise:") == 1, "wrong approach")
    return code.replace(
        "let stop=reachLaboratory(p,{clockwise:",
        "const watches=[];let stop=reachLaboratory(p,{note:e=>watches.push(e),clockwise:",
    ).replace("return {q,aims,court,", "return {q,watches,aims,court,")


def cases(base):
    for q in scope.cases(base):
        if q["lane"] in ("square", "alternating"):
            yield gates.request(q | {"fire": True})


if __name__ == "__main__":
    from strength import physical_workers

    root = Path(sys.argv[1])
    strict = "strict" in sys.argv[3:]
    code = build(root, strict)
    print(code.name, digest(driver()), flush=True)
    tasks = list(cases(roving.sources()))
    if "pilot" in sys.argv[3:]:
        tasks = [
            q
            for q in tasks
            if (q["level"], q["seed"])
            in ((10, 310016), (9, 15), (9, 23), (9, 30), (9, 310007))
        ]
    old = physical_workers.OUTPUT_LIMIT
    try:
        physical_workers.OUTPUT_LIMIT = max(old, 512 * 1024)
        gates.handoff_door.execute(
            root,
            int(sys.argv[2]),
            code,
            driver(),
            "strict-watch" if strict else "late-watch",
            tasks,
        )
    finally:
        physical_workers.OUTPUT_LIMIT = old
