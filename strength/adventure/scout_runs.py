"""PaBTSO 1A: one PC crosses before the group chooses combat. Run outside the checkout."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import return_reserve as rolls
from . import town_loss as loss
from . import town_report as census
from . import town_runs as old
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
change = old.change
BOOK, TURNS, LOG = old.BOOK, old.TURNS, old.LOG
ARMS = ("empty", "kept", "small", "advance", "mixed", "sponsor")
POLICY = ("standard", "quiet", "strict", "escape")


def patch(files):
    files["adventure/scout_rules.mjs"] = (HERE / "scout_rules.mjs").read_bytes()
    files[BOOK] = (
        b"import * as surveyRules from './scout_rules.mjs';\nimport * as board from './picket_board.mjs';\n"
        + files[BOOK]
    )
    files[TURNS] = b"import * as surveyRules from './scout_rules.mjs';\n" + files[TURNS]
    change(
        files,
        BOOK,
        [
            (
                "      const sight=perimeter({post:true,noise:deal.posture.startsWith('camp'),cross:deal.posture.startsWith('camp')?'none':deal.posture});",
                "      const sight=perimeter({post:true,quietLook:true,cross:trip.survey?deal.posture:'none'});",
            ),
            (
                "  function checkMouth(){",
                (HERE / "scout_walk.js.inc").read_text() + "  function checkMouth(){",
            ),
            (
                "    const look=trip.look;\n    // Earliest",
                """    const look=trip.look;
    if(!trip.survey){
      if(!survey()){
        trip.verdict={decision:'meet'};
        return 'unseen';
      }
      look.sight={event:'initiative',canLeave:false,guardsSeen:true};
    }
    // Earliest""",
            ),
            (
                "    p.mark('post');\n    if(status==='stop')",
                """    p.mark('post');
    if(status==='unseen'){
      const split=p.ids.length===3;
      if(!go('junction'))return stop('quiet-unresolved');
      if(!split)return stop(p.retire(true)?'returned-after-survey':'quiet-return-open');
      p.meet();p.reapproach();
      p.prepareTrail('junction');
      if(!go('trail-break'))return stop('quiet-trail');
      p.prepareTrail('trail-break');
      if(!go('threshold'))return stop('quiet-bank');
      p.mark('bank-again');
      status=p.checkMouth();
      p.mark('post-again');
    }
    if(status==='stop')""",
            ),
            ("checkMouth,meet,linkWest", "checkMouth,reapproach,meet,linkWest"),
            (
                "if(z==='threshold'&&(driver||trip.withdrawal)&&trip.verdict",
                "if(z==='threshold'&&(driver||trip.withdrawal||trip.survey?.outcome==='unseen'&&!trip.meeting)&&trip.verdict",
            ),
            (
                "told:!!trip.revisit||j.location",
                "told:!!trip.revisit&&!trip.survey?.shared||j.location",
            ),
            (
                "    if(!(act('light')||act('ignite')))return stop('approach-open');",
                """    if(!(act('light')||act('ignite'))){
      return stop(p.clearWithoutLight()&&go('junction')&&p.retire(true)?'returned-no-light':'approach-open');
    }""",
            ),
            (
                "readyBody:()=>",
                "clearWithoutLight:()=>{atFoot=true;return foot()&&!driver;},readyBody:()=>",
            ),
        ],
    )
    if b"if(!p.lit()){" in files[BOOK]:
        s = files[BOOK].decode()
        change(
            files,
            BOOK,
            [
                (
                    s[
                        s.index("    if(!p.lit()){") : s.index(
                            "    p.readyBody();", s.index("    if(!p.lit()){")
                        )
                    ],
                    "    // Daylight permits a look even without a lamp for the interior.\n",
                )
            ],
        )
    if b"function defense(id)" in files[BOOK]:
        change(
            files,
            BOOK,
            [
                (
                    "mail:selected(picks[level][i]).armor==='Scale Mail'",
                    "mail:selected(picks[level][i]).armor==='Scale Mail'&&held(id+'-armor')===id&&!replaces.has(id+'-armor')",
                )
            ],
        )
    change(
        files,
        TURNS,
        [
            (
                "  let enteredPost=0;",
                "  let enteredPost=0,advance=null,freshLook=false;",
            ),
            (
                "    heardNews(){roomState.warned=true;},",
                (HERE / "scout_sight.js.inc").read_text()
                + "    heardNews(){roomState.warned=true;},",
            ),
            (
                "    const party=crew.map(id=>{",
                """    const focus=nextVisit?null:advance;
    const fresh=freshLook&&!nextVisit;
    const party=crew.map(id=>{""",
            ),
            (
                """      const cases=quiet?[dice(20,'move',id,0),...(mail?[dice(20,'move',id,1)]:[])]:[];""",
                """      const cases=focus?(focus.id===id?focus.check.faces:[]):quiet?[dice(20,fresh?'fresh-move':'move',id,0),...(mail?[dice(20,fresh?'fresh-move':'move',id,1)]:[])]:[];""",
            ),
            (
                "cases,check:quiet?Math.min(...cases)+p.mod.Stealth:null",
                "cases,check:cases.length?Math.min(...cases)+p.mod.Stealth:null",
            ),
            (
                "    const places=camp?",
                """    if(focus)party.unshift(party.splice(party.findIndex(a=>a.id===focus.id),1)[0]);
    const places=focus?[focus.point,...surveyRules.behind]:camp?""",
            ),
            (
                "    const dc=quiet?Math.min(...party.map(m=>m.check)):null;",
                "    const dc=focus?focus.check.total:quiet?Math.min(...party.map(m=>m.check)):null;",
            ),
            (
                "      const perception=quiet?dice(20,'notice',s.id)-1:null;",
                """      const read=focus?.check.watch.find(t=>t.id===s.id);
      const perception=focus?read.raw+read.mod:quiet?dice(20,fresh?'fresh-notice':'notice',s.id)-1:null;""",
            ),
            (
                "continuing=false,recall=false;",
                "continuing=false,recall=!!focus?.disengage;",
            ),
            (
                "          let ac=a.p.ac+5*Number(i===0&&shieldOn),hit=",
                "          const through=focus&&!melee?board.cover(spot(person),here()):0;\n          let ac=a.p.ac+through+5*Number(i===0&&shieldOn),hit=",
            ),
            (
                "log('attack',{id:r.id,target:person,weapon,reach,edge,pair,ac,shield,amount,before,after:a.hp,j});",
                "log('attack',{id:r.id,target:person,weapon,reach,edge,pair,ac,shield,amount,before,after:a.hp,j,through});",
            ),
        ],
    )
    change(files, LOG, [("  return {q,", "  return {q,survey:trip.survey,")])


