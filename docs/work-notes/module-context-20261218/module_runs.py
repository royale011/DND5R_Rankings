"""Controlled replays. Use the tested branch, not a website export."""

from pathlib import Path
import json, gzip, subprocess, sys
from copy import deepcopy
from strength.adventure import career_replay as trial, career_bard, inputs
from strength.resources.cold_cards import options
from strength.storage import ROOT
from strength.physical_workers import Job, run_jobs

BASE = ROOT / "docs/work-notes/career-options-20261218"
SEEDS = (104532211, 709364591)
PAIR = {
    "Druid": ("Pass without Trace", "Cure Wounds"),
    "Ranger": ("Pass without Trace", "Aid"),
    "Cleric": ("Silence", "Enhance Ability"),
}

EXTRA = {"Druid": ("Healing Word",), "Ranger": ("Cure Wounds",), "Cleric": ("Spirit Guardians", "Command")}


def open_cards(cls, lv):
    with inputs.full_vocabulary():
        q = options(cls, lv, 0, 0)[0][1]
        (p,) = q
        s = deepcopy(p)
    old, new = PAIR[cls]
    roles = json.loads((ROOT / "5etools-src/data/generated/gendata-spell-source-lookup.json").read_bytes())[
        "xphb"
    ]
    spells = {
        r["name"]: r
        for r in json.loads((ROOT / "5etools-src/data/spells/spells-xphb.json").read_bytes())["spell"]
        if r["source"] == "XPHB"
    }
    assert old in s["known"] and old in s["releasable"] and new in s["longBook"] and new not in s["known"]
    assert s["prepCapacity"] == len(s["releasable"]) and s["cls"] == cls and s["level"] == lv
    for spell in (old, new):
        assert roles[spell.lower()]["class"]["XPHB"][cls] and s["slots"][spells[spell]["level"] - 1] > 0
        assert spell not in s["free"] and spell not in s["ritual"]
        assert not isinstance(spells[spell]["components"].get("m"), dict)
    # No new intelligence and no later task-driven preparation in this control.
    s.update(releasable=[], prepCapacity=0, shortBook=[], longBook=[], flex=[], trackPanel=True)
    t = deepcopy(s)
    t["known"] = [new if x == old else x for x in s["known"]]
    assert set(t["known"]) ^ set(s["known"]) == {old, new}
    cards = {old: s, new: t}
    for omitted in EXTRA[cls]:
        assert omitted in p["releasable"] and omitted not in set(p["free"] + p["ritual"])
        u = deepcopy(s)
        u["known"] = [new if x == omitted else x for x in s["known"]]
        assert set(u["known"]) ^ set(s["known"]) == {omitted, new}
        cards["omit " + omitted] = u
    return cards, {k: trial.sha(v) for k, v in cards.items()}


def run_level(folder, level):
    src = json.loads(gzip.decompress((folder / f"{level}.gz").read_bytes()))
    spec = src["base"]
    run = folder / "engines" / src["engines"]["named"] / "counter.mjs"
    jobs = trial.jobs(spec, True)[:20]
    spec.update(jobs=jobs, samples=256)
    spec["profiles"].append(None)
    store = []
    base_ref = None
    bard, world = career_bard.funded(level)
    for cls in ("Bard", "Cleric", "Druid", "Ranger"):
        if cls == "Bard":
            selected = {k: v[0] for k, v in bard.items() if k != "adept_at8_coverage"}
            sig = {k: v[2] for k, v in bard.items()}
        else:
            selected, sig = open_cards(cls, level)
        spec["identities"]["candidate"] = cls
        # Each variant sees precisely the same comparison team.
        for label, hero in selected.items():
            for spell in hero["known"]:
                if spell not in spec["world"]["spells"]:
                    spec["world"]["spells"][spell] = world["spells"][spell]
        for label, hero in selected.items():
            hero["trackPanel"] = True
            spec["profiles"][-1] = hero
            spec["jobs"] = jobs + [dict(j, seed=SEEDS[i % 2], samples=512) for i, j in enumerate(jobs)]
            result = subprocess.run(
                ["node", "--v8-pool-size=1", str(run)],
                input=trial.encode(spec),
                capture_output=True,
                timeout=180,
            )
            if result.returncode:
                raise ValueError(result.stderr[-900:])
            current = json.loads(result.stdout)
            ref = [r["seats"]["reference"]["mean"][0] for r in current]
            if base_ref is None:
                base_ref = ref
            assert base_ref == ref, (cls, level, label)
            for i, (r, j) in enumerate(zip(current, spec["jobs"], strict=True)):
                assert r["samples"] == j.get("samples", 256) and r["seed"] == j["seed"]
                a = r["seats"]["candidate"]
                b = r["seats"]["reference"]
                costs = {k[4:]: v for k, v in a["costs"].items() if k.startswith("use/")}
                store.append(
                    dict(
                        cls=cls,
                        l=level,
                        choice=label,
                        proof=sig[label],
                        sample=r["samples"],
                        seed=r["seed"],
                        team=j["team"],
                        task=j["task"],
                        own=a["mean"][0],
                        ref=b["mean"][0],
                        net=100 * (a["mean"][0] - b["mean"][0]),
                        paid=costs,
                    )
                )
    (folder / f"checks-{level}.json").write_bytes(trial.encode(store))


def start(folder, count):
    folder.mkdir()
    trial.prepare(folder)
    plan = json.loads((folder / "plan.json").read_bytes())
    proof = json.loads((BASE / "report.json").read_bytes())
    assert plan["engines"] == proof["engines"]
    home = folder / "engines" / plan["engines"]["named"]
    code = (home / "function_vector_driver.mjs").read_text()
    anchor = "const value=old.apply(this,args);"
    assert code.count(anchor) == 1
    code = code.replace(
        anchor,
        anchor
        + "if(method==='pay'&&value&&this.p.trackPanel)world.sceneCount?.('use/'+args[0]+'/'+args[1][0]);",
    )
    (home / "counter.mjs").write_text(code)
    tasks = [
        Job(str(l), (sys.executable, "-B", __file__, str(folder), "level", str(l)), timeout=600)
        for l in range(5, 21)
    ]
    for r in run_jobs(tasks, count):
        if r.error or r.timed_out or r.exitcode:
            raise ValueError((r.key, r.error, r.stderr.decode("utf8", "replace")[-950:]))
        print(r.key, flush=True)
    combined = [r for l in range(5, 21) for r in json.loads((folder / f"checks-{l}.json").read_bytes())]
    (folder / "panel.json.gz").write_bytes(gzip.compress(trial.encode(combined), mtime=0))
    print(len(combined))


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("enable assertions")
    target = Path(sys.argv[1]).resolve()
    if target.is_relative_to(ROOT):
        raise ValueError("need an external directory")
    if sys.argv[2] == "level":
        run_level(target, int(sys.argv[3]))
    else:
        start(target, int(sys.argv[2]))
