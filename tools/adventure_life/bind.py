"""Materialize same-level, four-person parties without changing parent packets."""

import json
import lzma
import os
import time
from fractions import Fraction as F
from pathlib import Path
from unittest.mock import patch

from strength.adventure import aftermath_edition as control
from strength.adventure import party_edition as native
from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.cove_eye_edition import install
from strength.adventure.field_profiles import packet_rows
from strength.adventure.landro_return import Stream
from strength.adventure.local_mix import published
from strength.adventure.validation import digest, encode
from strength.function.core import packed


def control_for(row, cards, lv):
    (reopened,) = packet_rows("Ref", lv, None)
    pin = reopened["source"], reopened["digest"]
    require(control.PINS.get(lv, pin) == pin, "control changed")
    with patch.dict(control.PINS, {lv: pin}):
        sheet, refs = control.reference(lv)
    [[h, w]] = row
    p = sheet["profile"]
    require(
        w == "1"
        and encode(p) == encode(cards[h])
        and digest(p) == h
        and p["hp"] == lv * 6 + 2
        and p["hitDieCount"] == lv
        and p["hitDieFaces"] == 8,
        "control physical source",
    )
    return sheet, refs


def pick_portion(src, code, roll):
    raw = [(k, F(w)) for k, h, w in src["portion"] if k.split(":")[0] == code]
    require(sum(w for k, w in raw) == 1 and all(w > 0 for k, w in raw), "bad weights")
    r = F(roll, 10**12)
    for k, w in raw:
        if r <= w:
            return k
        r -= w
    raise ValueError("draw")


def rotation(src, q, lv, hands):
    rows = []
    for j, (a, b) in enumerate(zip(src["formations"], q["openings"], strict=True)):
        seed, slot, draws = a
        key, order, trio = b
        require(
            key == seed and order[slot] == 0 and len(draws) == 3, "wrong enrollment"
        )
        picks = [None] * 4
        for i, role, roll in draws:
            require(
                order[i]
                and role == trio[order[i] - 1]
                and roll == Stream(seed).number(f"opening/{i}", 10**12),
                "wrong stream",
            )
            k = pick_portion(src, role, roll)
            require(k in hands and hands[k]["identity"] == role, "borrowed companion")
            picks[i] = k
        require(picks.count(None) == 1 and picks[slot] is None, "hero")
        rows.append([seed, slot, picks])
    require(len(rows) == 572, "rotation")
    return rows


