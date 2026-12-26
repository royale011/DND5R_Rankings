"""Source-wall approach. Keep public closing times and one/two-guard controls separate."""

import sys
from pathlib import Path

from . import gallery_lanes
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change

HERE = Path(__file__).parent
OLD = "0933ffc121a27403dd61ade858f0eaafa80d59760f405a1e6b6bbfb6c174b379"


def build(work):
    prior = gallery_lanes.build(work)
    require(prior.name == OLD, "wrong project comparison")
    files = opened(prior)
    change(
        files,
        "museum.mjs",
        [
            ("seed=924,subject=", "seed=924,patrol='pair',subject="),
            (
                "  const schedule=schedules[condition]",
                """  need(['single','pair','offset'].includes(patrol),'invalid patrol');
  const schedule=schedules[condition]""",
            ),
            ("installWatch({card,condition,", "installWatch({card,condition,patrol,"),
            (
                "    talents[m.id]={name:m.identity,...s};",
                """    talents[m.id]={name:m.identity,...s,perception:b.wall.modifier};
    b.investigate={...b.wall,sourceRef:book+'033'};
    need(b.investigate.kind==='skill'&&b.investigate.skill==='Perception','wall requires Wisdom');""",
            ),
            (
                "op==='investigate'&&['gallery','predators'].includes",
                "op==='investigate'&&['gallery','ore','predators'].includes",
            ),
            (
                "fact(scope==='gallery'?'service-bay':'cleaning-passage'",
                "fact(['gallery','ore'].includes(scope)?'service-bay':'cleaning-passage'",
            ),
            (
                "infoAction('investigate',o=>o.visible.at==='gallery'?300:6,o=>",
                "infoAction('investigate',()=>6,o=>",
            ),
            (
                "if(o.visible.at==='gallery'&&o.now+300<=close)",
                "if(['gallery','ore'].includes(o.visible.at)&&o.now+6<=close)",
            ),
            (
                "const key=actor+'/'+method, n=",
                "const key=actor+'/'+method+'/'+(method==='investigate'?at(actor):'other'), n=",
            ),
            (
                "['1C/check',seed,actor,method,n,j]",
                "['1C/check',seed,actor,method==='investigate'&&at(actor)==='ore'?'ore-wall':method,n,j]",
            ),
        ],
    )
    change(
        files,
        "museum_watch.mjs",
        [
            ("const homes =", "const base ="),
            (
                "const guardEdges = [...twoWay(Object.entries(homes)",
                "function network(homes){return [...twoWay(Object.entries(homes)",
            ),
            ("['watch-door','watch']])];", "['watch-door','watch']])];}"),
            ("function route(from,to){", "function path(guardEdges,from,to){"),
            (
                "  const guards=Object.keys(homes),",
                """  const homes=h.patrol==='single'?base:{...base,'wing-partner':'gallery','ore-partner':'ore'};
  const guardEdges=network(homes),route=(from,to)=>path(guardEdges,from,to);
  const guards=Object.keys(homes),""",
            ),
            (
                "for(const [i,g] of guards.entries())order(g,'routine',homes[g],18+step*i);",
                """for(const [i,g] of guards.entries()){
      const shift=h.patrol==='offset'?60:0;
      const pass=g==='wing-partner'?18+shift:g==='ore-partner'?24+shift:18+step*i;
      order(g,'routine',homes[g],pass);
    }""",
            ),
            ("idle.filter(g=>g==='ore-guard')", "idle.filter(g=>homes[g]==='ore')"),
            (
                "idle.filter(g=>g==='wing-guard')",
                "idle.filter(g=>homes[g]==='gallery')",
            ),
        ],
    )
    return seal(work, files)


if __name__ == "__main__":
    print(build(Path(sys.argv[1])))
