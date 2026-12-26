"""Two assigned missions can share an ending. Keep facts independent of the selected commission."""

import itertools
import json
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

from strength.adventure import inputs, party_edition
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.resources.cold_cards import options

PUBLIC = ROOT / "docs/work-notes/commissions-20261226"
CODEX = {
    "5": "f36827a31c088720685d068d3be442ff655eca1b822525ab5f92be81b0bd26ea",
    "6": "d10a18c3ab8b46e1bcbc07f389778b65f0bdb6e384beb30e2834a22640f2dc23",
    "9/3/33": "61053c207c57ec57837d4400764d9ccef1c35bbc6add66cf2d8dfc24387eaed8",
    "10": "93e6088fdca73fa88f5ec943a3cff5cbea3411de504234ef851bb34155ce3ad8",
}
HOLLOW = {
    "2": "213e3366a66951eac82daca65eded38b6be231b6698f9f00de4448087c266981",
    "3/2": "c6e9b1a391aa0845a4f6b718e35f3ed8974772e28e0d8f4b2134d28817c0c491",
    "6/0": "31b951963914f3654445e236855e770ee91e58a77d7b8a8b424fdf665be0880a",
    "5/4": "dcfc2c36c48b0a46c554661e8a2ef31afb09660a4d2c63f5d630776bbc0b48ba",
    "5/2/0": "c5cc0ee99d7e71c7b03b6a5efd903873a1d1c2d451f39c0487694fc4d7faeac2",
    "5/2/1": "36c971708040458eb2ba22736047a401e2ce21d4c719f65af4be86bcc936e8a3",
    "3/5/2/0": "d008a00c490cd6846ef8a0f1ee5d6ab11d26b45fe08321fd5ef2a9c94baa9ab5",
    "5/4/4": "e96e8e58bda8f89e8ddc8664d6b2b317687c09c27ffb9e001bbda3b81b62ccf0",
    "5/2/2": "4c661df7e019a663b9c95844c91133662d02b43ba82ff743743c8893b632f24d",
    "8/2/5/2": "6bc728a58b10d6473356be3213e05fdfe0a378ac5b49c4f7b2df73ec08067076",
    "9/5/4": "ab00d6ef13f87e05c49d2a338770c9ebd06e76472c2b7cde0929e5ad8ac625b2",
    "9/7/6": "e61ff722b2b50b61547a75410327069b9f0b58c128f700bac4ca900c58a9fc25",
    "9/7/7": "80767359665b53bb8137e59e77cd178d44c724619a958f2f20df945906d9b7de",
    "10": "b9b8faa00760a7947ed870ea203ac0f0ff8a7cf396d5e332cf6c4220e9d332b4",
}
RULES = {
    "bestiary/bestiary-jttrc.json#/monster/46": "0d463e2a8b07b63119c198e3f318fc64fc9c06318e84026fc95e20fc78ba9cff",
    "bestiary/bestiary-mm.json#/monster/34": "c862fd72932fe069a1f4bf62cc143e00693f41b8f8e6d0672023690efb613fb2",
    "bestiary/template.json#/monsterTemplate/55": "4504fa81f2fe43ac890b6c1e44837fad2f202ae9fab94407f7cb74fae54aaf44",
    "conditionsdiseases.json#/condition/7": "8f0c39fe8ea53634c2f6d39f47b55b05a81f1b5f0c0cb6f95dc7adc02d42a3ae",
    "conditionsdiseases.json#/condition/6": "d2c31da805fb5d9965a91b63ccb91be3f13d087de6084811963c8229e9f07b88",
    "class/class-cleric.json#/classFeature/26": "0eef7e729201ec88281e2642fd0442b5c0af7c5e2e12e481234401eacdd77ad5",
    "items.json#/item/2195": "95ceaf57a1f7a97c222c8028a996609e30a8c8070d495fce80667b809d86ae56",
    "spells/spells-xphb.json#/spell/207": "51f4d8279f4cc3aae3b0680b1d6cbd5fed305ba43c0d8b154015044f078c9a47",
    "spells/spells-xphb.json#/spell/287": "a2ac338d919af4128236e3ce01478ca4af46088eafeb534bb8d0c987763a43dc",
    "generated/gendata-spell-source-lookup.json#/xphb/lesser restoration": "52e2afbbcc8f74c1c1331f6a826882cb9f2eb1c2dd33ee9613183a178fd74103",
    "bestiary/bestiary-jttrc.json#/monster/54": "c2d6a9d633b126114325f7bf03fced3522862819d367e508b20d594186d01b66",
    "bestiary/bestiary-jttrc.json#/monster/57": "86657062023ce46daf27c3f984de64aec1275fb7da483c02713e5da39f80f932",
}