def build(root, sub):
    q = json.loads((root / "full-queue.json").read_bytes())
    old = json.loads(lzma.decompress((root / "held.json.xz").read_bytes()))
    srcs = json.loads((root / "crew.json").read_bytes())
    amended = json.loads((root / "amended.json").read_bytes())
    certified = opened(root / "amended" / amended["amended"])
    evidence = json.loads(certified.pop("packet.json"))
    require(
        evidence["selectionAmendment"]["inputs"] == digest(amended["history"]),
        "amendment changed",
    )
    from hashlib import sha256

    from_v3 = Path(os.environ["LIFE_V3"]).read_bytes()
    require(
        sha256(from_v3).hexdigest()
        == "d229fae80d627f6a30cfdc96024c6d84f74c005431cb4e1044eb06237b8ec05f",
        "different 1E role schedule",
    )
    experiments = json.loads(from_v3)
    results = []
    stage = root / "bound"
    stage.mkdir(exist_ok=True)
    for lv, c in enumerate(srcs, 1):
        t = time.monotonic()
        require(
            c["level"] == lv and c["status"] == "source-and-transaction", "no roster"
        )
        files = opened(root / "companions" / f"level-{lv}" / c["stamp"])
        d = json.loads(files.pop("packet.json"))
        require(
            all(
                d[k] == evidence[k]
                for k in (
                    "edition",
                    "producerSha256",
                    "nativePath",
                    "legacyTree",
                    "originalNative",
                    "world",
                )
            ),
            "runtime drift",
        )
        require(
            d["index"]["features"] == evidence["index"]["features"]
            and d["index"]["spells"] == evidence["index"]["spells"][:-1],
            "changed vocabulary",
        )
        require(
            set(files) == set(certified)
            and all(
                v == certified[k]
                for k, v in files.items()
                if k != "adventure/native_payments.mjs"
            ),
            "runtime mismatch",
        )
        hands = d["selections"]
        for key, sel in evidence["selections"].items():
            if sel["level"] != lv:
                continue
            if key in hands:
                require(
                    sel["sourceId"] == hands[key]["sourceId"]
                    and sel["profile"] == hands[key]["profile"],
                    "base drift",
                )
            hands[key] = sel
        d["index"] = evidence["index"]
        if lv >= 3:
            d["subclassProducerSha256"] = evidence["subclassProducerSha256"]
            path = "adventure/native_payments.mjs"
            files[path] = native._subclass_payments(files[path], hands)
        ref = f"Ref:{lv}:0:0:0:0"
        ordinary, refs = control_for(q["cohort"]["Ref"][lv - 1], old, lv)
        d["control"] = ordinary
        origins = {}
        for a in [*d["sources"], *evidence["sources"], *refs]:
            tag = a["path"], a["pointer"], a["sourceId"]
            require(
                origins.setdefault(tag, a)["sha256"] == a["sha256"]
                and a["visibility"] == "public",
                "conflicting sources",
            )
        d["sources"] = list(origins.values())
        d["lineage"] = [c["stamp"], amended["amended"]]
        rolls = rotation(c, q, lv, hands)
        if lv == 3:
            for j in experiments:
                seed, slot, seats = rolls[j["index"]]
                require(
                    (j["seed"], j["hero"]) == (seed, slot)
                    and all(
                        k == j["picks"][i] for i, k in enumerate(seats) if i != slot
                    ),
                    "changed party",
                )
        roles = {}
        for who in (sub, "Cleric", "Ref"):
            aids = {
                digest(x["profile"]): (pick, x)
                for pick, x in hands.items()
                if x["identity"] == who
            }
            if who == "Ref":
                aids[digest(ordinary["profile"])] = (ref, ordinary)
            if lv < 3 and who == sub:
                [key] = [k for k, v in hands.items() if v["identity"] == "Cleric"]
                sel = hands[key]
                [[h, w]] = q["cohort"][who][lv - 1]
                require(
                    {
                        k
                        for k in set(old[h]) | set(sel["profile"])
                        if old[h].get(k) != sel["profile"].get(k)
                    }
                    == {"mode"}
                    and w == "1",
                    "unexpected pre-domain difference",
                )
                aids[h] = (key, sel)
            roles[who] = []
            for code, share in q["cohort"][who][lv - 1]:
                tag, r = aids.pop(code)
                require(published(r.get("familyWeight", 1)) == F(share), "role share")
                roles[who].append([tag, code, share, r["sourceId"]])
            require(not aids, "unbound inputs")
        path = "adventure/ordinary_seat.mjs"
        files[path] = (control.HERE / "ordinary_seat.mjs").read_bytes()
        install(
            files,
            path,
            [
                (
                    "member.id === 'warlock'",
                    "/^seat[0-3]$/.test(member.id) && member.pick===" + json.dumps(ref),
                ),
                ("sel.level === 10", f"sel.level === {lv}"),
            ],
        )
        install(
            files,
            "adventure/party_source.mjs",
            [
                (
                    "import {loadEdition}",
                    "import {referenceRow,bindReference} from './ordinary_seat.mjs';\nimport {loadEdition}",
                ),
                (
                    "for(const member of members){",
                    f"""for(const member of members){{
    if(member.pick==='{ref}'){{rows.set(member.id,referenceRow(member,packet.control));continue;}}""",
                ),
                (
                    "for(const [id,r] of rows){",
                    """for(const [id,r] of rows){
    if(r.reference){actors.push(bindReference(r,world,{index,catalog,dice,rests:()=>rests,currentTurn}));continue;}""",
                ),
                (
                    "export function openParty(",
                    "const checkedEdition=loadEdition();\nexport function openParty(",
                ),
                ("const E=loadEdition(),", "const E=checkedEdition,"),
            ],
        )
        files["packet.json"] = packed(d).encode()
        files["adventure/lineup.json"] = encode(
            dict(
                level=lv,
                picks=roles,
                companions=rolls,
                parents=d["lineage"],
                source=digest(q["cohort"]),
                refSource=ordinary["sourceId"],
            )
        )
        dest = seal(stage, files)
        row = dict(
            level=lv,
            version=dest.name,
            active=len(hands) + 1,
            count=len(rolls),
            partners=sum(
                any(k and k.startswith("Cleric:") for k in picks)
                for _, _, picks in rolls
            ),
            elapsed=time.monotonic() - t,
        )
        results.append(row)
        print(
            lv,
            dest.name[:12],
            row["active"],
            row["partners"],
            round(row["elapsed"], 2),
            flush=True,
        )
        (stage / f"{lv:02}.json").write_bytes(encode(row))
    (root / "bound.json").write_bytes(encode(results))


if __name__ == "__main__":
    build(Path(os.environ["LC"]), os.environ["LKEY"])
