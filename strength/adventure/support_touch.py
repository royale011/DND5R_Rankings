"""1A: one local movement or a full approach turn before animal handling."""

import json
from collections import defaultdict
from pathlib import Path

from strength.storage import ROOT

from . import advance_after as post
from . import advance_kennel as before
from . import advance_runs as upstream
from . import well_grid
from .advance_report import PUBLIC
from .captive_report import data
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

HERE = Path(__file__).parent
KINDS = ("still", "same", "extra")


def build(shade, root):
    require(not root.resolve().is_relative_to(ROOT.resolve()), "external only")
    upstream.programmes(shade, root / "road")
    post.programmes(root / "road", root / "exit")
    parents = before.programmes(root / "exit", root / "kennel")

    def extend(name, how):
        folder = root / "kennel" / "programs"
        files = opened(folder / name)
        key = "adventure/ambush.mjs"
        s = files[key].decode()
        a = s.index("  const feetTo=i=>{")
        b = s.index("  localTask('settle-wolves'", a)
        snippet = (
            (HERE / "support_touch.js.inc").read_text().replace("MODE", json.dumps(how))
        )
        change(
            files,
            key,
            [
                (
                    "import {range as cellRange}",
                    "import {walk as supportWalk,inside as insideZone,range as cellRange}",
                ),
                (s[a:b], snippet + "\n"),
                (
                    "      if(deal.follow!=='hostile'&&canGuideH3(best.id)){",
                    """      if(deal.follow!=='hostile'&&supportMode==='extra'&&supportRoute(best.id)?.paid>0){
        offerTo=best.id;
        attempt('cleric','approach-handler','position');
        offerTo=null;
      }
      if(deal.follow!=='hostile'&&canGuideH3(best.id)){""",
                ),
            ],
        )
        return seal(folder, files).name

    return {how: {k: extend(v, how) for k, v in parents.items()} for how in KINDS}


def candidates():
    rows = data(PUBLIC / "kennel.csv")
    groups = defaultdict(list)
    for r in rows:
        if r["plan"] not in ("touched", "neutralHelp"):
            continue
        groups[r["side"], r["case"], r["plan"]].append(r)
    for (side, loc, rule), group in groups.items():
        before = upstream.queries("ordinary", loc, side)
        requests = []
        for r in group:
            (q,) = [
                q
                for q in before
                if (q["seed"], q["level"], q["grid"], q["driver"])
                == (int(r["seed"]), int(r["level"]), r["grid"], r["driver"])
            ]
            requests.append(q | {"follow": rule})
        yield side, group, requests


def run(shade, root, n):
    codes = build(shade, root)
    for side, group, qs in candidates():
        for kind, code in codes.items():
            p = root / (digest([code, side, qs]) + ".json")
            if not p.exists():
                items = well_grid.play(root / "kennel", code, qs, side, n)
                with p.open("xb") as h:
                    h.write(encode(items))
            else:
                items = json.loads(p.read_bytes())
            require([r["q"] for r in items] == qs, "changed sample")
            print(
                side,
                kind,
                group[0]["plan"],
                sum(bool(r["follow"].get("guidance")) for r in items),
                len(qs),
                flush=True,
            )
    (root / "codes.json").write_bytes(encode(codes))