def check():
    for book, ch, refs in (("kftgv", 3, CODEX), ("jttrc", 4, HOLLOW)):
        for k, h in refs.items():
            path = f"/adventureData/0/data/{ch}/entries/" + k.replace("/", "/entries/")
            require(
                digest(read(f"adventure/adventure-{book}.json", path)) == h,
                "changed patron or finale",
            )
    for key, h in RULES.items():
        require(digest(read(*key.split("#"))) == h, "changed " + key)
    return {
        "codex": CODEX,
        "hollow": HOLLOW,
        "rules": RULES,
        "rankEligible": False,
        "program": sha(Path(__file__).read_bytes()),
    }


@dataclass(frozen=True)
class Mansion:
    returned_book: bool | None
    markos: str
    crystals: int
    rounds: int
    fragment_zero: bool = False
    host_zero: bool = False
    markos_zero_before_third: bool = False

    def observe(self):
        require(
            (self.returned_book is None or type(self.returned_book) is bool)
            and self.markos in ("not-returned", "home-alive", "body-returned", "open")
            and type(self.crystals) is int
            and 0 <= self.crystals <= 4
            and type(self.rounds) is int
            and 0 <= self.rounds <= 3
            and all(
                type(v) is bool
                for v in (
                    self.fragment_zero,
                    self.host_zero,
                    self.markos_zero_before_third,
                )
            )
            and not (self.markos_zero_before_third and self.rounds == 3),
            "wrong sequence",
        )
        ended = (
            self.crystals == 4
            or self.fragment_zero
            or self.host_zero
            or self.markos_zero_before_third
        )
        # Reaching home does not, by itself, prove freedom from influence.
        home = None if self.markos == "open" else self.markos != "not-returned"
        return {
            "book": self.returned_book,
            "ended": ended,
            "home": home,
            "aliveAtHome": self.markos == "home-alive",
            "familyFundsRaising": self.markos == "body-returned",
        }


@dataclass(frozen=True)
class Foundry:
    separated: bool
    destroyed: bool
    killed_hosted: bool
    living_return: bool | None
    help_complete: bool = False

    def observe(self):
        require(
            all(
                type(t) is bool
                for t in (
                    self.separated,
                    self.destroyed,
                    self.killed_hosted,
                    self.help_complete,
                )
            )
            and (self.living_return is None or type(self.living_return) is bool)
            and (
                not self.killed_hosted
                or (
                    not self.separated
                    and self.destroyed
                    and self.living_return is False
                )
            )
            and (not self.destroyed or self.separated or self.killed_hosted)
            and (not self.help_complete or self.living_return and not self.destroyed),
            "incompatible branch",
        )
        return {
            "rosa": self.living_return,
            "freedByParty": self.separated and self.destroyed,
            "defeated": self.destroyed,
            "endsAffliction": self.destroyed or self.help_complete,
            "external": self.help_complete,
        }


