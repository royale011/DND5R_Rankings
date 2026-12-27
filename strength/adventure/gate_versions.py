"""Rebuild the paired Mountain Door approach. Do not extend to an unplayed route."""

import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import product
from pathlib import Path

from strength.adventure import benefit_review as shifts
from strength.adventure import burden_gate as prior
from strength.adventure import edition_changes
from strength.adventure import formation_cases as units
from strength.adventure import monster_editions as mm
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.continuity_edition import install, opened, seal
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import Job, run_jobs

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/gate-versions-20261227"
SCRIPT = Path(__file__).with_suffix(".mjs")
PROGRAM = HERE / "gate_arms.mjs"
VERSIONS = ("MM", "XMM", "night", "kit", "MM-fire", "XMM-fire")
SOURCES = {
    "cleric": "98ef4e1ab70292639ceb73a6274a663eccbe756880fb7add5e28f4ed398765f7",
    "reference": "f4ec890f4ea8c8d50f7fc88466b3a5cd88462b3cc23d1a1cfbbf035fe505e222",
}
DUTY = ("sentries", "rift", "archers", "Great Ulfe")


def equipment():
    selected = {
        "Mace": ("1d6", None),
        "Greataxe": ("1d12", None),
        "Javelin": ("1d6", "30/120"),
        "Heavy Crossbow": ("1d10", "100/400"),
        "Longbow": ("1d8", "150/600"),
    }
    gear = {
        x["name"]: x
        for x in read("items-base.json", "/baseitem")
        if x["source"] == "XPHB" and x["name"] in selected
    }
    require(
        selected == {k: (v["dmg1"], v.get("range")) for k, v in gear.items()},
        "different weapons",
    )
    return digest(gear)


def update(blob, version):
    require(version in VERSIONS, "unapproved comparison")
    binding = json.loads(blob)
    binding["fireAtFallen"] = version.endswith("-fire")
    version = version.removesuffix("-fire")
    binding["manual"] = version
    edition = "MM" if version == "MM" else "XMM"
    stats = binding["monsters"]
    for label in ("Orc", "Orog", "Ogre"):
        x = mm.ordinary(label, edition, source="MM", variant=False)
        pos = list(mm.book(edition)).index(x["name"].casefold())
        url = (
            f"5etools-src/data/bestiary/bestiary-{edition.lower()}.json#/monster/{pos}"
        )
        require(
            not any(x.get(k) for k in ("save", "immune", "resist", "conditionImmune")),
            "resolve saves and immunities",
        )
        ac = x["ac"][0]
        live = stats[label] | {
            "sourceRef": url,
            "source": edition,
            "ac": ac if type(ac) is int else ac["ac"],
            "hp": x["hp"]["average"],
            "speed": x["speed"]["walk"],
            "passive": x["passive"],
            "init": mm.modifier(x),
            "save": [
                (x[k] - 10) // 2 for k in ("str", "dex", "con", "int", "wis", "cha")
            ],
        }
        require(version != "MM" or stats[label] == live, "control changed")
        stats[label] = live
        binding["refs"][label] = {"ref": url, "sha256": digest(x)}
    stats["Great Ulfe"].update(
        {
            k: v
            for k, v in stats["Ogre"].items()
            if k not in ("name", "source", "sourceRef")
        }
    )
    if version != "MM":
        cards = mm.book("XMM")
        require(
            [t["name"] for t in cards["tough"]["trait"]] == ["Pack Tactics"]
            and [t["name"] for t in cards["berserker"]["trait"]] == ["Bloodied Frenzy"]
            and not cards["tough"].get("senses")
            and not cards["berserker"].get("senses"),
            "changed tactics",
        )
    require(all(k in binding["refs"] for k in DUTY), "check chapter")
    return encode(binding)


