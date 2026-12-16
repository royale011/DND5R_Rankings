"""Fly above both squares of a Large sentry on the way back from the gate."""

from . import bearing_trials as trials
from .aid_edition import seal
from .cove_eye_edition import install
from .live_pilot import HERE, sha
from .validation import digest, verify_bundle

EDITS = ("wing_watch.mjs",)
STRIDE = trials.STRIDE
HIGH = (18, 35)


def build(src, uid, out):
    files = {k: (src / uid / k).read_bytes() for k in verify_bundle(src / uid, uid)}
    files.update({k: (HERE / k).read_bytes() for k in trials.edition.NEW})
    trials.edition.install_course(files)
    install(
        files,
        "wing_flight.mjs",
        [
            ("import { pointAt, order }", "import { pointAt as lower, order }"),
            (
                "const form = forms(h),",
                """const upper=[];
  function pointAt(j,bird){
    const pt=lower(j,bird);
    if(bird&&direction===1&&j>=18&&j<=35)pt[2]=10;
    return pt;
  }
  const form = forms(h),""",
            ),
            ("keepWatch(h, form, world);", "keepWatch(h,form,world,pointAt);"),
            (
                "      i += direction;",
                """      const src=pointAt(i,true),dst=pointAt(i+direction,true);
      if(direction===1&&i>=16&&i<=36){
        assert.ok(watch.clearance(dst));
        upper.push([ctx.actionId,src,dst]);
      }
      i += direction;""",
            ),
            (
                "        course:course.report(s),",
                "        upper,course:course.report(s),",
            ),
        ],
    )
    install(
        files,
        "wing_watch.mjs",
        [
            ("import { pointAt } from './dens_inbound.mjs';", ""),
            (
                "function keepWatch(h, form, world)",
                "function keepWatch(h, form, world,pointAt)",
            ),
            (
                "  const sees = (k, p, d = 60) => near(rule, posts[k].cell, 2, p, d);",
                """  const sighted=[null,null];
  const sees=(k,p,d=60)=>{
     const cell=posts[k].cell;
     return near(rule,cell,2,p,d)||(p[2]===10&&near(rule,[cell[0],cell[1],5],2,p,d));
  };""",
            ),
            (
                "if (sees(g.k, p)) g.last = i;",
                "if(sees(g.k,p)){g.last=i;sighted[g.k]=p;}",
            ),
            ("pointAt(g.last, true)", "sighted[k]"),
            ("      g.last = i;", "      g.last=i;sighted[k]=p;"),
            (
                "    act,",
                """    clearance:p=>p[2]>=10||posts.every(g=>!footprint(g.cell,2).some(q=>p[0]===q[0]&&p[1]===q[1])),
    act,""",
            ),
        ],
    )
    return seal(out, files)


def schedule():
    for m, uid, native, rows in trials.schedule():
        yield (
            "transfer",
            m,
            uid,
            native,
            [
                (role, arm, "upper", q)
                for role, arm, label, q in rows
                if label == "declared"
            ],
        )


def protocol():
    return {
        "source": digest(trials.protocol()),
        "upper": HIGH,
        "file": sha((HERE / "bearing_height.py").read_bytes()),
    }
