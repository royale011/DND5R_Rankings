"""Reconcile the local rescue menu against the actually held level-five cards."""

import json
from collections import Counter
from pathlib import Path

from strength.adventure import lily_roles as prior
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

HERE = Path(__file__).parent
SOURCES = {
    "Tamer": "5etools-homebrew/collection/Loot Tavern; Heliana's Guide To Monster Hunting.json",
    "Psion": "5etools-unearthed-arcana/class/Unearthed Arcana 2025 - Psion Update.json",
    "Ranger (Revised)": "5etools-unearthed-arcana/class/Unearthed Arcana - The Ranger, Revised.json",
    "Magus": "5etools-homebrew/class/Benjamin Huffman; The Magus - 2024.json",
    "Spellcaster Sidekick": "5etools-src/data/class/class-sidekick.json",
}


def rules():
    pins = json.loads((HERE / "lily_rights.json").read_bytes())
    require(len(pins) == 23, "incomplete class review")
    cache = {}
    objects = {}
    for name, stamp in pins.items():
        p, k = name.split("#")
        require(
            p in SOURCES.values() or p.startswith("5etools-src/data/"),
            "unverified source",
        )
        path = ROOT / p
        require(path.resolve().is_relative_to(ROOT.resolve()), "unknown reference")
        if p not in cache:
            cache[p] = json.loads(path.read_bytes())
        target = cache[p]
        for field in k.strip("/").split("/"):
            target = target[int(field)] if isinstance(target, list) else target[field]
        require(digest(target) == stamp, "review " + name)
        objects[k if p not in SOURCES.values() else name] = target
    return digest(pins), objects


def authorization(sources, card, actor):
    kind = actor["cls"]
    require(
        kind in SOURCES and card["levels"] == {kind: 5} and actor["level"] == 5,
        "other career",
    )
    src = SOURCES[kind] + "#"
    owner = sources[
        src + ("/class/1" if kind == "Spellcaster Sidekick" else "/class/0")
    ]
    limit = (owner.get("spellsKnownProgression") or owner["preparedSpellsProgression"])[
        4
    ]
    slots = owner["classTableGroups"][-1]
    actual = slots.get("rows", slots.get("rowsSpellProgression"))[4]
    require(
        list(actual[:3]) == card["slots"]
        and not any(actual[3:])
        and len(set(actor["releasable"])) == limit == actor["prepCapacity"]
        and set(actor["releasable"]) <= set(actor["known"]),
        "unverified slots or preparation",
    )
    spells = set(card["omitted"])
    require(
        spells
        and spells <= set(actor["known"])
        and not spells.intersection(card["access"]),
        "unproved new choice",
    )
    scope = "selected"
    mode = actor.get("mode", "")
    if kind == "Tamer":
        ability = 5
        require(
            spells == {"Guidance", "Healing Word"}
            and owner["cantripProgression"][4] == 2
            and {"Guidance", "Spare the Dying"} <= set(actor["known"])
            and set(actor["releasable"]) | {"Guidance", "Spare the Dying"}
            <= set(owner["classSpells"])
            and "Healing Word" in actor["releasable"]
            and actor["taskPermissions"]["guidance"],
            "two real cantrip choices",
        )
    elif kind == "Psion":
        ability = 3
        if actor["short"] == "Metamorph":
            names = {
                n.split("|")[0].removeprefix("{@spell ")
                for lv, group in sources[src + "/table/1"]["rows"]
                if int(lv) <= 5
                for n in group.split(", ")
            }
            require(
                spells == {"Aura of Vitality", "Cure Wounds"}
                and spells <= names <= set(actor["known"])
                and not spells.intersection(actor["releasable"]),
                "metamorph grant",
            )
            scope = "granted"
        else:
            require(
                spells == {"Enhance Ability"}
                and "Enhance Ability|XPHB" in owner["classSpells"]
                and "Enhance Ability" in actor["releasable"],
                "no ability choice",
            )
    elif kind == "Magus":
        ability = 3
        require(
            actor["short"] == "Heaven's Guard"
            and spells == {"Cure Wounds"}
            and "Cure Wounds" not in actor["releasable"]
            and "Cure Wounds|XPHB"
            in sources[src + "/subclassFeature/10"]["entries"][-1]["rows"][0][1],
            "additional magus spell",
        )
        scope = "granted"
    elif kind == "Ranger (Revised)":
        ability = 4
        require(
            spells == {"Cure Wounds"}
            and "Cure Wounds" in actor["releasable"]
            and sources["/xphb/cure wounds/class/XPHB"]["Ranger"],
            "ranger grant",
        )
    else:
        family = mode.split("/")[0]
        require(
            kind == "Spellcaster Sidekick" and family in ("healer", "prodigy"),
            "unknown sidekick role",
        )
        ability, school = (4, "Druid") if family == "healer" else (5, "Bard")
        require(
            spells == {"Healing Word"}
            and "Healing Word" in actor["releasable"]
            and sources["/xphb/healing word/class/XPHB"][school],
            "wrong role",
        )
    require(card["stat"][ability] == actor["prime"], "casting ability mismatch")
    return (scope, ("Int", "Wis", "Cha")[ability - 3], actor["prime"])


