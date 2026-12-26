"""Recheck the western climb and the bridge signal on the same paid day."""

import json
import sys
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import responder_runs as run
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .live_pilot import encode
from .ritual_trials import load, record
from .validation import digest, verify_bundle


def build(folder, parent):
    files = opened(parent)
    data = json.loads(files["adventure/ambush-binding.json"])
    monster = read("bestiary/bestiary-mm.json", "/monster/174")
    require(
        monster["name"] == "Giant Poisonous Snake"
        and monster["source"] == "MM"
        and monster["hp"]["average"] == 11
        and monster["ac"] == [14]
        and monster["dex"] == 18,
        "different snake",
    )
    ref = "5etools-src/data/bestiary/bestiary-mm.json#/monster/174"
    data["refs"]["Giant Poisonous Snake"] = {"ref": ref}
    data["monsters"]["Giant Poisonous Snake"] = {
        "sourceRef": ref,
        "name": monster["name"],
        "hp": 11,
        "ac": 14,
        "dex": 4,
        "init": 4,
        "save": [(monster[k] - 10) // 2 for k in ("str", "dex", "con", "int", "wis", "cha")],
        "speed": monster["speed"]["walk"],
        "size": "M",
        "source": "MM",
        "type": "beast",
        "cr": 0.25,
    }
    files["adventure/ambush-binding.json"] = encode(data)
    change = run.k.p.I.trial.ed.change
    book = "adventure/ambush.mjs"
    room = "adventure/ambush_turns.mjs"
    change(
        files,
        room,
        [
            (
                "    function bringNews(r,rd,budget){",
                (run.HERE / "responder_flood.js.inc").read_text() + "    function bringNews(r,rd,budget){",
            ),
            (
                "v.delivered=frame.now;v.to=recipient?.id??null;",
                "v.delivered=frame.now;v.notice=rd;v.to=recipient?.id??null;",
            ),
            (
                "if(r.zone==='report-route')return message(r,rd);",
                "if(poolTurn(r,rd))return true;\n      if(r.zone==='report-route')return message(r,rd);",
            ),
            (
                "if(pack.arrival&&relief.reporter&&!relief.reporter.delivered",
                "if(pack.arrival&&relief.reporter?.to&&!relief.reporter.water)return;\n      if(pack.arrival&&relief.reporter&&!relief.reporter.delivered",
            ),
            (
                "  function open(which,zone,now,positions){",
                (run.HERE / "responder_west.js.inc").read_text()
                + "  function open(which,zone,now,positions){\n    if(which==='h4')return crossing(zone,now);",
            ),
            ("actors:[...extras.map", "actors:[snake.actor,lookout.actor,...extras.map"),
        ],
    )
    change(
        files,
        book,
        [
            (
                "  function beforeDen(){",
                """  function goWest(){
    need(trip.meeting&&atWork().length===4&&light>s.now,'not regrouped');
    // One approach at the normal walking rate from the lower steps.
    const atFork=s.now;
    paidRoad('walk-upstream');
    need(s.now>=atFork+6,'no approach');
    need(s.startNative({zone:'threshold',npcOperationId:'h4'}),'west encounter');
    while(s.nativeActive)wait(s.now+1);
    trip.west=structuredClone(journal().west);
    return trip.west.done!==null;
  }
  action('walk-upstream','movement',o=>yes(!driver&&together('threshold')&&trip.meeting&&light>s.now),
    ctx=>apply([],{to:'west-ascent',at:ctx.now}),{duration:()=>6,channel:'exclusive',onApply:ctx=>{trip.upstream=ctx.now;}});
  function beforeDen(){""",
            ),
            ("acceptGoods,beforeDen,readyBody", "acceptGoods,beforeDen,goWest,readyBody"),
            ("    p.beforeDen();", (run.HERE / "responder_entry.js.inc").read_text() + "    p.beforeDen();"),
        ],
    )
    change(
        files,
        "adventure/well_practice.mjs",
        [
            ("  return {q,objectives:", "  return {q,west:x.trip.west??null,objectives:"),
            (
                "h8:ending.battle.h8?.started??false",
                "h8:!!t.referee.registry.interior().entry,chief:t.referee.registry.interior().entry??null",
            ),
        ],
    )
    return seal(folder, files).name


def programmes(root, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    folder = out / "programs"
    folder.mkdir(exist_ok=True, parents=True)
    codes = {name: build(folder, root / "programs" / key) for name, key in load(root, "links").items()}
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "different program")
    return codes


def affected(x):
    v = x["contact"]["operation"]["relief"]
    return bool(x["meeting"] or (v.get("reporter") or {}).get("to"))


def tags():
    for c, s in product(run.CASES, run.SIDES):
        yield f"base-{c}-{s}", s
    for policy in run.POLICIES:
        for beh in ("join", "report") if policy in ("call", "listen") else ("join",):
            for c, s, r in product(run.CASES, run.SIDES, run.RULES):
                yield f"{beh}-{policy}-{c}-{s}-{r}", s


def play(root, out, n, selection):
    require(1 <= n <= 16, "physical")
    codes = programmes(root, out)
    for key, s in tags():
        if selection and not any(key.startswith(k) for k in selection):
            continue
        qs = [r["q"] for r in load(root, key) if affected(r)]
        if not (out / (key + ".gz")).exists():
            rows = run.k.p.I.j.stage.ed.ed.grid.play(out, codes, qs, s, n) if qs else []
            record(out, key, rows)
        rows = load(out, key)
        require(qs == [x["q"] for x in rows], "missing route")
        print(key, len(qs), sum(t["delivered"] for t in rows), digest(rows), flush=True)
    for code in codes.values():
        verify_bundle(out / "programs" / code, code)


if __name__ == "__main__":
    play(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4:])
