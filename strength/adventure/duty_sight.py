"""A new visible event can justify a move even when hearing failed."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import duty_sound as earlier
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

c = earlier.c
f = earlier.f


def binding(parent, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    root = out / "programs"
    root.mkdir(exist_ok=True, parents=True)
    codes = {}
    for k, h in load(parent, "links").items():
        loc = parent / "programs" / h
        verify_bundle(loc, h)
        files = opened(loc)
        f.change(
            files,
            "adventure/ambush_turns.mjs",
            [
                (
                    "    const signs=new Map();",
                    """    const signs=new Map(),witnessed=new Map();
    function noteFall(t){
      if(!pack.arrival||!sentries.includes(t))return;
      const point=pos(t);
      for(const w of teeth()){
        const from=pos(w);
        if(!w.freed||!w.e.hp||dist(from,point)>5||!wolfLine(from,point)||witnessed.has(w.id))continue;
        const rd=frame.boundary.round;
        witnessed.set(w.id,{rd,point,used:false});
        log('witness',{id:w.id,who:t.id,point,from,lit:bright(point)});
      }
    }""",
                ),
                ("        log('fallen',{id:t.id});", "        log('fallen',{id:t.id});noteFall(t);"),
                (
                    "      const stepTarget=aim;",
                    """      const fall=witnessed.get(id);
      if(fall&&!fall.used){
        fall.used=true;
        // Check the specific tile just seen. A hidden attacker is not a target.
        if(!aim&&!paid&&rd<=fall.rd+1&&dist(start,fall.point)===5){
          for(const k of squad())if(!able(hero(k)))blocked.push(spot(k));
          step(p=>dist(p,fall.point)===0);
          aim=pick(here,4);
          log('check-fall',{id,point:fall.point,arrived:here,paid,seen:aim??null});
        }
      }
      const stepTarget=aim;""",
                ),
            ],
        )
        codes[k] = seal(root, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "different evidence")
    return codes


def tasks(home):
    for g in f.groups():
        rows = []
        for x in c.events(home, g):
            if not x["contact"]:
                continue
            w = c.v.wave(x)
            if w["join"] and any(
                e["type"] == "fallen" and e["id"].startswith("watch-")
                for e in c.v.op(x)["log"][w["join"]["logSize"] :]
            ):
                rows.append(x)
        for label in ("aid", "faces"):
            yield (
                c.name(g) + "-" + label,
                g,
                label + "-" + ("main" if g[2] == "full" else str(g[3])),
                [x for x in rows if ("d4" in x["q"]) == (label == "faces")],
            )


def run(home, root, n):
    require(1 <= n <= 16, "physical")
    out = root / "sight"
    codes = binding(root / "sound", out)
    for t, g, code, rows in tasks(home):
        data = c.launch(out, t, codes[code], [x["q"] for x in rows], n)
        if rows:
            print(t, sum(any(e["type"] == "check-fall" for e in c.v.op(x)["log"]) for x in data), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