def bind(work, out, name):
    require(
        not out.resolve().is_relative_to(ROOT.resolve()), "runs outside the repository"
    )
    target = out / "programs"
    target.mkdir(exist_ok=True, parents=True)
    codes = {}
    for tag, key in load(work / name, "links").items():
        if (
            tag.endswith("main")
            and name == "equal"
            or name == "together"
            and not tag.endswith("main")
        ):
            continue
        root = work / name / "programs" / key
        verify_bundle(root, key)
        files = opened(root)
        patch(files)
        codes[tag] = seal(target, files).name
        if tag.startswith("aid-"):
            change(
                files,
                TURNS,
                [
                    (
                        "relief.asked=dice(4,'H3','investigators');",
                        """relief.rolled=dice(4,'H3','investigators');
      need(nextVisit&&deal.face!==relief.rolled&&[1,2,3,4].includes(deal.face),'invalid complement');
      relief.asked=deal.face;""",
                    )
                ],
            )
            codes["next-" + tag[4:]] = seal(target, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "changed version")
    return codes


def enrollment(work):
    header = census.proof.prior.public()
    for side in old.start.SIDES:
        require(
            digest(load(work / "starts", side)) == header["probes"][side],
            "different road",
        )
    for a in census.rows("starts") + census.rows("revised"):
        if a["side"] == "ref" and "triggered" not in a:
            continue
        yield a


def plan(work):
    d = {("together", "main"): [], ("equal", "1"): [], ("equal", "2"): []}
    for k in old.SLOTS:
        d["resupply", k] = []
    for a in enrollment(work):
        side = a["side"]
        level = int(a["level"])
        k = old.start.old.key(side, level)
        order = a["route"]
        q = old.start.request(
            side,
            level,
            a["grid"],
            int(a["seed"]),
            a["driver"] or ("regroup" if order == "unled" else order),
        )
        q = dict(
            old.sentry.ridge.ask({"q": q}, "standard"),
            edge=24,
            pursuit="relief",
            assist=True,
            report="relay",
        )
        if int(a["won"]):
            require(
                q["route"] == order and (q["driver"] or "") == a["driver"],
                "changed driver",
            )
            d["together" if side == "full" else "equal", k].append(q)
        else:
            d["resupply", k].extend(dict(q, refit=loss.stance(arm)) for arm in ARMS)
    return d


def faces(rows):
    qs = [q for x in rows for q in rolls.variants(x)]
    return {
        k: [q for q in qs if name in q]
        for k, name in (("faces", "d4"), ("next", "face"))
    }


def run(work, folder, n, limit, only):
    for (parent, k), queries in plan(work).items():
        if only and parent not in only:
            continue
        dest = folder / parent
        codes = bind(work, dest, parent)
        qs = [
            dict(x, recon="standard") for x in (queries[:limit] if limit else queries)
        ]
        xs = old.launch(dest, dest, "aid-" + k, codes["aid-" + k], qs, n)
        for stage, questions in faces(xs).items():
            label = stage + "-" + k
            if questions:
                old.launch(dest, dest, label, codes[label], questions, n)


if __name__ == "__main__":
    run(
        Path(sys.argv[1]),
        Path(sys.argv[2]),
        int(sys.argv[3]),
        int(sys.argv[4]),
        sys.argv[5:],
    )