def endings():
    rows = []
    for name, s in (
        ("return-only", Mansion(True, "not-returned", 0, 3)),
        ("return-and-home", Mansion(True, "home-alive", 4, 2)),
        (
            "return-and-body",
            Mansion(True, "body-returned", 0, 2, markos_zero_before_third=True),
        ),
        ("freed-no-book", Mansion(False, "home-alive", 0, 3, fragment_zero=True)),
        ("in-progress", Mansion(None, "open", 1, 1)),
    ):
        rows.append(
            {"mission": "codex", "example": name, **s.observe(), "rankEligible": False}
        )
    second = []
    for name, s in (
        ("dead-together", Foundry(False, True, True, False)),
        ("rescued-both", Foundry(True, True, False, True)),
        ("returned-before-aid", Foundry(False, False, False, True)),
        ("returned-with-aid", Foundry(False, False, False, True, True)),
        ("freed-away", Foundry(True, True, False, None)),
        ("temporary", Foundry(True, False, False, None)),
    ):
        second.append(
            {"mission": "hollow", "example": name, **s.observe(), "rankEligible": False}
        )
    return rows, second


def profiles():
    book = read(
        "generated/gendata-spell-source-lookup.json", "/xphb/lesser restoration/class"
    )
    stat = {
        "Bard": 5,
        "Cleric": 4,
        "Druid": 4,
        "Ranger": 4,
        "Paladin": 5,
        "Artificer": 3,
    }
    require(set(book["XPHB"]) | set(book["EFA"]) == set(stat), "changed spell list")
    rows = {}
    with inputs.full_vocabulary():
        for name in sorted((*party_edition.REVIEWED, "Ref")):
            combos = options(name, 4, 0, 0)
            roster = [p for _, team in combos for p in team]
            facts = {
                (
                    v["skills"][7],
                    v["skills"][8],
                    v["skills"][3],
                    "Lesser Restoration" in v["known"],
                    "Remove Curse" in v["known"],
                    v["stat"][stat[name]] if name in stat else 0,
                    tuple(v["slots"]),
                )
                for v in roster
            }
            require(len(facts) == 1, "conditional builds need separate rows")
            insight, speech, search, learned, curse, ability, slots = facts.pop()
            higher = any(slots[1:])
            require(
                not curse and (not learned or (name in stat and higher)),
                "other live route",
            )
            if name == "Cleric":
                require(
                    all(
                        v["prepCapacity"] == 7 and "Silence" in v["known"]
                        for v in roster
                    ),
                    "missing exchange",
                )
            rows[name] = {
                "name": name,
                "passive": 10 + insight,
                "persuasion": speech,
                "investigation": search,
                "prepared": learned,
                "eligible": name in stat,
                "ability": ability,
                "second": higher,
                "scrollDC": (0 if higher else 12) if name in stat else -1,
                "builds": len(roster),
                "proof": digest(combos),
                "rankEligible": False,
            }
    return rows


@lru_cache(None)
def d20(mod, dc, edge=0):
    require(edge in (-1, 0, 1), "advantage")
    n = max(0, min(20, 21 + mod - dc))
    return (
        1 - (1 - F(n, 20)) ** 2
        if edge == 1
        else F(n, 20) ** 2
        if edge == -1
        else F(n, 20)
    )


def usable(row):
    if not row["eligible"]:
        return F()
    return F(1) if row["second"] else d20(row["ability"], row["scrollDC"])


def attempt(
    people,
    *,
    bookcase,
    spent=False,
    locket=False,
    alert=False,
    touch=True,
    briefed=False,
):
    """One prior opportunity to search, one scroll maximum. No free new spells.
    A quiet minute permits willing contact in this conditional branch.
    """
    require(
        len(people) == 4
        and all(
            type(v) is bool for v in (bookcase, spent, locket, alert, touch, briefed)
        ),
        "not a party",
    )
    visible = any(v["passive"] >= 13 for v in people)
    search = d20(max(p["investigation"] for p in people), 14) if bookcase else F()
    innate = any(
        (v["prepared"] or (briefed and v["name"] == "Cleric" and v["second"]))
        and not spent
        for v in people
    )
    use = max(usable(v) for v in people)
    chance = F(1) if innate else search * use
    # Diplomat, observer, investigator and caster may be different
    # people; explicit prior communication and time are required.
    a = d20(max(p["persuasion"] for p in people), 14, int(locket) - int(alert))
    calm = a * a if alert else a
    return {
        "insight": F(visible),
        "book": search,
        "person": F(innate),
        "readScroll": use,
        "calm": calm,
        "castWithClue": chance * visible,
        "opportunity": chance * visible * calm * touch,
    }


