"""Audit close contact in one room, without extrapolating to a rescue or a lethal outcome."""

import json
import lzma
import sys
from pathlib import Path

from strength.adventure import refuge_report as past
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode, verify_bundle

if __package__:
    from . import bedside_contact as case
else:
    import bedside_contact as case

PUBLIC = ROOT / "docs/work-notes/bedside-20261226"
TAPE = "contact.jsonl.xz"
CODE = "8a4368ecbb2a451349bd3afabf736ee0867179cc102c12cd2e316d7e67f23619"
DRIVER = digest(case.driver())
SCOUT = "west-0"
CLERIC = "cleric"
WAKE = past.audit.WAKE


def normalize(row):
    """Archive retained the preceding death saves while stable. Keep all else."""
    if isinstance(row, list):
        return [normalize(t) for t in row]
    if not isinstance(row, dict):
        return row
    new = {k: normalize(v) for k, v in row.items()}
    if row.get("stable"):
        for k in ("successes", "failures"):
            if k in row:
                new[k] = 0
    return new


def inspected():
    metadata = json.loads((past.PUBLIC / "evidence.json").read_bytes())
    require(
        metadata["tape"] == sha((past.PUBLIC / past.TAPE).read_bytes()),
        "unverified parent",
    )
    with lzma.open(past.PUBLIC / past.TAPE) as f:
        old = {
            key: record for name, key, record in map(json.loads, f) if name == "inspect"
        }
    require(len(old) == 18, "unknown trigger")
    return old


def audit_attack(attack, result, mode, life):
    require(
        not attack["bow"]
        and attack["remaining"] == result["left"] == 0
        and attack["at"] == result["at"]
        and result["prone"],
        "incorrect equipment or clock",
    )
    checks, steps = attack["checks"], attack["steps"]
    hp, stable = life
    landed = 0
    failures = 0
    death = False
    for q, (target, start, damage, after, crit) in zip(checks, steps, strict=True):
        require(
            target == q["target"] == CLERIC
            and q["actor"] == SCOUT
            and start == hp
            and q["distance"] == 5
            and q["ac"] == 18
            and q["mod"] == 4
            and q["edge"] == 1
            and len(q["faces"]) == 2
            and all(1 <= face <= 20 for face in q["faces"])
            and not death,
            "unverified melee",
        )
        face = max(q["faces"])
        hit = face >= 14
        require(
            hit == q["hit"] == (damage > 0)
            and crit == q["critical"] == (hit and (hp == 0 or face == 20))
            and (not hit or (4 <= damage <= 18 if crit else 3 <= damage <= 10))
            and after == max(0, start - damage),
            "unverified blow",
        )
        if hit:
            landed += 1
            if hp == 0:
                stable = False
                failures += 2 if crit else 1
                death = failures >= 3
            hp = after
    require(
        len(checks) == (1 if mode == "attack" and steps and steps[0][2] else 2)
        and (hp, stable, failures, death)
        == (result["cleric"], result["stable"], result["failed"], result["dead"]),
        "unpaid or missed second strike",
    )
    return landed


def examine(z, source):
    require(
        z["code"] == CODE
        and z["driver"] == DRIVER
        and not z["rankEligible"]
        and source["code"] == case.PARENT,
        "wrong version",
    )
    q = z["q"]
    mode, aid = q["bed"], q["aid"]
    key = (q["lane"], q["retry"], q["searchAfter"])
    before = source["branch"][-1]
    contact = before["at"]
    history = z["relief"]["bedside"]
    seen = next(k for k in history if k["kind"] == "relief-found")
    require(
        seen == source["relief"]["log"][-1]
        and seen["at"] == contact
        and seen["point"] == seen["room"] == "area31"
        and seen["found"] == [CLERIC]
        and seen["hp"] == int(contact >= WAKE)
        and seen["prone"],
        "wrong prior",
    )
    return check_contact(z, source, q, mode, aid, key, before, history, seen)


