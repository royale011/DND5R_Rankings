"""Paired, unscored book study. Opening decisions never receive an adventure or its result."""

import gzip
import json
import shutil
import subprocess
import sys
from collections import defaultdict
from copy import deepcopy
from pathlib import Path

from strength.adventure import career_replay as trial
from strength.adventure import career_wizard as books
from strength.adventure import inputs
from strength.adventure.field_profiles import require
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from .routine_preparation import (
    ATTACK,
    FAMILIAR,
    LANGUAGE,
    Assignment,
    WizardOpening,
    after_purchase,
    prepare_wizard,
    reserve_order,
)

SEEDS = (262715233, 718548143)
ARMS = (
    "legacy",
    "absent",
    "absentFamiliar",
    "repack",
    "interpreter",
    "quiet",
    "present",
    "ordinary",
    "earlier",
    "focus",
    "focusPet",
)


def get(f):
    return json.loads(f.read_bytes())


def load(f):
    return json.loads(gzip.decompress(f.read_bytes()))


def write(f, x):
    f.write_bytes(trial.encode(x))


def save(f, x):
    f.write_bytes(gzip.compress(trial.encode(x), mtime=0))


def instrument(bookroot, folder):
    # Isolate the legacy comparison. Never edit the signed/public runtime.
    shutil.copytree(bookroot, folder)

    def change(target, old, new):
        f = folder / target
        text = f.read_text()
        require(text.count(old) == 1, "old runner changed: " + target)
        f.write_text(text.replace(old, new))

    change(
        "published-coverage/task_permissions.mjs",
        "return actor.prepared.has('Find Familiar')||actor.p.ritual.has('Find Familiar')||",
        """const available=actor.p.routinePet;
  if(available===undefined)throw Error('missing familiar condition');
  if(available)actor.w.sceneCount?.('familiar/'+(actor.p.routineTracked?'candidate':'companion'));
  return available||""",
    )
    change(
        "tier-adventure-days/trial/actors.mjs",
        "const materialOk=!costly||options.material;",
        "const materialOk=!costly||((!p.routineNoStock||(p.routineEye&&n==='Clairvoyance'))&&options.material);",
    )
    # These two XPHB Wizard features waive the slot only. Other class-specific
    # component exemptions and Wish continue through their own routes.
    for expression in ("p.mastery.has(n)", "p.free.has(n)"):
        change(
            "tier-adventure-days/trial/actors.mjs",
            "if(" + expression + "&&",
            "if((!p.routineNoStock||!costly||!p.routineTracked||(p.routineEye&&n==='Clairvoyance'))&&"
            + expression
            + "&&",
        )
    change(
        "function_vector_driver.mjs",
        "const value=old.apply(this,args);",
        """const value=old.apply(this,args);
    if(method==='pay' && value){
      const name=args[0], route=args[1][0],m=this.w.spells[name]?.material;
      if(this.p.routineNoStock && !(this.p.routineEye&&name==='Clairvoyance') && (m?.cost>0||m?.consume) && ['slot','ritual','arcanum','free','mastery'].includes(route))throw Error('unfunded material: '+name);
      if(this.p.routineTracked)world.sceneCount?.('paid/'+name+'/'+route);
    }""",
    )


def sources(folder):
    trial.prepare(folder)
    plan = get(folder / "plan.json")
    root = folder / "engines" / plan["engines"]["named"]
    require(
        plan["engines"] == get(ROOT / "docs/work-notes/career-options-20261218/report.json")["engines"],
        "engine drift",
    )
    instrument(root, folder / "runner")
    study = folder / "study"
    (study / "in").mkdir(parents=True)
    books.assemble(folder, study)
    write(study / "spells.json", inputs.produce("Wizard/Abjurer/XPHB", 10)["world"]["spells"])


def material(spell):
    m = spell["material"]
    return isinstance(m, dict) and (m.get("cost", 0) > 0 or bool(m.get("consume")))