def grants(people, volume):
    source, objects = rules()
    provider = prior.sim.race.sim.contact.previous.old.old.roster
    members = provider.hands.lily_people.load(people)
    require(
        provider.signature(volume, members) == provider.audit(),
        "different route manifest",
    )
    plans = json.loads((volume / "engines.json").read_bytes())
    proofs = []
    focus = set()
    tally = Counter()
    for i, (key, v, role, cards) in enumerate(members):
        if not any(t["omitted"] for _, t in cards):
            continue
        part, co = plans[i]
        raw = json.loads((volume / str(part) / str(co) / "field.json").read_bytes())[
            "actors"
        ]
        for w, c in cards:
            if not c["omitted"]:
                continue
            actor = raw[c["proof"]]
            kind, ability, bonus = authorization(objects, c, actor)
            proofs.append(
                {
                    "i": i,
                    "identity": key,
                    "variant": v,
                    "proof": c["proof"],
                    "share": w,
                    "role": role,
                    "source": kind,
                    "ability": ability,
                    "modifier": bonus,
                    "mode": actor.get("mode", ""),
                    "grants": "|".join(c["omitted"]),
                    "rankEligible": False,
                }
            )
            tally.update(c["omitted"])
            focus.add(i)
    require(
        tally
        == Counter(
            {
                "Guidance": 15,
                "Healing Word": 21,
                "Cure Wounds": 9,
                "Aura of Vitality": 5,
                "Enhance Ability": 15,
            }
        )
        and len(proofs) == 45
        and len(focus) == 14,
        "changed review set",
    )
    return {"source": source, "proofs": proofs}, sorted(focus)


def prepare(out):
    from strength.adventure import lily_depart as entry

    main, driver = entry.prepare(out)
    patch = prior.sim.race.sim.patch
    root = main.parent
    (root / "lily_augment.mjs").write_bytes((HERE / "lily_augment.mjs").read_bytes())
    patch(
        root / "lily_panel.mjs",
        [("  let seen;", "  who.policy=site.policy;\n  let seen;")],
    )
    patch(
        root / "lily_recovery.mjs",
        [
            ("      'Cure Wounds': 1,", "      'Enhance Ability':2, 'Cure Wounds': 1,"),
            (
                "    const [rank, source] = pick;",
                """    const [rank, source] = pick;
    if(this.strengthEffect?.owner===a.id&&['Aura of Vitality','Enhance Ability'].includes(spell))this.strengthEffect=null;""",
            ),
        ],
    )
    patch(
        root / "lily_visit.mjs",
        [
            (
                "import { HOUR,",
                "import { enhance, reacts, guidance, active } from './lily_augment.mjs';\nimport { HOUR,",
            ),
            (
                "  const roll = h ? Math.max",
                """  const adv=kind===0&&active(who,a);
  if(adv)who.note('used-strength',a.id);
  const roll = (h||adv) ? Math.max""",
            ),
            (
                "  const canGuide = support && crew.find((b) => Object.hasOwn(b.card.access, 'Guidance'));",
                "  if(support)enhance(who,crew,a);\n  const canGuide=support&&guidance(who,crew);",
            ),
            (
                "    who.note('backlash',",
                "    reacts(who,a,hit);\n    who.note('backlash',",
            ),
        ],
    )
    return main, driver


def trial(people, volume, doses, out, n, *, reps=16, selected=None):
    require(
        type(n) is int
        and 1 <= n <= 16
        and reps in (1, 16)
        and not out.exists()
        and not any(
            t.resolve().is_relative_to(ROOT.resolve())
            for t in (people, volume, doses, out)
        ),
        "external runs only",
    )
    checked, who = grants(people, volume)
    from strength.adventure import lily_gifts

    scope = sorted(set(who) | set(lily_gifts.group())) if selected is None else selected
    require(
        len(scope) == len(set(scope))
        and all(type(i) is int and 0 <= i < 570 for i in scope),
        "check scope",
    )
    contract = doses / "contracts"
    require(
        digest(json.loads(contract.read_bytes()))
        == json.loads(
            (
                prior.sim.race.sim.contact.previous.old.PUBLIC / "evidence.json"
            ).read_bytes()
        )["assignments"],
        "unknown allotment",
    )
    program, driver = prepare(out)
    (out / "grants").write_bytes(encode(checked))
    jobs = []
    for mode in prior.policy.MODES:
        for i in scope:
            k = mode + str(i)
            jobs.append(
                Job(
                    k,
                    [
                        "node",
                        str(HERE / "lily_skills.mjs"),
                        str(volume),
                        str(people / "party.json"),
                        str(program),
                        str(driver),
                        str(contract),
                        str(i),
                        mode,
                        str(reps),
                        str(out / (k + ".part")),
                    ],
                    timeout=1500,
                )
            )
    for x in run_jobs(jobs, n):
        require(
            not x.error and not x.timed_out and x.exitcode == 0,
            x.key + " " + x.stderr.decode()[-1940:],
        )
