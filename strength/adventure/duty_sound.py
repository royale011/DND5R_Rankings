"""After an actual nearby treatment, test one opportunity to notice the sound."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import fork_follow as c
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

f = c.f


def binding(home, dst):
    require(not dst.resolve().is_relative_to(ROOT.resolve()), "external")
    root = dst / "programs"
    root.mkdir(exist_ok=True, parents=True)
    codes = {}
    for key, k in load(home / "care", "links").items():
        src = home / "care" / "programs" / k
        verify_bundle(src, k)
        files = opened(src)
        f.change(
            files,
            "adventure/ambush_turns.mjs",
            [
                (
                    "    function lunge(r,rd){",
                    (f.HERE / "duty_sound.js.inc").read_text() + "    function lunge(r,rd){",
                ),
                (
                    "      const stepTarget=aim;",
                    """      const cue=signs.get(id);
      if(cue?.heard&&!cue.checked){
        cue.checked=true;
        if(!aim&&rd<=cue.rd+1){
          step(p=>board.mouth(p)||board.stairs(p));
          aim=pick(here,3);
          log('check-bend',{id,point:cue.point,atCorner:here,seen:aim??null,paid});
        }
      }
      const stepTarget=aim;""",
                ),
                (
                    "          log('aid',{id,target,kit,test,passed,point:spot(id),patient:spot(target)});",
                    "          log('aid',{id,target,kit,test,passed,point:spot(id),patient:spot(target)});hearAid(target,id,rd);",
                ),
            ],
        )
        codes[key] = seal(root, files).name
    if not (dst / "links.gz").exists():
        record(dst, "links", codes)
    require(load(dst, "links") == codes, "hearing conditions")
    return codes


def tasks(home):
    for g in f.groups():
        if g[0] != "split":
            continue
        rows = []
        for x in c.events(home, g):
            w = c.v.wave(x)
            if w["join"] and any(z["type"] == "aid" for z in c.v.op(x)["log"][w["join"]["logSize"] :]):
                rows.append(x)
        for name in ("aid", "faces"):
            yield (
                c.name(g) + "-" + name,
                g,
                name + "-" + ("main" if g[2] == "full" else str(g[3])),
                [x for x in rows if ("d4" in x["q"]) == (name == "faces")],
            )


def run(home, dst, n):
    require(1 <= n <= 16, "workers")
    codes = binding(home, dst)
    for name, g, key, rows in tasks(home):
        data = c.launch(dst, name, codes[key], [x["q"] for x in rows], n)
        print(
            name,
            len(data),
            sum(any(e["type"] == "hear-aid" for e in c.v.op(x)["log"]) for x in data),
            flush=True,
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