def sweep(actors):
    rows = []
    groups = tuple(itertools.combinations(sorted(party_edition.REVIEWED), 3))
    require(len(groups) == 286, "missing teammates")
    for desc, book, empty, locket, alert, briefed in (
        ("as-is", False, False, False, False, False),
        ("scan", True, False, False, False, False),
        ("locket", True, False, True, False, False),
        ("alert", True, False, False, True, False),
        ("both", True, False, True, True, False),
        ("spent", True, True, False, False, False),
        ("briefed", True, False, False, False, True),
        ("briefed-no-scroll", False, False, False, False, True),
    ):
        totals = defaultdict(lambda: defaultdict(F))
        for allies in groups:
            partners = [actors[x] for x in allies]
            for seat, actor in actors.items():
                seen = attempt(
                    [actor, *partners],
                    bookcase=book,
                    spent=empty,
                    locket=locket,
                    alert=alert,
                    briefed=briefed,
                )
                for key, p in seen.items():
                    totals[seat][key] += p
        for name, values in totals.items():
            net = values["opportunity"] - totals["Ref"]["opportunity"]
            rows.append(
                dict(
                    seat=name,
                    condition=desc,
                    clericSwap=briefed,
                    search=book,
                    personalSpent=empty,
                    locket=locket,
                    ambushed=alert,
                    parties=len(groups),
                    **{k: v / 286 for k, v in values.items()},
                    net=net / 286,
                    rankEligible=False,
                )
            )
    return rows


def directions(contacts):
    from strength.adventure import benefit_review as ledger
    from strength.adventure import sanctum_report

    initial = ROOT / "docs/work-notes/rope-aftermath-20261226"
    [(n, h)] = [
        (n, h)
        for k, n, h in json.loads((initial / "evidence.json").read_bytes())["files"]
        if k == "history.csv"
    ]
    previous = data(initial / "history.csv")
    require(
        sha((initial / "history.csv").read_bytes()) == h and len(previous) == n == 2010,
        "different historical pairs",
    )
    pairs = []

    def add(scope, name, plan, measure, before, after, original, changed):
        pairs.append(
            ledger.flow(
                scope,
                name,
                "base",
                plan,
                measure,
                "Ref",
                (before, after, original, changed),
                lambda v: v,
            )
        )

    relevant = defaultdict(dict)
    for row in contacts:
        relevant[row["seat"]][row["condition"]] = row["opportunity"]
    for name, series in relevant.items():
        if name == "Ref":
            continue
        base = relevant["Ref"]
        for left, right in (
            ("as-is", "scan"),
            ("scan", "locket"),
            ("scan", "alert"),
            ("alert", "both"),
            ("scan", "spent"),
            ("scan", "briefed"),
            ("as-is", "briefed-no-scroll"),
        ):
            label = left + "-" + right
            add(
                "4/hollow/" + label,
                name,
                label,
                "contact",
                (series[left],) * 2,
                (series[right],) * 2,
                (base[left],) * 2,
                (base[right],) * 2,
            )
    sanctum_report.audit()
    established = data(sanctum_report.PUBLIC / "effects.csv")
    previous_effect = {}
    for v in established:
        if v["policy"] != "handoff":
            continue
        coord = v["grid"], v["wave"], v["replace"]
        previous_effect[coord, v["custody"]] = v
    for key, stance in previous_effect:
        if stance != "loose":
            continue
        a, b = previous_effect[key, "loose"], previous_effect[key, "guard"]
        mode, wave, who = key
        for way in ("early", "confirmed"):

            def val(x, side, way=way):
                early = way == "early"
                low = F(
                    int(x[way + side]), int(x["starts" if early else "fivePerSeed"])
                )
                return low, low if early else F(1)

            label = f"18/4E/{mode}/{wave}/loose-guard/{way}"
            add(
                label,
                who,
                "loose-guard",
                way,
                val(a, "A"),
                val(b, "A"),
                val(a, "B"),
                val(b, "B"),
            )
    counts = defaultdict(Counter)
    for z in pairs:
        counts[z["scope"]][z["known"]] += 1
    require(
        len(counts) == 19 and not (set(counts) & {a["scope"] for a in previous}),
        "wrong comparison cohort",
    )
    previous.extend(
        dict(scope=k, n=sum(c.values()), **{l: c[l] for l in ledger.LABELS})
        for k, c in sorted(counts.items())
    )
    return previous, pairs


