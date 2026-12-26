"""Continue only from the correct parent; do not propagate changed actions back in time."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import fork_audit as day
from . import return_checkpoint as post
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

ridge = post.ridge
f = post.f
start = ridge.control.start
MAIN = ("west", "second", "more")
POLICIES = ("shelter", "base", "offer")
EXPLORE = ("alone", "wide", "no-link", "file")
PROBE = 16


def patch(files):
    f.change(
        files,
        "adventure/ambush.mjs",
        [
            (
                "(w.remainingGuard&&!w.earlier&&!w.surge)",
                "(w.remainingGuard&&w.crew.length&&!w.earlier&&!w.surge)",
            ),
            (
                "      !npc.interior().entry&&light>s.now+36,",
                """      (!npc.interior().entry||trip.belowExit?.clear)&&light>s.now+36,""",
            ),
            (
                "    if(!fight('h8'))return end(npc.interior().blocked?'mouth-open':npc.interior().separated?'split-open':'cave-open');",
                """    if(!fight('h8')){
      const r=npc.interior();
      const why=r.blocked?'mouth-open':r.separated?'split-open':'cave-open';
      if(!deal.baseExit||!r.separated||r.runner||r.escaped||r.alertAt||!r.base||
          !mobile().length||!mobile().every(id=>r.base.includes(id))||!conscious().length)return end(why);
      // The *condition* is certified by the referee. Never tell the characters
      // who is alive above, or grant them the upper party's equipment or proof.
      // Separate no-pursuit test only. No descent through an occupied lip.
      trip.belowExit={at:s.now,crew:mobile(),base:[...r.base],clear:false};
      if(!foot()||!groupAt('h8'))return end(why);
      const lit=log.findLast(t=>t.type==='ignite'&&t.light===light);
      const holder=lit?lit.id:held(striker);
      trip.belowExit.lamp=holder??null;
      if((!mobile().includes(holder)||light<=s.now+60)&&!someone('light')&&!mobile().some(i=>step(i,'ignite')))return end(why);
      for(const id of mobile())if(npc.prone.delete(id)){pause(3);record('stand-up',{id,cost:3});}
      trip.belowExit.clear=true;
      atFoot=true;
      if(!someone('leave-kennel'))return end('below-open');
      if(!someone('travel-party',d=>d.to==='junction'))return end('surface-open');
      prepareLastLeg();
      if(!someone('travel-party',d=>d.to==='village'))return end('surface-open');
      acceptGoods(false);
      return end('returned-from-base');
    }""",
            ),
        ],
    )
    f.change(
        files,
        "adventure/well_practice.mjs",
        [("  return {q,", "  return {q,belowExit:trip.belowExit,")],
    )


def bind(root, path):
    require(not path.resolve().is_relative_to(ROOT.resolve()), "external runs only")
    out = path / "programs"
    out.mkdir(parents=True, exist_ok=True)
    codes = {}
    for name, folder in root.items():
        for tag, h in load(folder, "links").items():
            original = folder / "programs" / h
            verify_bundle(original, h)
            files = opened(original)
            patch(files)
            codes[name + "-" + tag] = seal(out, files).name
    if not (path / "links.gz").exists():
        record(path, "links", codes)
    require(load(path, "links") == codes, "different continuation")
    return codes


def branches(work, west, guard):
    return {
        "west": work / west,
        "second": work / guard / "second",
        "more": work / guard / "more",
    }


def triggered(x, policy):
    stop = day.outcome(x)
    if policy == "offer":
        return (
            stop == "no-response"
            and x["h6state"].get("lost")
            and bool(x["trace"][0]["signs"]["chief"])
        )
    if policy == "base":
        return stop == "split-open" and bool(x["chiefState"].get("base"))
    if policy == "shelter":
        w = x.get("west")
        return (
            stop in ("west-open", "second-west-open")
            and w
            and not w["crew"]
            and w["remainingGuard"]
        )
    raise ValueError(policy)


def question(x, policy):
    q = x["q"]
    if policy == "offer":
        return dict(q, post=True, review="evidence")
    if policy == "base":
        return dict(q, baseExit=True)
    require(policy == "shelter", "unknown policy")
    return q


def parts(folder):
    for source in ("old", "fresh"):
        for k in ridge.old.roads.pool.KEYS:
            for phase in ("aid", "faces"):
                tag = phase + "-" + k
                label = source + "-" + tag
                if (folder / (label + ".gz")).exists():
                    yield label, tag, load(folder, label)


def extra(roots, dest, codes, policy, n):
    for name, root in roots.items():
        for label, tag, rows in parts(root):
            qs = [question(x, policy) for x in rows if triggered(x, policy)]
            if qs:
                ridge.control.launch(
                    dest,
                    dest,
                    policy + "-" + name + "-" + label,
                    codes[name + "-" + tag],
                    qs,
                    n,
                )


def evaluate(prior, earlier, work, west, guard, stage, n):
    roots = branches(work, west, guard)
    if stage == "appointments":
        dest = work / "appointments"
        codes = load(roots["second"], "links")
        for source in ("old", "fresh"):
            for tag, rows in ridge.groups(prior, earlier, work, source):
                qs = [
                    dict(
                        ridge.ask(x, "standard"),
                        edge=24,
                        pursuit="relief",
                        assist=True,
                        report="relay",
                    )
                    for x in rows
                    if missed(x)
                ]
                if qs:
                    ridge.control.launch(
                        dest, roots["second"], source + "-" + tag, codes[tag], qs, n
                    )
        return
    if stage == "pilot":
        dest = work / "pilot"
        code = load(roots["west"], "links")
        for tag, rows in ridge.groups(prior, earlier, work, "old"):
            qs = pilot(rows)
            if qs:
                ridge.control.launch(dest, roots["west"], tag, code[tag], qs, n)
        return
    require(stage in POLICIES, "no contingency")
    dest = work / "follow"
    codes = bind(roots, dest)
    extra(roots, dest, codes, stage, n)


def pilot(rows):
    indices = set(ridge.old.roads.seeds(0, PROBE))
    return [
        ridge.ask(x, m)
        for x in rows
        if x["q"]["seed"] in indices and x.get("west")
        for m in EXPLORE
    ]


def missed(x):
    return x["q"]["route"] == "split" and not x["meeting"] and day.outcome(x) == "down"


if __name__ == "__main__":
    evaluate(*(Path(i) for i in sys.argv[1:4]), *sys.argv[4:7], int(sys.argv[7]))