def check_contact(z, source, q, mode, aid, key, before, history, seen):
    contact = before["at"]
    require(
        z["branch"][: len(source["branch"])] == normalize(source["branch"])
        and z["stocks"] == source["stocks"]
        and [e for e in z["stocks"] if e["actor"] == SCOUT][-1]["after"] == 0
        and z["turns"][: len(source["turns"])] == source["turns"]
        and z["whereabouts"] == source["whereabouts"]
        and z["whereabouts"]["at"] == "gatehouse"
        and z["stored"]["leader"] == source["stored"]["leader"]
        and z["stored"]["payments"] == source["stored"]["payments"]
        and z["stored"]["ward"][: len(source["stored"]["ward"])]
        == source["stored"]["ward"]
        and all(
            e["at"] > contact
            and e["at"] == WAKE
            and e["actor"] == CLERIC
            and e["kind"] == "stable-recovery"
            for e in z["stored"]["ward"][len(source["stored"]["ward"]) :]
        ),
        "changed original action",
    )
    if mode == "keep":
        clone = {k: v for k, v in z.items() if k not in ("driver", "code", "q")}
        clone["relief"] = dict(clone["relief"])
        clone["relief"].pop("bedside")
        require(
            clone
            == normalize(
                {k: v for k, v in source.items() if k not in ("driver", "code")}
            ),
            "changed before contact",
        )
        require(aid == "heal", "duplicate controls")
    actions = [e for e in history if e["kind"] in ("relief-examine", "relief-attack")]
    responses = [e for e in history if e["kind"] == "relief-reaction"]
    require(
        bool(actions) == (mode != "keep")
        and len(actions) <= 5
        and all(t["at"] == contact + 6 * k for k, t in enumerate(actions)),
        "extra turn",
    )
    landed = 0
    if mode == "check":
        require(
            not responses
            and all(t["kind"] == "relief-examine" and t["visible"] for t in actions),
            "open hostility inferred",
        )
    else:
        for j, (a, b) in enumerate(zip(actions, responses, strict=True)):
            require(
                not landed
                and a["kind"] == "relief-attack"
                and (j == 0 or a["at"] <= WAKE),
                "late unprompted attack",
            )
            landed = audit_attack(a, b, mode, (int(a["at"] >= WAKE), a["at"] < WAKE))
    interrupted = [
        e for e in history if e["kind"] == "lost-stability" and e["actor"] == CLERIC
    ]
    require(
        len(interrupted) == int(landed > 0 and actions[-1]["at"] < WAKE)
        and all(
            k["oldDue"] == WAKE and k["at"] == actions[-1]["at"] for k in interrupted
        ),
        "stale recovery",
    )
    state = z["branch"][-1]
    person = next(s for s in state["positions"] if s["id"] == CLERIC)
    scout = next(s for s in z["visitorsWest"] if s["id"] == SCOUT)
    paid = z["turns"][len(source["turns"]) :]
    acted = z["stop"] == "response at bed"
    require(
        z["stop"] in ("response at bed", "contact at bed", "bedside unresolved")
        and bool(paid) == acted,
        "unverified follow-up",
    )
    slots = list(before["actors"][1][2])
    channel = 3
    clear = False
    if acted:
        order = [("stand", "movement")]
        if aid == "both":
            order.append(("cast-healing-word", "bonus"))
            slots[1] -= 1
        if aid == "heal":
            order.append(("cast-cure-wounds", "main"))
            slots[3] -= 1
        else:
            order.append(("ward-turn", "main"))
            channel -= 1
        require(
            [(v[2], v[3]) for v in paid] == order
            and all(x[1] == CLERIC and x[0] == state["at"] for x in paid)
            and state["at"] >= max(contact, WAKE)
            and person["hp"] > 0
            and not person["prone"],
            "not one paid turn",
        )
        if aid != "heal":
            (pulse,) = [e for e in history if e["kind"] == "relief-turn"]
            (save_throw,) = pulse["saves"]
            lost = save_throw["face"] + 1 < 17
            require(
                save_throw["id"] == SCOUT
                and save_throw["mod"] == 1
                and save_throw["feet"] == 5
                and lost == save_throw["fail"]
                and pulse["dc"] == 17
                and (pulse["balance"], pulse["left"]) == (3, 2)
                and 5 <= pulse["raw"] <= 40
                and scout["hp"]
                == save_throw["hp"] - min(save_throw["hp"], pulse["raw"]) * lost,
                "mixed rooms or unreal effect",
            )
            clear = lost
    require(
        z["relief"]["channel"] == channel
        and z["actors"][1] == [CLERIC, person["hp"], slots]
        and not (
            interrupted
            and acted
            and any(
                v["at"] == WAKE
                and v.get("actor") == CLERIC
                and v["kind"] == "stable-recovery"
                for v in z["treatment"]
            )
        ),
        "missed payment or wake",
    )
    return {
        "grid": key[0],
        "retry": key[1],
        "delay": key[2],
        "guard": mode,
        "aid": aid if mode != "keep" else "none",
        "at": contact,
        "before": seen["hp"],
        "attempts": sum(len(x.get("steps", [])) for x in actions),
        "hits": landed,
        "lostWake": len(interrupted),
        "dead": int(person["dead"]),
        "hp": person["hp"],
        "stable": int(person["stable"]),
        "turn": state["at"] if acted else "",
        "acted": int(acted),
        "channel": channel,
        "slot2": slots[1],
        "slot4": slots[3],
        "halted": int(clear),
        "wight": scout["hp"],
        "rankEligible": False,
    }


