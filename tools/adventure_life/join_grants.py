"""Source-pinned amendment of an immutable current Cleric cohort. Spells still need an actual target and a valid payment."""

import json
import os
from collections import Counter
from pathlib import Path

from strength.adventure import feat_evidence, source_access
from strength.adventure import party_edition as pe
from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import digest, encode
from strength.function.core import packed


def compile_party(root, account, sub):
    old = json.loads((root / "native.json").read_bytes())["edition"]
    files = opened(root / "native" / old)
    data = json.loads(files["packet.json"])
    audit = json.loads((root / "entitlements.json").read_bytes())
    earlier = {lv: v for lv, status, v, _ in audit["sources"] if status == "reviewed"}
    proof = {}
    for level in range(3, 21):
        check = feat_evidence.review(sub, level, index=account)
        require(digest(check) == earlier[level], "source changed")
        proof[level] = {(v["family"], v["alternative"]): v for v in check["options"]}
    spells = {s["ref"]["name"]: s for s in data["index"]["spells"]}
    spellcasting = next(
        v["ref"]
        for v in data["index"]["features"]
        if v["ref"]["name"] == "Spellcasting"
        and v["className"] == "Cleric"
        and v["level"] == 1
    )
    references = {(r["sourceId"], r["path"], r["pointer"]) for r in data["sources"]}
    history = []
    counts = Counter()

    def include(ref):
        k = ref["sourceId"], ref["path"], ref["pointer"]
        if k not in references:
            pe.read_ref(ref)
            data["sources"].append(ref)
            references.add(k)

    name = "Holy Nova"
    print_path = "5etools-src/data/spells/spells-wow.json"
    token = pe.source_ref(print_path, "/spell/36", dict(name=name, source="WoW"))
    rule = pe.read_ref(token)
    require(
        name not in spells
        and (rule["name"], rule["source"], rule["level"]) == (name, "WoW", 4)
        and token["sha256"]
        == "3f730a896736ad437b5773462f4eefc155d2305bd3d6e9b21749346a44496943"
        and data["world"]["spells"][name]["source"] == "WoW",
        "unverified extra spell",
    )
    spells[name] = dict(
        ref=token,
        **{k: rule[k] for k in ("level", "time", "components", "meta") if k in rule},
    )
    data["index"]["spells"].append(spells[name])
    for label, sel in data["selections"].items():
        level = sel["level"]
        profile = sel["profile"]
        require(
            profile["cls"] == "Cleric" and sel["identity"] in ("Cleric", sub), "subject"
        )
        a = sel.get("transactionAccess", sel["access"])
        require(source_access.stamp(profile) == a["profile_sha256"], "profile")
        plan = a["planner"]
        normal = plan["profile"]
        actual = set(profile["known"])
        prepared = set(normal["known"]) | set(plan["alwaysPrepared"])
        missing = actual - prepared
        require(
            set(plan["alwaysPrepared"]) <= actual and set(normal["known"]) <= actual,
            "unselected",
        )
        owned = {}
        if sel["identity"] == sub:
            v = proof[level][sel["family"], sel["alternative"]]
            require(
                not v["unresolved"] and v["profile_sha256"] == a["profile_sha256"],
                "different card",
            )
            owned = {
                n: x
                for n, x in v["accepted"].items()
                if x["basis"] == "evocation-adept-always"
            }
        require(set(owned) == missing - {name}, "unsupported known spell")
        for n, r in sorted(owned.items()):
            require(
                profile["evocation"] is True
                and pe.same(r["spellRef"], spells[n]["ref"])
                and pe.same(r["subjectRef"], a["subjectRef"])
                and pe.same(r["classRef"], a["classRef"])
                and r["firstLevels"]
                and max(r["firstLevels"]) <= level
                and r["histories"],
                "unpaid choice",
            )
            grant = r["sourceRef"]
            for k in (
                "sourceRef",
                "bookRef",
                "uidRef",
                "rowRef",
                "spellRef",
                "currentSlotRowRef",
            ):
                include(r[k])
            basis = r["basis"]
            gid = packed([basis, "prepared", n])
            require(
                gid not in a["grantBasis"] and n not in profile["releasable"], "overlap"
            )
            a["grantBasis"][gid] = basis
            plan["grants"].append(
                dict(
                    id=gid,
                    resource=n,
                    route="prepared",
                    acquisition="acquired",
                    sourceRef=grant,
                )
            )
            plan["alwaysPrepared"].append(n)
            sel["rules"][gid] = dict(
                basis=basis, ruleRef=grant, printRef=spells[n]["ref"], families=["slot"]
            )
            sel["subclassGrantEvidence"][gid] = dict(
                proof=digest(r), firstLevels=r["firstLevels"], uid=r["uidRef"]
            )
            counts["purchased"] += 1
        take = name in actual
        if level >= 7:
            raw = sel["access"]
            require(
                pe.membership_rule(raw, name, spells[name], spellcasting, None)
                is not None
                and any(profile["slots"][3:]),
                "unproven membership",
            )
            candidates = [
                g
                for g in raw["planner"]["grants"]
                if g["resource"] == name and g["acquisition"] == "class-list"
            ]
            require(
                len(candidates) == 1 and candidates[0]["route"] == "prepared",
                "missing class-list grant",
            )
            g = candidates[0]
            gid = g["id"]
            include(g["sourceRef"])
            if gid not in a["grantBasis"]:
                plan["grants"].append(g)
                a["grantBasis"][gid] = "class-list"
            require(
                a["grantBasis"][gid] == "class-list" and gid not in sel["rules"],
                "ambiguous grant",
            )
            sel["rules"][gid] = dict(
                basis="class-list",
                ruleRef=spellcasting,
                printRef=token,
                families=["slot"],
            )
            if take:
                require(
                    name in profile["releasable"]
                    and name in raw["selectedBuild"]["selected"],
                    "not prepared",
                )
                if name not in normal["known"]:
                    normal["known"].append(name)
                    normal["releasable"].append(name)
                    normal["prepCapacity"] += 1
                    a["occupancy"].update(namedInterchangeable=len(normal["known"]))
                counts["novaPrepared"] += 1
            else:
                counts["listOnly"] += 1
            sel["bindingGaps"] = [
                g for g in sel["bindingGaps"] if g.get("resource") != name
            ]
        else:
            require(not take, "rank")
        require(
            set(normal["releasable"]) == set(profile["releasable"])
            and len(normal["releasable"])
            == normal["prepCapacity"]
            == profile["prepCapacity"],
            "capacity mismatch",
        )
        active = set(normal["known"]) | set(plan["alwaysPrepared"])
        eligible = {
            g["resource"]
            for g in plan["grants"]
            if "slot" in sel["rules"].get(g["id"], {}).get("families", [])
        }
        require(
            active == actual and not active - eligible,
            ("lost prepared", label, active - eligible),
        )
        history.append(
            [
                label,
                sel["sourceId"],
                len(normal["known"]),
                len(plan["alwaysPrepared"]),
                len(actual),
                len(owned),
                take,
            ]
        )
    require(counts["purchased"] == sum(audit["counts"].values()), "grant totals")
    data["selectionAmendment"] = dict(
        edition=old, inputs=digest(history), proof=digest(audit)
    )
    files["packet.json"] = packed(data).encode()
    out = root / "amended"
    out.mkdir(exist_ok=True)
    destination = seal(out, files)
    (root / "amended.json").write_bytes(
        encode(
            dict(source=old, amended=destination.name, counts=counts, history=history)
        )
    )
    print(destination.name, counts, len(history))


if __name__ == "__main__":
    compile_party(
        Path(os.environ["LC"]), Path(os.environ["ACCOUNT"]), os.environ["LKEY"]
    )
