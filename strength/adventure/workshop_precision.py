"""A conditional Precision Attack at a real west pillar. Never infer an unknown maneuver."""

import gzip
import json
import sys
from pathlib import Path

from strength.adventure import outpost_entry as entry
from strength.adventure import outpost_trials as baseline
from strength.adventure import shelter_breach as breach
from strength.adventure.chain_catalog import require
from strength.adventure.cove_eye_edition import install
from strength.adventure.validation import digest, encode, verify_bundle
from strength.storage import ROOT

SOURCE = (
    ROOT / "docs/work-notes/adventure-policy-evidence/shelter-20261218/manifest.json"
)
HERE = Path(__file__).resolve().parent
ACTORS = ("Fighter", "Ref")
PLANS = (("two", "physical"), ("now", "physical"), ("two", "mixed"), ("now", "mixed"))
SIGN = json.loads(SOURCE.read_bytes())["strike"]
SHOP = json.loads(SOURCE.read_bytes())["shop"]
seal = breach.LAB.base.seal

PIN = "c0e55760d30bc748a1cbd72af617e12531c0756f392639ff69754c69e728d923"
ARMS = {
    "inactive": (False, 6, "free"),
    "empty": (True, 0, "reserve"),
    "free": (True, 6, "free"),
    "reserve": (True, 6, "reserve"),
    "paid": (True, 6, "paid"),
}


def child(parent, name, mode, shop=False):
    signed = SHOP if shop else SIGN
    require(
        name == "Fighter" and parent.name == signed["versions"][name] and mode in ARMS,
        "no authority over that actor",
    )
    rules = ROOT / "5etools-src/data"
    sub = json.loads((rules / "class/class-fighter.json").read_bytes())[
        "subclassFeature"
    ]
    maneuver = json.loads((rules / "optionalfeatures.json").read_bytes())[
        "optionalfeature"
    ][159]
    require(
        digest([sub[106], sub[110], sub[111], maneuver]) == PIN,
        "review feature changes",
    )
    files = breach.LAB.base.files(parent)
    cfg = json.loads(files["workshop.json"])
    require(
        cfg["picks"][1] == "Fighter:17:0:0:0:0"
        and cfg["rules"]["Pillar Gear"]["row"]["weapon"]
        == ("Rapier" if shop else "Scimitar"),
        "unreviewed action or gear",
    )
    eligible, remaining, plan = ARMS[mode]
    pledge = {
        "owner": "cleric",
        "level": 17,
        "choice": eligible,
        "remaining": remaining,
        "mode": plan,
    }
    files["workshop_precision.mjs"] = (HERE / "workshop_precision.mjs").read_bytes()
    files["precision.json"] = encode(
        {"rule": PIN, "grant": pledge, "parent": parent.name, "rankEligible": False}
    )
    anchor = "    let surgeRound=-1,previousAttack=-1;"
    old = """const natural=Math.max(...faces),total=natural+mod+prof;
        const crit=natural===20,hit=crit||natural!==1&&total>=17;"""
    updated = """const natural=Math.max(...faces),basic=natural+mod+prof;
        const crit=natural===20;
        const precision=account.resolve({id:seat,round,index,natural,
          miss:!crit&&(natural===1||basic<17),die:s=>roll('precision',s,0)});
        const total=basic+precision.add,hit=crit||natural!==1&&total>=17;"""
    install(
        files,
        "workshop_exit.mjs",
        [
            (
                anchor,
                anchor
                + "\n    const account=precisionPool("
                + encode(pledge).decode()
                + ");",
            ),
            (old, updated),
            (
                "hits.push({index,faces,natural,total,crit,hit,base,light,extra,damage,prior,after:column().hp});",
                "hits.push({index,faces,natural,total,crit,hit,base,light,extra,damage,prior,after:column().hp,precision});",
            ),
        ],
    )
    files["workshop_exit.mjs"] = (
        b"import {precisionPool} from './workshop_precision.mjs';\n"
        + files["workshop_exit.mjs"]
    )
    return seal(parent.parent, files)


def setup(root):
    require(root.resolve().is_relative_to(Path("/tmp")), "external scratch")
    out = root / "all"
    actors, _ = baseline.build(out)
    for name in ACTORS:
        origin = entry.actor(actors[name])
        parent = breach.support.version(origin)
        require(
            breach.child(parent, name, True).name == SHOP["versions"][name],
            "different purchase",
        )
        require(
            breach.child(parent, name).name == SIGN["versions"][name],
            "different workshop",
        )
    require(seal(root, breach.driver()).name == SIGN["driver"], "different AI")


def actor(root, name, shop=False):
    signed = SHOP if shop else SIGN
    p = root / "all/bases/workshop_exit" / signed["versions"][name]
    verify_bundle(p, p.name)
    return p


def driver(root):
    d = root / SIGN["driver"]
    verify_bundle(d, d.name)
    return d / "driver.mjs"


def batch(root, name, mode, gate, tactic, n, shop=False):
    signed = SHOP if shop else SIGN
    out = root / ("shop" if shop else "openings") / f"{mode}-{name}-{gate}-{tactic}.gz"
    question = breach.sample(name, gate, "linked", tactic)
    if shop:
        question = [{**q, "shopping": "rapier"} for q in question]
    area = actor(root, name, shop)
    if mode != "base":
        area = child(area, name, mode, shop)
    path = driver(root)
    key = digest([area.name, path.parent.name, question])
    if out.exists():
        old = json.loads(gzip.decompress(out.read_bytes()))
        require(
            old["source"] == key and digest(old["results"]) == old["stamp"],
            "changed replay",
        )
        rows = old["results"]
    else:
        rows = breach.core.prior.field.execute(path, area, question, n)
        dest = out.with_suffix(".part")
        dest.write_bytes(
            gzip.compress(
                encode({"source": key, "results": rows, "stamp": digest(rows)}),
                compresslevel=2,
                mtime=0,
            )
        )
        dest.replace(out)
    require(
        len(rows) == 128
        and [v["q"] for v in rows] == question
        and not any(v["rankEligible"] for v in rows),
        "missing history",
    )
    if mode == "base":
        code = f"{name}-{gate}-linked-{tactic}"
        require(dict(signed["records"])[code] == digest(rows), "original fixture drift")
    return rows


def execute(root, modes, n, shop=False):
    (root / ("shop" if shop else "openings")).mkdir(exist_ok=True)
    for mode in modes:
        for name in ACTORS if mode == "base" else ("Fighter",):
            for gate, tactic in PLANS:
                rows = batch(root, name, mode, gate, tactic, n, shop)
                print(
                    mode,
                    name,
                    gate,
                    tactic,
                    len(rows),
                    sum(not x["pillars"][0]["hp"] for x in rows),
                    flush=True,
                )


if __name__ == "__main__":
    home = Path(sys.argv[1])
    require(
        home.resolve().is_relative_to(Path("/tmp")) and home.resolve() != Path("/tmp"),
        "external working directory",
    )
    require(
        len(sys.argv) in (3, 4, 5) and (len(sys.argv) != 5 or sys.argv[4] == "shop"),
        "unknown CLI condition",
    )
    if sys.argv[2] == "prepare":
        setup(home)
    else:
        execute(
            home, sys.argv[2].split(","), int(sys.argv[3]), sys.argv[4:] == ["shop"]
        )
