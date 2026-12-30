"""Isolate the effect of declaring a social maneuver before a possible failed check."""

import gzip
import hashlib
import itertools
import json
import sys
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

import fixed
import gate
import paired
from milestones import replace

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

HERE = Path(__file__).resolve().parent
SOURCE = "tier-adventure-days/trial/actions.mjs"
ARM = "Fighter/Battle Master/XPHB"
MODES = ("freeFirst", "paidFirst")


def pins():
    out = {}
    for path, tests in {
        "class/class-fighter": (
            ("classFeature", 27, "Tactical Mind"),
            ("subclassFeature", 110, "Improved Combat Superiority"),
            ("subclassFeature", 111, "Relentless"),
        ),
        "optionalfeatures": (("optionalfeature", 42, "Commanding Presence"),),
    }.items():
        p = ROOT / f"5etools-src/data/{path}.json"
        src = json.loads(p.read_bytes())
        for kind, i, k in tests:
            v = src[kind][i]
            require(v["source"] == "XPHB" and v["name"] == k, "check named rule")
            out[k] = digest(v)
    return out


def declare(code, mode):
    require(mode in MODES, "unrecognized priority")
    anchor = "const face=barbsFace(a,d,edge,(opt.edge||0)<0||s==='Stealth'&&p.cls==='Paladin');"
    setup = """const social=i===0 && p.short==='Battle Master'&&p.level>=3 &&
      ['Intimidation','Persuasion'].includes(s)&&
      p.skillTraits.some(v=>v[0]==='skilldie'&&v[1]==='Combat Superiority'&&v[2].includes(s));
    let size=0;
    if(social){
      const prior=a.maneuver;
      if(PAID_FIRST&&prior>0){a.maneuver--;size=p.level>=18?12:p.level>=10?10:8;}
      else size=career.maneuver(a);
      this.w.sceneCount?.(size?(prior===a.maneuver?'freeManeuver':'paidManeuver'):'noDie');
    }
    """.replace("PAID_FIRST", "true" if mode == "paidFirst" else "false")
    code = replace(code, anchor, setup + anchor)
    anchor = "if(total<dc&&inspiration)total+=d.die(inspiration);"
    code = replace(
        code,
        anchor,
        """if(size){
      const base=total;
      total+=d.die(size);
      if(base>=dc)this.w.sceneCount?.('alreadyEnough');
      else if(total>=dc)this.w.sceneCount?.('maneuverSuccess');
    }
    """
        + anchor,
    )
    anchor = "if(total<dc&&p.skillTraits.some(v=>v[0]==='skilldie'&&v[2].includes(s)))"
    code = replace(code, anchor, anchor.replace("if(total", "if(!social&&total"))
    anchor = "if(total+n>=dc){a.wind--;total+=n;}"
    return replace(
        code,
        anchor,
        "if(total+n>=dc){a.wind--;total+=n;if(size)this.w.sceneCount?.('secondWind');}",
    )


def seal(root, where, mode):
    fixed.validate(root)
    files = {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in root.rglob("*")
        if p.is_file() and p.name != "adventure-engine.json"
    }
    files[SOURCE] = declare(files[SOURCE].decode(), mode).encode()
    record = {k: hashlib.sha256(v).hexdigest() for k, v in files.items()}
    home = where / digest(record)
    for k, v in files.items():
        p = home / k
        if p.exists():
            require(p.read_bytes() == v, "changed trial")
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(v)
    (home / "paired-input.json").write_bytes(encode(record))
    fixed.bind(home, where / "instruments")
    return home


def expected(main, tactical=False):
    # One d6 can come before or after Second Wind. A miss spends no Second Wind.
    totals = Counter()
    for face, die, mind, honed in itertools.product(
        range(1, 21), range(1, main + 1), range(1, 11), range(1, 7)
    ):
        need = 21 - face - die
        first = tactical and 0 < need <= 6
        if first:
            need -= honed
        wind = need > 0
        if wind:
            need -= mind
        later = tactical and not first and 0 < need <= 6
        if later:
            need -= honed
        totals["pass"] += int(need <= 0)
        totals["wind"] += int(wind and need <= 0)
        totals["honed"] += int(first or later)
    return {k: F(v, 1200 * main) for k, v in totals.items()}


def apply(area, where, mode):
    where.mkdir(exist_ok=True)
    (where / "packets").mkdir(exist_ok=True)
    programs = {}
    for r in sorted((area / "packets").glob("06-*.gz")):
        source = paired.read(r)
        require(source["name"] == ARM, "unreviewed participant")
        key = source["after"]
        if key not in programs:
            programs[key] = seal(area / "revision" / key, where / "revision", mode).name
        source["after"] = programs[key]
        (where / "packets" / r.name).write_bytes(gzip.compress(encode(source), mtime=0))
    target = where / "data"
    fixed.drive(where, target, list(range(3, 21)), ["after"], [])
    report = []
    for p in sorted(target.glob("06-*-after.gz")):
        base = paired.read(area / "data" / p.name)
        observed = paired.read(p)
        for (d, t, s, b), (di, ti, si, r) in zip(
            base["results"], observed["results"], strict=True
        ):
            require((d, t, s) == (di, ti, si), "different pairs")
            v = b["candidate"]
            w = r["candidate"]
            before = v["values"]
            after = w["values"]
            diffs = Counter()
            for a, h in zip(before, after, strict=True):
                delta = paired.units(h[0]) - paired.units(a[0])
                diffs["won" if delta > 0 else "lost" if delta < 0 else "same"] += 1
                diffs["amount"] += delta
            report.append(
                [
                    base["level"],
                    d,
                    t,
                    s,
                    v["policy"],
                    w["policy"],
                    dict(diffs),
                    w["costs"],
                    digest([before, after]),
                ]
            )
    require(len(report) == 360, "incomplete")
    control = paired.read(where / "packets/06-17.gz")
    home = where / "revision" / control["after"]
    test = gate.program(home, where / "controlled")
    f = where / "one.json"
    f.write_bytes(encode(fixed.kit(where, control, "after")[1]))
    r = next(
        iter(
            run_jobs(
                [
                    Job(
                        "exact",
                        ["node", "--v8-pool-size=1", str(test), str(f)],
                        timeout=270,
                    )
                ],
                1,
            )
        )
    )
    require(not r.exitcode and not r.error and not r.timed_out, "unable to enumerate")
    proof = json.loads(r.stdout)
    for row in proof:
        require(row["mod"] == -1 and row["floor"] == 1, "changed speaker")
        comparison = expected(8 if mode == "freeFirst" else 10, area.name == "paid")
        for want, index in [("pass", None), ("wind", 0), ("maneuver", 3), ("honed", 6)]:
            paid = sum(
                F(n, d) * (y if index is None else e[index])
                for d, y, e, n in row["counts"]
            )
            require(
                paid == comparison.get(want, F(int(mode == "paidFirst"))),
                "dice or payment mismatch",
            )
    (where / "witness.json").write_bytes(
        encode(
            {
                "method": mode,
                "rows": report,
                "native": programs,
                "proof": proof,
                "sources": pins(),
                "rankEligible": False,
            }
        )
    )
    print(mode, comparison, len(report), flush=True)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    for mode in MODES:
        for group in ("base", "paid"):
            apply(root / group, root / (mode + "-" + group), mode)