def projects(folder):
    study = folder / "study"
    spells = get(study / "spells.json")
    options = {
        (r["identity"], r["level"], r["family"]): r
        for r in map(json.loads, (books.ARCHIVE / "options.jsonl").read_bytes().splitlines())
    }
    journals = {r["sha256"]: r["path"]["journal"] for r in get(books.ARCHIVE / "books.json")["books"]}
    old = {
        r["index"]: r
        for r in load(ROOT / "docs/work-notes/wizard-options-20261218/observations.json.gz")
        if not r["added"]
    }
    data = []
    for i, r in sorted(old.items()):
        z = get(study / "in" / f"{i}.json")
        p = z["profile"]
        l = z["level"]
        require(
            trial.sha(p) == r["profile"] and r["identity"] == z["identity"] and r["level"] == l,
            "different opening",
        )
        h = options[r["identity"], l, z["family"]]["histories"]
        decision = []
        for hist in h:
            book = frozenset(
                n
                for row in journals[hist["journal"]]
                if row["level"] <= l
                for n in row["class"] + row["school"]
            )
            given = frozenset(hist["alwaysFromFeat"] + hist["fixedByClass"])
            sheet = WizardOpening(book, frozenset(hist["ordinary"]), given, hist["capacity"])
            require(sheet.ordinary | given == set(p["known"]), "source difference")
            decision.append((sheet, hist["sheet"], hist["journal"]))
        require(len(set(decision)) == 1, "split merged histories before projecting")
        sheet, style, journal_id = decision[0]
        unavailable = frozenset(n for n in book if material(spells[n]))

        def choose(arm):
            # The intervention concerns a single scouting duty, not every
            # Wizard or every tactic. Other templates keep their represented picks.
            blocked = arm in (
                "absent",
                "absentFamiliar",
                "repack",
                "interpreter",
                "quiet",
                "present",
                "earlier",
                "focus",
                "focusPet",
            )
            freeze = arm in ("legacy", "absent", "absentFamiliar")
            notice = Assignment(
                immediate_translation=arm == "interpreter", quiet_infiltration=arm == "quiet"
            )
            from dataclasses import replace

            order = reserve_order(journals[journal_id], l, recent=arm != "earlier")
            no_stock = unavailable if blocked else frozenset()
            if arm in ("focus", "focusPet"):
                no_stock = no_stock - {"Clairvoyance"}
            x = prepare_wizard(
                replace(sheet, reserve=order), notice, unavailable=no_stock, flexible=not freeze
            )
            a = deepcopy(p)
            a["known"] = sorted(sheet.granted | set(x.ordinary))
            a["ritual"] = sorted(n for n in book if spells[n]["ritual"] and n not in a["known"])
            a.update(
                routineNoStock=blocked,
                routineTracked=True,
                routineEye=arm in ("focus", "focusPet"),
                routinePet=FAMILIAR in book
                and arm in ("legacy", "absent", "present", "ordinary", "focusPet"),
            )
            require(
                sheet.granted <= set(a["known"]) and len(set(a["known"]) - sheet.granted) == sheet.capacity,
                "changed grants",
            )
            return dict(profile=a, ordinary=x.ordinary, withheld=x.withheld, reasons=x.reasons)

        choices = {k: choose(k) for k in ARMS}
        from dataclasses import replace

        open_menu = after_purchase(
            replace(sheet, reserve=reserve_order(journals[journal_id], l)),
            Assignment(),
            before=unavailable,
            after=unavailable - {"Clairvoyance"},
        )
        require(
            open_menu.keep.ordinary == choices["repack"]["ordinary"]
            and open_menu.reconsider.ordinary == choices["focus"]["ordinary"],
            "lost previous loadout",
        )
        # Availability of an existing pet cannot consume another slot or change the shopping plan.
        require(
            choices["repack"]["ordinary"] == choices["present"]["ordinary"],
            "different preparations in pet control",
        )
        data.append(
            dict(
                index=i,
                identity=z["identity"],
                level=l,
                sheet=style,
                share=r["share"],
                bookHash=trial.sha(sorted(book)),
                actualBook=sorted(book),
                given=sorted(given),
                original=sorted(sheet.ordinary),
                missing=sorted(unavailable),
                capacity=sheet.capacity,
                source=r["profile"],
                choices=choices,
            )
        )
    require(len(data) == 1180, "different population")
    return data