def patch(base, root, arm, version):
    require(base.name == SOURCES[arm], "different party")
    f = opened(base)
    f[prior.B] = update(f[prior.B], version)
    f["adventure/gate_arms.mjs"] = PROGRAM.read_bytes()
    text = prior.old.TURNS
    f[text] = b"import {arm,pack,weaponFor,usable} from './gate_arms.mjs';\n" + f[text]
    install(
        f,
        text,
        [
            (
                "gaps.set(reason,{reason,sourceRef});",
                """if(!gaps.size) history.push({action:'evidence-stop',at:clock(),reason,health:day.party.map(health)});gaps.set(reason,{reason,sourceRef});""",
            ),
            (
                "    if(role==='sentry')m.passive-=2;",
                "    arm(r,binding.manual);if(role==='sentry')m.passive-=2;",
            ),
            (
                "    if(day.party[i].dead||x<=20||r.e.hp<=0)return false;",
                """    if(day.party[i].dead||x<=20||r.e.hp<=0)return false;
    const at=point(x,lane[i]);
    if(illumination(at,pcHeight(i)).kind==='dark' && distance(at,r.point)>r.load.dark)return false;""",
            ),
            (
                "channel:'brief warning on sender turn; clear 60-foot Orc darkvision/speech line'",
                "channel:'spoken warning in Orc toward the known bridge post within 60 ft'",
            ),
            (
                "const weapon=opportunity?(['Greataxe','Javelin'].includes(r.weapon)?r.weapon:'Unarmed Strike'):melee?'Greataxe':r.archer?'Longbow':'Javelin';",
                """const weapon=weaponFor(r,opportunity,melee),profile=usable(r,weapon,melee);
    need(profile,'no weapon');""",
            ),
            (
                "if(d>(bow?600:melee?5+1e-8:120))return;",
                "if(d>profile.max+1e-8)return;",
            ),
            (
                "const ammo=bow?'arrows':weapon==='Javelin'&&!melee?'javelins':null;",
                "const ammo=profile.ammo;",
            ),
            (
                "const attackerVisible=sight(i,r),advantage=!attackerVisible",
                """const nearby=pack(r,rows,pcPoint(i),distance,bridge);
    const frenzy=binding.manual!=='MM'&&r.id==='Yarrack'&&2*r.e.hp<=r.e.m.hp;
    const attackerVisible=sight(i,r),advantage=frenzy||nearby||!attackerVisible""",
            ),
            ("bow&&d>150||!bow&&!melee&&d>30", "d>profile.near+1e-8"),
            ("||bow&&pc.some(", "||!melee&&pc.some("),
            (
                "strength=r.e.m.name==='Orog'?4:3,q=roll(day.r,bow?3:strength+2,",
                "q=roll(day.r,profile.bonus,",
            ),
            (
                "unarmed?4:day.r.sum(critical?2:1,bow?8:weapon==='Greataxe'?12:6)+(bow?1:strength)",
                "profile.flat+(unarmed?0:day.r.sum(critical?2:1,profile.die))",
            ),
            (
                "weapon,heldWeapon:r.weapon,actorId:r.id",
                "weapon,nearby,frenzy,heldWeapon:r.weapon,actorId:r.id",
            ),
            (
                "const range=distance(r.point,pcPoint(i)),ammo=r.archer?'arrows':'javelins';",
                """const range=distance(r.point,pcPoint(i)),ammo=usable(r,r.load.ranged,false)?.ammo;
    if(!ammo&&range>5+1e-8){guardDodge(r,'hold-the-pass',{range});return;}""",
            ),
            (
                "const q=roll(day.r,5,11),raw=q.hit?day.r.sum(q.critical?2:1,12)+3:0;",
                """const power=r.e.m.save[0];
            const q=roll(day.r,power+2,11),raw=q.hit?day.r.sum(q.critical?2:1,12)+power:0;""",
            ),
            (
                "if(name==='Sacred Flame'&&dodging)",
                "if(name==='Sacred Flame'&&(dodging||binding.manual!=='MM'&&r.id==='Yarrack'&&2*r.e.hp<=r.e.m.hp))",
            ),
        ],
    )
    install(
        f,
        prior.R,
        [
            (
                "&&d<=120&&portal",
                "&&(binding.fireAtFallen||able(day.party[i]))&&d<=(r.load.ranged==='Heavy Crossbow'?400:120)&&portal",
            )
        ],
    )
    return seal(root, f)