def rows(folder):
    old = inspected()
    observed = set()
    output = []
    with lzma.open(folder / TAPE) as tape:
        for z in map(json.loads, tape):
            tag = z["q"]
            k = digest({k: v for k, v in tag.items() if k not in ("bed", "aid")})
            key = (k, tag["bed"], tag["aid"])
            require(
                key not in observed
                and tag["bed"] in case.ARMS
                and tag["aid"] in ("heal", "turn", "both"),
                "duplicate",
            )
            observed.add(key)
            output.append(examine(z, old[k]))
    require(len(observed) == len(old) * 10, "incomplete search")
    return sorted(
        output, key=lambda v: (v["grid"], v["retry"], v["delay"], v["guard"], v["aid"])
    )


def meta(folder):
    sources = [
        Path(__file__),
        Path(case.__file__),
        Path(case.__file__).with_name("bedside.js.inc"),
        Path(case.__file__).with_name("bedside_policy.js.inc"),
        case.camp.HERE / "life_runtime.mjs",
        past.PUBLIC / "evidence.json",
    ]
    return {
        "rankEligible": False,
        "code": CODE,
        "driver": DRIVER,
        "parent": case.PARENT,
        "files": [sha(p.read_bytes()) for p in sources],
        "history": sha((folder / TAPE).read_bytes()),
    }


def publish(source, folder):
    require(
        not folder.exists() and not folder.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    require(case.edition(source).name == CODE, "version")
    verify_bundle(source / "vault" / CODE, CODE)
    runs = source / ("bed" + CODE[:10] + DRIVER[:7])
    folder.mkdir()
    with lzma.open(folder / TAPE, "wb", preset=4) as f:
        for q in case.cases(source):
            item = json.loads((runs / (digest(q) + ".json")).read_bytes())
            require(item["q"] == q, "wrong question")
            f.write(encode(item) + b"\n")
    results = rows(folder)
    (folder / "evidence.json").write_bytes(
        encode(meta(folder) | {"table": save(folder, "checks", results)}) + b"\n"
    )


def verify(folder=PUBLIC):
    expected = json.loads((folder / "evidence.json").read_bytes())
    result = rows(folder)
    require(
        expected
        == meta(folder)
        | {
            "table": [
                "checks.csv",
                len(result),
                sha((folder / "checks.csv").read_bytes()),
            ]
        }
        and data(folder / "checks.csv")
        == [{k: str(v) for k, v in t.items()} for t in result],
        "different records",
    )
    return len(result)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