def batch(parent, key):
    block = get(parent / "chunks" / f"{key}.json")
    l = block[0]["level"]
    spec = load(parent / f"{l}.gz")["base"]
    spells = get(parent / "study/spells.json")
    for p in spec["profiles"]:
        require(FAMILIAR not in p["known"] + p["ritual"], "unreviewed companion familiar")
        p.update(routinePet=False, routineTracked=False, routineNoStock=False)
    spec["identities"]["candidate"] = block[0]["identity"]
    template = trial.jobs(spec, True)[:20]
    jobs = []
    keys = []
    variants = {}

    def schedule(name, p, control):
        if name in variants:
            return
        pid = len(spec["profiles"])
        spec["profiles"].append(p)
        for n in p["known"] + p["ritual"]:
            if n not in spec["world"]["spells"]:
                spec["world"]["spells"][n] = spells[n]
        f = deepcopy(spec["families"])
        for shelf in f["candidate"]:
            for choices in shelf:
                require(len(choices) == 1 and choices[0][1] == 1, "ambiguous base")
                choices[0][0] = [pid]
        for i, j in enumerate(template):
            jobs.append(
                dict(
                    j,
                    families=f,
                    seed=j["seed"] if control else SEEDS[i % 2],
                    samples=256 if control else 128,
                    seats=["candidate", "reference"] if control or not variants else ["candidate"],
                )
            )
        variants[name] = len(variants)
        keys.append(name)

    for r in block:
        require((r["identity"], r["level"]) == (block[0]["identity"], l), "changed group within a batch")
        for name, arm in r["choices"].items():
            schedule(trial.sha(arm["profile"]), arm["profile"], False)
    z = block[0]
    p = get(parent / "study/in" / f"{z['index']}.json")["profile"]
    p.update(routinePet=FAMILIAR in p["ritual"] + p["known"], routineNoStock=False, routineTracked=True)
    schedule("original", p, True)
    spec.update(jobs=jobs, samples=128)
    driver = parent / "runner/function_vector_driver.mjs"
    res = subprocess.run(
        ["node", "--v8-pool-size=1", str(driver)],
        input=trial.encode(spec),
        capture_output=True,
        timeout=1500,
    )
    if res.returncode:
        raise ValueError(res.stderr.decode(errors="replace")[-1000:])
    values = defaultdict(list)
    for i, (j, r) in enumerate(zip(jobs, json.loads(res.stdout), strict=True)):
        name = keys[i // 20]
        require(
            j["seed"] == r["seed"] and r["samples"] == j["samples"] and r["coverage_complete"] == False,
            "wrong opening",
        )
        x = r["seats"]["candidate"]
        if "reference" in r["seats"]:
            values["previous" if name == "original" else "reference"].append(
                r["seats"]["reference"]["mean"][0]
            )
        values[name].append(
            [x["mean"][0], {k: n for k, n in x["costs"].items() if k.startswith(("paid/", "familiar/"))}]
        )
    require([x[0] for x in values.pop("original")] == z["observed"], "legacy control drift")
    values.pop("previous")
    save(parent / "parts" / f"{key}.gz", dict(ids=[r["index"] for r in block], results=values))


def simulate(parent, workers):
    raw = load(parent / "runs.gz")
    old = {
        r["index"]: r
        for r in load(ROOT / "docs/work-notes/wizard-options-20261218/observations.json.gz")
        if not r["added"]
    }
    groups = defaultdict(list)
    for r in raw:
        groups[r["identity"], r["level"]].append(r)
    chunks = parent / "chunks"
    parts = parent / "parts"
    chunks.mkdir()
    parts.mkdir()
    cases = sorted(groups.values(), key=lambda b: (len(b), b[0]["level"]), reverse=True)
    tasks = []
    for i, block in enumerate(cases):
        block[0]["observed"] = old[block[0]["index"]]["values"][:20]
        dest = chunks / f"{i}.json"
        write(dest, block)
        tasks.append(
            Job(
                str(i),
                (
                    sys.executable,
                    "-B",
                    "-m",
                    "strength.adventure.departure.routine_runner",
                    str(parent),
                    "batch",
                    str(i),
                ),
                timeout=1800,
            )
        )
    for i, r in enumerate(run_jobs(tasks, workers)):
        if r.exitcode or r.error or r.timed_out:
            raise ValueError((r.key, r.error, r.stderr.decode(errors="replace")[-1000:]))
        if not i % 20:
            print(i, len(tasks), flush=True)
    records = []
    refs = {}
    for i, block in enumerate(cases):
        part = load(parts / f"{i}.gz")
        values = part["results"]
        require(part["ids"] == [r["index"] for r in block], "mismatched chunk")
        ref = values.pop("reference")
        require(len(ref) == 20 and refs.setdefault(block[0]["level"], ref) == ref, "reference changed")
        for r in block:
            r.pop("observed", None)
            for c in r["choices"].values():
                c["profileHash"] = trial.sha(c.pop("profile"))
                require(len(values[c["profileHash"]]) == 20, "missing job")
        records.append(dict(openings=block, results=values))
    require(len(records) == 180 and len(refs) == 20, "incomplete")
    save(
        parent / "observations.json.gz",
        dict(rankEligible=False, seeds=SEEDS, samples=128, references=refs, groups=records),
    )
    print(len(records), len(raw), flush=True)


if __name__ == "__main__":
    p = Path(sys.argv[1]).resolve()
    require(not p.is_relative_to(ROOT), "use an external working directory")
    if sys.argv[2] == "batch":
        batch(p, int(sys.argv[3]))
    else:
        require(sys.argv[2] == "run", "use run on a new folder")
        p.mkdir()
        sources(p)
        save(p / "runs.gz", projects(p))
        simulate(p, int(sys.argv[3]))
