"""Bind 2E tactical lanes to legal vertices and revalidate the entire affected set."""

import math
import sys
from collections import Counter
from functools import lru_cache
from itertools import combinations, product
from pathlib import Path

from . import friendly_trial as trial
from . import grid_policy, rejoin, triboar_proof
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

HERE = Path(triboar_proof.__file__).parent
PARENT = "fb4dc65a4bf4a386216c13014a19147a7a7dec042c537a8df1cacad9bef86bc2"
ORIGINS = {"area32": (2.5, 2.5), "court-east-aim": (17.5, 2.5), "g33-rim": (-7.5, 2.5)}
DIRECTIONS = {"area32": [0, 0, 0], "court-east-aim": [20, 0, 0], "g33-rim": [-10, 0, 0]}
RULE = "/bookData/0/data/1/entries/9/entries/5/entries/4"


def build(root):
    parent = root / "vault" / PARENT
    if not parent.exists():
        parent = trial.build(root)
    require(parent.name == PARENT, "different projection")
    f = opened(parent)
    f["templates.mjs"] = (HERE / "triboar_templates.mjs").read_bytes()
    f["intersection.json"] = encode(
        {"rule": read("book/book-xdmg.json", RULE), "points": ORIGINS}
    )
    name = "doomvault_approach.mjs"
    f[name] = b"import {covers as inFire,toVertex} from './templates.mjs';\n" + f[name]
    change(
        f,
        name,
        [
            (
                "  const fireFeet=(g,point)=>rule.distance(firePosition(g,point),place(point).xyz);",
                """  const vertices="""
                + encode(ORIGINS).decode()
                + """;
  function inArea(g,where){
    const centre=vertices[where];
    if(!centre)throw Error('unverified landmark '+where);
    return inFire({kind:'fire',centre},{xy:firePosition(g,where).slice(0,2),width:5});
  }""",
            ),
            ("fireFeet(g,where)<=20", "inArea(g,where)"),
            ("fireFeet(h,where)<=20", "inArea(h,where)"),
            ("fireFeet(g,point??at(target))<=20", "inArea(g,point??at(target))", 2),
            ("fireFeet(g,point)<=20", "inArea(g,point)"),
            (
                "    const to=point?place(point).xyz:coords(target);",
                """    if(point){
      const vertex=vertices[point],fee=toVertex(coords(host).slice(0,2),vertex,opt.lane);
      if(fee>150)throw Error('insufficient range');
      note('origin-proof',{token,host,point,vertex,fee,near,cluster});
    }
    const to=point?place(point).xyz:coords(target);""",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    return trial.driver().replace(
        " return {q,patients,changes,",
        """ const originProof=r.history.filter(e=>e.kind==='origin-proof');
 return {q,originProof,patients,changes,""",
    )


def cases(inputs):
    # First paired contact and one later holdout, including all abilities.
    yield from (q for q in trial.cases(inputs) if q["retry"] in (2, 41))


def arc(x):
    r2 = 400 - 2.5**2
    x = min(x, math.sqrt(r2))
    return (x * math.sqrt(max(0, r2 - x * x)) + r2 * math.asin(x / math.sqrt(r2))) / 2


@lru_cache(None)
def fraction(dx, dy):
    """Exact area by the antiderivative of the horizontal circular section."""
    require(dx >= 2.5 and dy >= 2.5 and dx % 5 == dy % 5 == 2.5, "non-vertex origin")

    def until(y):
        return math.sqrt(max(0, 400 - 2.5**2 - y * y))

    lo, hi = dx - 2.5, dx + 2.5
    bottom, top = dy - 2.5, dy + 2.5
    a = min(hi, max(lo, until(top)))
    b = min(hi, max(lo, until(bottom)))
    answer = (5 * (a - lo) + arc(b) - arc(a) - bottom * (b - a)) / 25
    require(abs(answer - 0.5) > 1e-7, "ambiguous half cell")
    grid_policy.consistent(
        (answer >= 0.5) == triboar_proof.circle(dx, dy), "half-square disagreement"
    )
    return min(1, max(0, answer))


def caught(pt, tile):
    return fraction(abs(tile[0] - pt[0]), abs(tile[1] - pt[1])) >= 0.5


def range_cost(mode, caster, point):
    a, b = sorted(math.ceil(abs(point[i] - caster[i]) / 5) for i in (0, 1))
    return (b + (a // 2 if mode == "alternating" else 0)) * 5


def footprints():
    neighbour = [(x, y) for x, y in product(range(-5, 6, 5), repeat=2) if x or y]
    corners = [(x + 2.5, y + 2.5) for x, y in product(range(-25, 25, 5), repeat=2)]
    points = [p for p in corners if not caught(p, (0, 0))]
    totals = Counter()
    for t in combinations(neighbour, 3):
        n = max(sum(caught(p, a) for a in t) for p in points)
        totals[n] += 1
        yield {
            "cells": " ".join(f"{a}/{b}" for a, b in t),
            "best": n,
            "full": sum(all(caught(p, a) for a in t) for p in points),
        }
    require(sum(totals.values()) == 56, "missing neighbourhood")


def vertices(mode, v, origins=ORIGINS, anchors=DIRECTIONS):
    # Resolve all declared candidates, even on an interrupted spell. No terminal
    # outcome or score is an input to the second area calculation.
    living = {x["token"]: x for x in v["contest"] if x["kind"] == "proxy-declare"}
    outcomes = {x["token"]: x for x in v["contest"] if x["kind"] == "proxy-result"}
    proofs = []
    for e in v["changes"]:
        if e["kind"] != "option-aim":
            continue
        d = living[e["token"]]
        for opt in e["decision"]["options"]:
            label = opt["where"]
            require(
                label in origins and opt["centre"] == anchors[label],
                "unknown tactical lane",
            )
            point = origins[label]
            distance = range_cost(mode, d["from"], point)
            covered = {
                x["id"] for x in e["decision"]["seen"] if caught(point, x["position"])
            }
            grid_policy.consistent(
                distance <= 150 and set(opt["cluster"] + opt["allies"]) == covered,
                "changed set at vertex",
            )
            if d["point"] != label:
                continue
            result = outcomes[e["token"]]
            for check in result["checks"]:
                grid_policy.consistent(
                    caught(point, check["position"]), "outside sphere"
                )
            proofs.append(
                {
                    "kind": "origin-proof",
                    "token": e["token"],
                    "host": e["host"],
                    "at": e["at"],
                    "point": label,
                    "vertex": list(point),
                    "fee": distance,
                    "near": opt["allies"],
                    "cluster": opt["cluster"],
                }
            )
    return proofs


if __name__ == "__main__":
    root = Path(sys.argv[1])
    p = build(root)
    print(p.name, digest(driver()), flush=True)
    rejoin.execute(
        root, int(sys.argv[2]), p, driver(), "corners", list(cases(rejoin.frozen()))
    )
