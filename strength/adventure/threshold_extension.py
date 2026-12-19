"""A paid early check at a specified exposed corner. Separate alarm controls."""

from .cove_eye_edition import install
from .live_pilot import HERE

SITUATIONS = {
    "press": ("through", "wait", "edge"),
    "center": ("middle-pass", "middle-wait"),
    "aligned": ("wait", "edge"),
    "edge": ("edge",),
    "alarm": ("idle", "evade", "assess"),
}


def add(files):
    install(
        files,
        "wing_flight.mjs",
        [
            (
                "const orderAtGate=h.situation.threshold;",
                """const orderAtGate=h.situation.threshold==='edge'?'wait':'through';""",
            ),
            (
                "    if(choice==='wait')return true;",
                """    if(h.situation.threshold==='edge'){
      stopAt.choice='edge';
      const compare = v.attempts.find(x=>x.adapterId==='threshold-compare');
      assert.ok(compare);
      return compare;
    }
    if(choice==='wait')return true;""",
            ),
        ],
    )
    install(
        files,
        "courier_room.mjs",
        [
            (
                "import { nodes, cells }",
                "import {segment} from './courier_optics.mjs';\nimport { nodes, cells }",
            ),
            (
                "  const sampleAction = h.action(",
                (HERE / "threshold_room.js.inc").read_text()
                + "\n  const sampleAction = h.action(",
            ),
            (
                "    now('identify', {",
                "    now(clock() === arrived.t ? 'identify' : 'later-check', {",
            ),
            (
                "    if (!identified) {\n      const q",
                """    if (['idle','evade','assess'].includes(plan) && clock()===arrived.t) return pauseInRoom(v);
    if (!identified) {
      const q""",
            ),
            (
                "    adapters: [sampleAction,",
                "    adapters: [outside, guarded, sampleAction,",
            ),
            (
                "        seen: room.eyes(room.boss, pc),",
                "        seen: room.eyes(room.boss, pc),dodge:!!pc.dodge,",
            ),
        ],
    )
    return files


def middle(files):
    # Under a central placement the gap first reveals the centre at the
    # next square. The traveller advances to see past the screen, with no
    # information about a particular object until the comparison is paid.
    install(
        files,
        "wing_flight.mjs",
        [
            (
                "h.situation.threshold==='edge'?'wait':'through'",
                "h.situation.threshold==='middle-wait'?'wait':'through'",
            ),
            (
                "if(h.situation.threshold==='edge'){",
                "if(h.situation.threshold==='middle-wait'){",
            ),
            ("stopAt.choice='edge';", "stopAt.choice='try';"),
        ],
    )
    install(
        files,
        "courier_room.mjs",
        [
            (
                "Only the version with a loose, lit stone at the exposed edge offers this action.",
                "Pay for an attempt to identify the stone before knowing if it can be seen.",
            ),
            ("o => plan === 'edge' &&", "o => plan === 'middle-wait' &&"),
            (
                "      identified = true;\n      now('edge-check',",
                """      assert.ok(!segment(corner,cells[6]));
      now('missed-check',""",
            ),
            (
                "  const legible = () =>",
                """  const centreLine=()=> depth===1&&segment([167.5,97.5,5],cells[6]);
  const legible = () =>""",
            ),
            (
                "&& channelFree(id, 'main') && legible() ?",
                "&& channelFree(id, 'main') && centreLine() && legible() ?",
            ),
            (
                "if (!ableTo(o) || !identified || landed",
                "if (!ableTo(o) || (!identified && depth!==0) || landed",
            ),
            (
                "    if (!identified) {\n      const q",
                """    if (!identified && depth===0) return find(v,fly.id);
    if (!identified) {
      const q""",
            ),
            (
                "now(clock() === arrived.t ? 'identify' : 'later-check', {",
                "now('center-check', {",
            ),
        ],
    )
    return files
