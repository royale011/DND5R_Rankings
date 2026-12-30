"""Pay the exposed retreat, courier, guard response, re-entry and possible loss of a party member."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import duty_exit as escape
from . import duty_faces as again
from . import duty_return as visit
from . import return_ridge as ridge
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

f = ridge.f


def patch(files):
    book = "adventure/ambush.mjs"
    log = "adventure/well_practice.mjs"
    escape.patch(files)
    f.change(
        files,
        book,
        [
            (
                "    retrieve(true);\n    if(p.ids.length===3)",
                "    retrieve(false);\n    if(p.ids.length===3)",
            )
        ],
    )
    visit.patch(files)
    f.change(
        files,
        log,
        [
            (
                "return {q,first:trip.first,recall:trip.recall,rendezvous,firstWest:",
                "return {q,firstWest:",
            )
        ],
    )
    ridge.patch(files)
    f.change(
        files,
        log,
        [
            (
                "trip.meeting?null:t.player.keepAppointment()",
                "trip.meeting||!trip.split?null:t.player.keepAppointment()",
            ),
            (
                "return {q,crossingCare:",
                "return {q,first:trip.first,recall:trip.recall,rendezvous,retired:trip.retired,crossingCare:",
            ),
        ],
    )
    f.change(
        files,
        book,
        [
            (
                "  function retire(){\n    if(!departWest())return false;",
                """  function lostMember(){return mobile().length<atWork().length;}
  function retire(fromFork=false){
    if(fromFork){
      if(!mobile().length||driver||!foot()||!aliveIn('junction'))return false;
      atFoot=true;
      trip.retired={junction:s.now};
    }else if(!departWest())return false;""",
            ),
            (
                "    if(!travelTo('junction'))return false;\n    const last=linkPlan;",
                """    if(!fromFork&&!travelTo('junction'))return false;
    const last=fromFork?trip.retired:linkPlan;""",
            ),
            (
                "    if(z==='threshold'&&driver&&trip.verdict",
                "    if(z==='threshold'&&(driver||trip.withdrawal)&&trip.verdict",
            ),
            (
                "    watch.by=deal.report==='stay'?null:",
                """    watch.by=deal.report==='stay'||!roster.some(t=>t.id==='watch-chief'&&t.hp>0)?null:""",
            ),
            (
                "      if(status!=='meet')return stop('retry-contact');",
                """      if(status!=='meet')return stop('retry-contact');
      if(p.lostMember()){
        if(!p.safeExit()||!go('junction'))return stop('open-retreat');
        return stop(p.retire(true)?'returned-after-loss':'retirement-open');
      }""",
            ),
            (
                "    if(status==='retreat'){",
                """    if(status==='meet'&&p.lostMember()){
      if(!p.remaining())return stop('no-returner');
      if(!p.safeExit())return stop('witness-open');
      if(!go('junction'))return stop('open-retreat');
      if(p.ids.length===3)p.meet();
      return stop(p.retire(true)?'returned-after-loss':'retirement-open');
    }
    if(status==='retreat'){""",
            ),
            (
                "      p.meet();\n      p.returnVisit();",
                """      const split=p.ids.length===3;
      if(split)p.meet();
      if(p.lostMember())return stop(p.retire(true)?'returned-after-loss':'retirement-open');
      if(!split||p.forcesJoined())return stop(p.retire(true)?'returned-after-contact':'retirement-open');
      p.returnVisit();""",
            ),
            (
                "checkMouth,meet,linkWest,retire,tryLamp,",
                """checkMouth,meet,linkWest,retire,tryLamp,lostMember,remaining:()=>mobile().some(id=>able(actor(id))),
    forcesJoined:()=>!!journal().post.operation.relief.arrivals.length,
    safeExit:()=>{
      if(!['controlled','tend'].includes(trip.exit.stop)||s.nativeActive||
         !mobile().every(id=>able(actor(id))||actor(id).stable))return false;
      const latest=s.now+4*H+60;
      mark('cleared');
      while(!foot()&&s.now<latest)wait(s.now+60);
      if(!foot())return false;
      mark('ambulatory');atFoot=true;return true;
    },""",
            ),
        ],
    )


def bind(prior, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external results")
    folder = out / "second" / "programs"
    folder.mkdir(exist_ok=True, parents=True)
    base = out / "march"
    ridge.march.bind(prior, base)
    keys = escape.courier.binding(base, out / "return")
    codes = {}
    for k, h in keys.items():
        loc = out / "return" / "programs" / h
        verify_bundle(loc, h)
        files = opened(loc)
        patch(files)
        codes[k] = seal(folder, files).name
    if not (out / "second" / "links.gz").is_file():
        record(out / "second", "links", codes)
    require(load(out / "second", "links") == codes, "different return")
    return codes


def eligible(x):
    return (
        not x.get("west")
        and x.get("exit") is not None
        and (x["exit"]["stop"] == "back" or x["stop"] == "dead-party-member")
    )


def calls(data):
    return [
        dict(
            ridge.ask(x, "standard"),
            edge=24,
            pursuit="relief",
            assist=True,
            report="relay",
        )
        for x in data
        if eligible(x)
    ]


def extras(data):
    return again.queries([x for x in data if x.get("first")])


def run(prior, earlier, work, out, n):
    codes = bind(prior, out)
    for source in ("old", "fresh"):
        for tag, data in ridge.groups(prior, earlier, work, source):
            key = source + "-" + tag
            qs = calls(data)
            if not qs:
                continue
            res = ridge.control.launch(
                out / "second", out / "second", key, codes[tag], qs, n
            )
            more = extras(res)
            if more:
                add = more_bind(out)
                ridge.control.launch(out / "more", out / "more", key, add[tag], more, n)


def more_bind(out):
    folder = out / "more" / "programs"
    folder.mkdir(parents=True, exist_ok=True)
    codes = {}
    for tag, h in load(out / "second", "links").items():
        if not tag.startswith("aid-"):
            continue
        loc = out / "second" / "programs" / h
        verify_bundle(loc, h)
        files = opened(loc)
        f.change(
            files,
            "adventure/ambush_turns.mjs",
            [
                (
                    "relief.asked=dice(4,'H3','investigators');",
                    """relief.rolled=dice(4,'H3','investigators');
      need(nextVisit&&deal.face!==relief.rolled&&[1,2,3,4].includes(deal.face),'invalid complement');
      relief.asked=deal.face;""",
                )
            ],
        )
        codes[tag] = seal(folder, files).name
    if not (out / "more" / "links.gz").is_file():
        record(out / "more", "links", codes)
    require(load(out / "more", "links") == codes, "different die")
    return codes


if __name__ == "__main__":
    run(*(Path(i) for i in sys.argv[1:5]), int(sys.argv[5]))