def issue(root):
    original = prior.old.gate.build(root / "cold")["ordinary"]
    return {
        arm: units.adapt(root, "1E", prior.build(root, original, arm, False)[0])
        for arm in SOURCES
    }


PACES = ("ordinary", "fast")
CASES = tuple(i + n for i in (18492101, 19351601) for n in range(32))
COUNTS = (
    "opened",
    "withdrawn",
    "deadBeforeEntry",
    "dead",
    "alive",
    "spell",
    "warning",
    "arrivals",
    "bow",
    "bolts",
    "javelin",
    "fallen",
    "oldYarrack",
    "pack",
    "hits",
    "damage",
    "material",
    "lower",
    "upper",
)


def run(root, workers):
    require(
        0 < workers <= 16
        and not root.exists()
        and not root.resolve().is_relative_to(ROOT.resolve()),
        "fresh external runtime",
    )
    root.mkdir(parents=True)
    bases = issue(root)
    requests = []
    folders = {}
    for arm, v in product(SOURCES, VERSIONS):
        d = patch(bases[arm], root, arm, v)
        folders[arm, v] = d
        for p in PACES:
            for j in range(0, len(CASES), 4):
                args = [
                    {"seed": s, "pace": p, "arm": arm, "version": v}
                    for s in CASES[j : j + 4]
                ]
                requests.append(
                    Job(
                        str(len(requests)),
                        [*prior.NODE, str(SCRIPT), str(d), json.dumps(args)],
                        timeout=210,
                    )
                )
    results = []
    for job in run_jobs(requests, workers):
        require(
            job.exitcode == 0
            and not job.error
            and not job.timed_out
            and not job.stdout_truncated,
            "invalid replay " + job.key + job.stderr.decode(errors="replace")[-440:],
        )
        results.extend(map(json.loads, job.stdout.splitlines()))
    for path in folders.values():
        verify_bundle(path, path.name)
    (root / "raw.json").write_bytes(encode(results))
    return results


def limits(t):
    return Fraction(t["lower"], 2 * t["n"]), Fraction(t["upper"], 2 * t["n"])


