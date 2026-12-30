"""Derive only from a verified wing measurement edition."""

from .aid_edition import seal
from .cove_eye_edition import install
from .live_pilot import HERE
from .validation import verify_bundle

NEW = ("bearing_motion.mjs", "bearing_journal.mjs")
EDITS = ("wing_flight.mjs", "wing_mark.mjs", "storm.mjs", "storm_cove.mjs")


def install_course(files):
    # The old helper reconstructed displacements after the trip from the
    # referee's track. The new edition only accepts events as they happen.
    k = "wing_mark.mjs"
    code = files[k].decode()
    files[k] = (
        code[: code.index("export function trace(")]
        + code[code.index("export function mark(") :]
    ).encode()
    install(
        files,
        k,
        [
            (
                "function mark(h, active, index)",
                "function mark(h, active, index, notebook)",
            ),
            (
                "    },\n  );\n  return { step, cells };",
                "    notebook.land(cells.at(-1));\n    },\n  );\n  return { step, cells };",
            ),
        ],
    )
    install(
        files,
        "wing_flight.mjs",
        [
            (
                "import {mark as marker,trace}",
                "import {navigator}from './bearing_motion.mjs';\nimport {mark as marker}",
            ),
            (
                "const marks=marker(h,form.active,()=>i);",
                """const course=navigator(h,form,()=>i,n=>{i=n;observe();});
  const marks=marker(h,form.active,()=>i,course);""",
            ),
            (
                "    form.enable();",
                "    course.declaration(recon.read().told);form.enable();",
            ),
            (
                "      i += direction;",
                "      i += direction; course.leg(ctx.actionId,i);",
            ),
            ("bearing:trace(legs,marks.cells,plan.skip)", "bearing:course.send(ctx)"),
            (
                "        watch: watch.log,marks:marks.cells,",
                "        course:course.report(s),watch: watch.log,marks:marks.cells,",
            ),
            (
                "            return v.attempts.find(x=>x.adapterId===marks.step.id)??",
                "            return course.choose(v)??v.attempts.find(x=>x.adapterId===marks.step.id)??",
            ),
            (
                "return { adapters: [marks.step,",
                "return {observedMove:course.moved,adapters: [...course.adapters,marks.step,",
            ),
        ],
    )
    install(
        files,
        "storm.mjs",
        [
            (
                "    for(const observer of new Set([...pcIds,id]))observeArrival(observer);return actionId;",
                """    league.wingFlight.observedMove(session,id,d.adapterId);
    for(const observer of new Set([...pcIds,id]))observeArrival(observer);return actionId;""",
            )
        ],
    )
    install(
        files,
        "storm_cove.mjs",
        [
            (
                "const basis='project:2D-common-survey-control';",
                "const basis='project:2D-declared-traversal';",
            ),
            (
                "      measured=structuredClone(report);",
                """      check(!h.reachInput.situation.packet && Array.isArray(report.bearing)&&report.bearing.length===3&&report.bearing.every(Number.isSafeInteger),'missing declaration');
      measured=structuredClone(report);""",
            ),
        ],
    )


def build(src, uid, out):
    files = {k: (src / uid / k).read_bytes() for k in verify_bundle(src / uid, uid)}
    files.update({n: (HERE / n).read_bytes() for n in NEW})
    install_course(files)
    return seal(out, files)
