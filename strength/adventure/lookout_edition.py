"""Only derive from the verified passage edition with its live sensor and recovery."""

from . import bearing_posts as posts
from .aid_edition import seal
from .cove_eye_edition import install
from .live_pilot import HERE
from .validation import verify_bundle

NEW = (*posts.NEW, "lookout_watch.mjs")
EDITS = (
    "wing_flight.mjs",
    "dens_board.mjs",
    "dens_home.mjs",
    "contest_day.mjs",
    "cove_west_run.mjs",
)


def extras():
    part = posts.added("transfer")
    files = {k: part[k] for k in posts.NEW}
    files["lookout_watch.mjs"] = (HERE / "lookout_watch.mjs").read_bytes()
    # The reporting guard has already used the action. Resolve only those
    # turns which actually fall between this decision and the escape.
    install(
        files,
        "bearing_alarm.mjs",
        [
            ("shield, index)", "shield, index,resolve)"),
            (
                "    begin(j) {",
                """    afterSignal(s,actor){
        const due=s.session.nextOwnTurnAt(actor);
        turn=1;
        for(const id of resolve().remaining){
           if(!a.hp)break;
           const person=profiles.flatMap(x=>x.people).find(x=>x.id===id);
           const group=roster.find(x=>x.role===person.name);
           if(group.total>=hero.total&&clock()<due)s.session.advanceTo(due);
           act(person);
        }
      },
    begin(j) {""",
            ),
            (
                "    const i = index(),\n      p = track[i];",
                """    const i = index(), p=track[i];
    if (v.post==='vault') v={...v,point:resolve().positions[v.id]};""",
            ),
            (
                "if (index() >= 80 && index() < 111)",
                "if (index() >= 80 && index() < 111 && resolve().call.listeners.some(x=>x[3]))",
            ),
            (
                "if (!a.hp || i === cove) return;",
                "if (!a.hp || i === cove || v.post==='cave'&&!resolve().call.listeners.some(x=>x[0]===v.id&&x[3]))return;",
            ),
            ("i <= door && clear", "i <=74 && clear"),
            ("    assert.ok(dist > 5, 'review nearby attacker');", ""),
            ("dist > v.normal ? 2 : 1", "dist > v.normal || dist <= 5 ? 2 : 1"),
            (
                "  function phase(before) {",
                """  function phase(before) {
    if(turn===1&&before)return;""",
            ),
        ],
    )
    return files


def west_gallery(files):
    # Extend the chart through the narrow lit gallery. No new opening
    # across either side of the original west threshold.
    install(
        files,
        "dens_board.mjs",
        [
            (
                "const tile =",
                """for(const [y,lo,hi] of [[49,42,47],[50,40,47],[51,39,46],[52,39,44],[53,38,43]]){
 for(let x=lo;x<=hi;x++)free.add(1000*x+y);
}
const tile =""",
            )
        ],
    )


def build(src, uid, out):
    files = {k: (src / uid / k).read_bytes() for k in verify_bundle(src / uid, uid)}
    files.update(extras())
    west_gallery(files)
    install(
        files,
        "dens_home.mjs",
        [("backEdges = [17, 30]", "backEdges = [17, 30, 51, 60]")],
    )
    install(
        files,
        "contest_day.mjs",
        [("fieldTrip(h,world,recon)", "fieldTrip(h,world,recon,shield)")],
    )
    install(
        files,
        "wing_flight.mjs",
        [
            (
                "export function fieldTrip(h, world, recon) {",
                """import {alarm} from './bearing_alarm.mjs';
import {lookout} from './lookout_watch.mjs';
export function fieldTrip(h,world,recon,shield){""",
            ),
            (
                "  const noticed=[];",
                """  const noticed=[], check=lookout(h,form,world);
  const alert=alarm(h,form,world,shield,()=>i,check.decision);""",
            ),
            (
                "  function observe() {",
                """  function observe() {
    if(alert.active())return alert.cross();
    check.along(i);""",
            ),
            (
                "          note('B6');",
                "          check.seen(i,direction,incoming&&noticed.length?0:dc);note('B6');",
            ),
            ("if (i <= door && i >= 51)", "if(i<=74&&i>=51)"),
            (
                "          if (reason || (!finishEarly",
                """          if(target===beyond&&from>68&&i===68&&h.situation.lookout.inside)return;
          if(target===cove&&from<50&&i===50&&h.situation.lookout.outside)return;
          if (reason || (!finishEarly""",
            ),
            ("(!dc && (i > 45", "(!alert.active() && !dc && (i > 45"),
            (
                "course.leg(ctx.actionId,i);",
                "if(!alert.active())course.leg(ctx.actionId,i);",
            ),
            (
                "  function run(s, first) {",
                (HERE / "bearing_escape.mjs")
                .read_text()
                .replace(
                    "  alert.open(first, r);",
                    "  alert.open(first,r);alert.afterSignal(s,W);",
                )
                + "\n  function run(s, first) {\n    check.prepare(first);",
            ),
            (
                "        upper,course:course.report(s),",
                "        lookout:check.report(),upper,course:course.report(s),",
            ),
            (
                "        if (finishEarly) break;",
                "        if(check.close(s,i)){reason='B6';break;}\n        if (finishEarly) break;",
            ),
            ("speak], run, active:", "speak], run, escape, active:"),
        ],
    )
    install(
        files,
        "cove_west_run.mjs",
        [
            (
                "  const route=first.stop==='returned'?s.league.wingFlight.run(s,first):null;",
                """  const route=first.stop==='returned'?structuredClone(s.league.wingFlight.run(s,first)):null;
  const escape=route?.lookout.alarm?s.league.wingFlight.escape(s,route,first):null;
  const field=escape??route;""",
            ),
            (
                "const retry=route?.outcome==='back-without-view'&&route.hp>0&&",
                "const retry=(route?.outcome==='back-without-view'||escape?.status==='ready')&&field.hp>0&&",
            ),
            ("     route.location==='cove'", "     field.location==='cove'"),
            ("  if(retry&&route.hp<", "  if(retry&&field.hp<"),
            (
                "  if(retry||route?.picture?.report?.bearing){",
                "  if(retry||field?.picture?.report?.bearing){",
            ),
            (
                "{seed:world.seed,first,route,visit,care}",
                "{seed:world.seed,first,route,escape,visit,care}",
            ),
        ],
    )
    return seal(out, files)