def group(records):
    keys = {}
    actions = []
    for q in records:
        k = q["arm"], q["version"], q["pace"], q["seed"]
        require(
            k not in keys
            and q["rankEligible"] is False
            and 0 <= q["lower"] <= q["upper"] <= 2
            and q["lower"] == q["opened"] + q["withdrawn"]
            and q["withdrawn"] <= q["opened"]
            and q["opened"] == int(q["entrants"] == 4)
            and 0 <= q["entrants"] <= 4
            and q["dead"] + q["alive"] <= 4
            and len(q["enteredBy"]) == len(q["deadBy"]) == 4
            and set(q["enteredBy"] + q["deadBy"]) <= {"0", "1"}
            and q["enteredBy"].count("1") == q["entrants"]
            and q["deadBy"].count("1") == q["dead"]
            and q["deadBeforeEntry"]
            == sum(
                x == "0" and y == "1"
                for x, y in zip(q["enteredBy"], q["deadBy"], strict=True)
            )
            and q["upper"] == (0 if q["deadBeforeEntry"] else 1 if q["dead"] else 2)
            and q["maxPoint"] <= 100
            and (q["version"].endswith("-fire") or not q["fallen"])
            and not (q["arm"] == "reference" and q["spell"]),
            "unbound gate",
        )
        keys[k] = q
    conditions = list(product(SOURCES, VERSIONS, PACES, CASES))
    require(set(keys) == set(conditions), "missing or excess sample")
    # The two control parties may have different equipment. Comparisons
    # across monster editions cannot silently change that same party's kit.
    bucket = defaultdict(Counter)
    for arm, v, pace, seed in conditions:
        q = keys[arm, v, pace, seed]
        prior_q = keys[arm, "MM", pace, seed]
        main = keys[arm, "XMM", pace, seed]
        require(
            q["initiative"] == keys["cleric", "MM", "ordinary", seed]["initiative"]
            and q["before"] == prior_q["before"]
            and q["rawDead"] >= q["dead"],
            "unpaired seed",
        )
        require(v not in ("XMM", "night") or q["oldYarrack"] == 0, "unearned spear")
        require(v not in ("MM", "kit") or q["bolts"] == 0, "unearned bolts")
        if v == "night":
            require(q["trace"] == main["trace"], "review sight and lighting")
        actions.append({k: q[k] for k in sorted(q)})
        for j in (CASES.index(seed) // 32, 2):
            c = bucket[arm, v, pace, j]
            c.update({k: q[k] for k in COUNTS})
            c.update(
                n=1,
                other=int(bool(q["issue"])),
                regroup=int(q["end"] == "regroup-at-outer-edge"),
                differs=int(q["trace"] != prior_q["trace"]),
                allDown=int(not q["alive"]),
            )
    summary = []
    for (arm, v, p, b), c in sorted(bucket.items()):
        require(c["n"] == (64 if b == 2 else 32), "wrong batch")
        lo, hi = limits(c)
        summary.append(
            {
                "arm": arm,
                "version": v,
                "pace": p,
                "batch": b,
                **c,
                "confirmed": lo,
                "possible": hi,
                "rankEligible": False,
            }
        )
    history = data(edition_changes.PUBLIC / "history.csv")
    effects = []
    for before, after in (
        ("MM", "XMM"),
        ("XMM", "night"),
        ("XMM", "kit"),
        ("MM-fire", "XMM-fire"),
        ("XMM", "XMM-fire"),
        ("MM", "MM-fire"),
    ):
        for pace, b in product(PACES, range(3)):
            label = f"1E/{pace}/{before}-to-{after}"
            c = [bucket[arm, v, pace, b] for arm in SOURCES for v in (before, after)]
            out = shifts.flow(
                label, "Cleric", "", pace, "entry-return", "Ref", c, limits
            )
            if b == 2:
                history.append(
                    {
                        "scope": label,
                        "n": 1,
                        **{k: int(k == out["known"]) for k in shifts.LABELS},
                    }
                )
            effects.append({"batch": b, **out})
    return {
        "summary": summary,
        "paired": effects,
        "history": history,
        "sessions": actions,
    }


def validate():
    return {
        "program": sha(Path(__file__).read_bytes()),
        "resolver": sha(Path(mm.__file__).read_bytes()),
        "load": sha(PROGRAM.read_bytes()),
        "scene": sha(SCRIPT.read_bytes()),
        "weapons": equipment(),
        "prior": sha((edition_changes.PUBLIC / "evidence.json").read_bytes()),
        "source": {
            k: digest(mm.ordinary(k, "XMM", source="MM", variant=False))
            for k in ("Orc", "Orog", "Ogre")
        },
        "parents": SOURCES,
        "rankEligible": False,
    }


def build(out=None, root=None, workers=1):
    meta = validate()
    if out is None:
        prior_meta = json.loads((PUBLIC / "evidence.json").read_bytes())
        files = prior_meta.pop("tables")
        require(meta == prior_meta, "updated inputs")
        for (name, n, h), (target, count) in zip(
            files,
            (
                ("summary.csv", 72),
                ("paired.csv", 36),
                ("history.csv", 2259),
                ("sessions.csv.gz", 1536),
            ),
            strict=True,
        ):
            require(
                name == target
                and n == count
                and sha((PUBLIC / name).read_bytes()) == h
                and len(data(PUBLIC / name)) == n,
                "changed output",
            )
        return
    require(
        root is not None
        and not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "fresh external result",
    )
    tables = group(run(root, int(workers)))
    out.mkdir()
    meta["tables"] = [
        save(out, k, v, compress=k == "sessions") for k, v in tables.items()
    ]
    (out / "evidence.json").write_bytes(encode(meta))
    print(meta["tables"])


if __name__ == "__main__":
    if len(sys.argv) == 1:
        build()
    else:
        build(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
