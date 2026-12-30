"""Second trip by the four original members with identical objectives and deadlines."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import duty_exit as back
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

f = back.f
POLICIES = ("stay", "relay", "urgent")


def patch(files):
    book = "adventure/ambush.mjs"
    turns = "adventure/ambush_turns.mjs"
    files["adventure/duty_rules.mjs"] = (f.HERE / "duty_rules.mjs").read_bytes()
    files[book] = b"import {basis,dutyOrder,canGo} from './duty_rules.mjs';\n" + files[book]
    f.change(
        files,
        book,
        [
            (
                "  function waitAtBend(){",
                (f.HERE / "duty_return.js.inc").read_text() + "  function waitAtBend(){",
            ),
            ("  const edges=[", "  const edges=[['threshold','h7',180],['junction','trail-break',15840],"),
            (
                "      trip.withdrawal=state.breakAway;",
                "      trip.withdrawal=state.breakAway;if(!trip.revisit)standDown();",
            ),
            (
                "  function destinations(o){const z=o.visible.at;",
                """  function destinations(o){const z=o.visible.at;
    if(trip.revisit&&!trip.look&&!travel&&!unresolvedPosition){
      if(z==='junction')return [{to:'trail-break'}];
      if(z==='trail-break')return [{to:'threshold'}];
    }""",
            ),
            (
                "const seconds=trip.withdrawal&&from==='threshold'",
                "const seconds=trip.revisit&&from==='junction'&&to==='trail-break'?3600:trip.withdrawal&&from==='threshold'",
            ),
            (
                "mark,waitAtFork,keepAppointment,waitAtBend,order:",
                "mark,waitAtFork,keepAppointment,waitAtBend,returnVisit,order:",
            ),
            ("const guideAlong=(from,to)=>", "const guideAlong=(from,to)=>!trip.revisit&&"),
            ("    const status=p.checkMouth();", "    let status=p.checkMouth();"),
            (
                "      p.meet();return stop('regrouped');",
                """      p.meet();
      p.returnVisit();
      p.prepareTrail('junction');
      if(!go('trail-break'))return stop('retry-trail');
      p.prepareTrail('trail-break');
      if(!go('threshold'))return stop('retry-entrance');
      p.mark('bank-again');
      status=p.checkMouth();
      p.mark('post-again');
      if(status!=='meet')return stop('retry-contact');""",
            ),
            (
                "    retrieve(false);\n    if(p.ids.length===3)",
                "    retrieve(true);\n    if(p.ids.length===3)",
            ),
            ("told:j.location?.passed===true", "told:!!trip.revisit||j.location?.passed===true"),
        ],
    )
    f.change(
        files,
        turns,
        [
            (
                "  function watch(which,zone,now,positions){",
                """  let enteredPost=0;
  function watch(which,zone,now,positions){
    const nextVisit=++enteredPost===2;
    need(enteredPost<=2,'third entry');
    if(nextVisit)for(const r of [...sentries,...wolves,...reinforcements]){
      delete r.e.order;
      r.guarded=false;r.reaction=true;r.speedUntil=null;
    }""",
            ),
            (
                "    heardNews(){roomState.warned=true;},",
                """    repost(){
      const home=[[12,14],[13,15],[16,16]];
      return sentries.map((r,j)=>{
        const from=r.xy.slice(0,2),to=home[j];
        let path=null;
        if(r.e.hp>0){
          const occupied=sentries.filter(k=>k!==r&&k.e.hp>0).map(k=>k.xy.slice(0,2));
          path=board.walk({grid:deal.grid,start:from,budget:600,occupied,blocked:[],goal:p=>p[0]===to[0]&&p[1]===to[1]});
          need(path.need!==null&&path.paid===path.need&&path.paid<=600,'failed return to guard post');
          r.xy=[...to,0];
        }
        return {id:r.id,hp:r.e.hp,from,to,path,ammo:r.javelins??null};
      });
    },
    sentryLeg(id,from,to){
      const r=sentries.find(z=>z.id===id);
      need(r.e.hp>0&&r.zone===from,'absent messenger');r.zone=to;
    },
    heardNews(){roomState.warned=true;},""",
            ),
            (
                "    const dice=(sides,...tags)=>face(deal.seed,sides,'post-entry',...tags);",
                """    const dice=(sides,...tags)=>face(deal.seed,sides,nextVisit?'post-return':'post-entry',...tags);
    const peer=(id,rd,part,...args)=>selectPeer(id,rd,nextVisit?'return/'+part:part,...args);""",
            ),
            ("grouped('H2',sentries[i]", "grouped(nextVisit?'return-H2':'H2',sentries[i]"),
        ],
    )
    files[turns] = b"import {peer as selectPeer} from './field_picker.mjs';\n" + files[turns]
    f.change(
        files,
        "adventure/well_practice.mjs",
        [("return {q,rendezvous,", "return {q,first:trip.first,recall:trip.recall,rendezvous,")],
    )


def binding(root, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    folder = out / "programs"
    folder.mkdir(exist_ok=True, parents=True)
    codes = {}
    for key, h in load(root / "bankv", "links").items():
        parent = root / "bankv" / "programs" / h
        verify_bundle(parent, h)
        files = opened(parent)
        patch(files)
        codes[key] = seal(folder, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "different reentry")
    return codes


def tasks(root):
    for s in back.f.SIDES:
        for l in (1, 2):
            label = f"{s}-{l}"
            data = load(root / "bankv", label)
            rows = [
                x
                for x in data
                if x["q"]["assist"]
                and x["q"]["pursuit"] == "relief"
                and x["meeting"]
                and all(not v[2] for v in x["crew"])
            ]
            yield label, s, l, "aid-" + ("main" if s == "full" else str(l)), rows


def run(root, out, n):
    require(1 <= n <= 16, "physical")
    codes = binding(root, out)
    for tag, s, l, key, rows in tasks(root):
        q = [dict(x["q"], report=policy) for policy in POLICIES for x in rows]
        data = back.courier.c.launch(out, tag, codes[key], q, n)
        print(
            tag,
            len(data),
            sum(bool(x.get("chief")) for x in data),
            sum(x["delivered"] for x in data),
            flush=True,
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