def patient(hours, *, cure_before=None, rest_after=(), old=False):
    """Clock since meeting Paloma. The festival is not the victim's clock.
    True means verified sunlight at that hourly save. A long rest
    removes a level only on its independently certified completion.
    """
    require(
        type(hours) is tuple
        and all(type(v) is bool for v in hours)
        and type(old) is bool
        and (
            cure_before is None
            or (
                type(cure_before) is int
                and 1 <= cure_before <= len(hours)
                and hours[cure_before - 1]
            )
        )
        and type(rest_after) is tuple
        and all(type(i) is int and 8 <= i <= len(hours) for i in rest_after)
        and all(v - u >= 24 for u, v in itertools.pairwise(rest_after)),
        "unknown time or unavailable intervention",
    )
    mass = {3: F(1)}
    for n, sun in enumerate(hours, 1):
        future = defaultdict(F)
        for level, w in mass.items():
            if level == 6:
                future[6] += w
                continue
            if sun or cure_before is not None and cure_before <= n:
                success = F(1)
            elif old:
                success = d20(2, 13, -int(level >= 3))
            else:
                success = d20(2 - 2 * level, 13)
            for stage, share in ((level, success), (level + 1, 1 - success)):
                if stage != 6 and n in rest_after:
                    stage = max(0, stage - 1)
                future[stage] += w * share
        mass = future
    require(sum(mass.values()) == 1, "patient lost")
    return 1 - mass.get(6, 0)


def clocks():
    table = []
    for n in (0, 1, 2, 3, 4, 5, 6, 7, 8, 12, 16):
        for legacy in (False, True):
            scenarios = [
                ("unprotected", (False,) * n, None, ()),
                ("sun-each", (True,) * n, None, ()),
            ]
            if n:
                scenarios.extend(
                    [
                        ("one-sun", (True,) + (False,) * (n - 1), None, ()),
                        ("treated-in-sun", (True,) + (False,) * (n - 1), 1, ()),
                    ]
                )
            if n >= 8:
                scenarios.append(
                    (
                        "first-eight-safe-rest",
                        (True,) * 8 + (False,) * (n - 8),
                        None,
                        (8,),
                    )
                )
            for name, h, c, r in scenarios:
                table.append(
                    {
                        "hours": n,
                        "edition": 2014 if legacy else 2024,
                        "condition": name,
                        "survival": patient(h, cure_before=c, rest_after=r, old=legacy),
                        "rankEligible": False,
                    }
                )
    return table


def tables():
    actors = profiles()
    a, b = endings()
    scans = sweep(actors)
    history, pairs = directions(scans)
    return {
        "books": a,
        "returns": b,
        "people": list(actors.values()),
        "contacts": scans,
        "clock": clocks(),
        "history": history,
        "directions": pairs,
    }


def write(out=None):
    record = check()
    if out is not None:
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
            "external outputs",
        )
        out.mkdir()
        record["tables"] = [save(out, f, t) for f, t in tables().items()]
        (out / "evidence.json").write_bytes(encode(record))
    else:
        raw = json.loads((PUBLIC / "evidence.json").read_bytes())
        chunks = raw.pop("tables")
        require(record == raw and len(chunks) == 7, "changed exercise")
        for (k, vals), (name, n, h) in zip(tables().items(), chunks, strict=True):
            require(
                name == k + ".csv"
                and len(vals) == n
                and sha((PUBLIC / name).read_bytes()) == h
                and data(PUBLIC / name)
                == [
                    {key: ("" if v is None else str(v)) for key, v in row.items()}
                    for row in vals
                ],
                "different outcomes",
            )


if __name__ == "__main__":
    write(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
