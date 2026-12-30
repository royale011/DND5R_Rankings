"""Do not turn a ward, a volunteered promise, or a second source of assistance into an automatic kill."""

import json
import sys
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure import hook_choices as jobs
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode
from strength.score_ranges import Span

PUBLIC = ROOT / "docs/work-notes/possession-20261226"
WARD = "Protection from Evil and Good"
BREAK = "Dispel Evil and Good"
SPECIAL = ("Lesser Restoration", "Remove Curse")
X = {
    10: "77c22be7cb6cc3aec5e8d395c0fbd78109b4dbcc34cecb3eccde0e1f774bb6f9",
    26: "ecc821569026bff760f1fa6250b1ce5ffb420847fd398771e62118082064bf0e",
    43: "7754a2dd7ccbc080855b4c8a19f3946adf3ee7e0054c8d0af95c722e8928471d",
    95: "34d6a23bb911d5a03352f6fb9ba65c70da51771c9872aeb01f769b5fd6722cd5",
    102: "480147e45e28878a7cef39848a339f2ec4b1264d924a3830aa37d75b12ae37a2",
    103: "124d48b815d7ae1acdbdd52f7c3d1159b92f9f86dcacba89b9f6f40895741837",
    168: "8b8d7f05a04f92378b05515e07c7450a108046772ac124cb640fe7a498dfbb38",
    175: "e8b008c4ff471d04f5f2c80d30b415359d432fb491f7d7d59a2061c266a4baa9",
    207: "51f4d8279f4cc3aae3b0680b1d6cbd5fed305ba43c0d8b154015044f078c9a47",
    218: "03a4af9d01a192e81521c7d1142d189ca3135fe19654d77fd97a5a59fa7bca38",
    277: "b3a9ddc4d99e81bed23beaecfeeb366067e90deb9b94781ca43b737a934d483a",
    278: "60dfc8be1b3226a173e25cc4fcf8f8d4ed1469c377f4cb4a8ecddb043d7ba1bb",
    287: "a2ac338d919af4128236e3ce01478ca4af46088eafeb534bb8d0c987763a43dc",
    294: "310f963f35931571a3a7dc13cb62298ab3b2141d7a054a7dc8583201bbfaa6c0",
}
OLD = {
    100: "c8b3e604053f5be68a39262e53d56f3b909d97eee1129817ccecf92bb67f7fb4",
    170: "2c0422eaacc54af520aa793c3ab5035cef18b30a4d1e5cbf7127815906751c24",
    211: "1085f6d250dc953a24408c4877c966832279015cbf6d7e57acc83a6ec40a751d",
    267: "716d4665c5856bbc1edc749082b118d4b8446aae30bf25bf587581c3790da6fb",
}
OTHER = {
    "variantrules.json#/variantrule/174": "764f3f0d023260ec6ffb9b04a0d8395ae8957ede2d334fe90b9309c79072c2a5",
    "bestiary/bestiary-mm.json#/monster/236": "9ecf7b299c409645cec8736ea43eef3f101a7b98dd2029e4d159ce2550149ae9",
    "bestiary/bestiary-xmm.json#/monster/259": "6f7b9658fe17c2e165e2126bf788d19b57084c5b6ac818d04817a570e3aaf219",
}


def spells():
    pins = OTHER.copy()
    for source, base in (("phb", OLD), ("xphb", X)):
        for i, h in base.items():
            pins[f"spells/spells-{source}.json#/spell/{i}"] = h
    for key, h in pins.items():
        require(jobs.digest(read(*key.split("#"))) == h, "changed rule: " + key)
    jobs.check()
    chapter = read("adventure/adventure-jttrc.json", "/adventureData/0/data/4")
    require(
        "possess" not in json.dumps(chapter).lower(), "review express possession clause"
    )
    return {
        "pins": pins,
        "adventure": jobs.HOLLOW,
        "code": sha(Path(__file__).read_bytes()),
        "inputs": sha((jobs.PUBLIC / "evidence.json").read_bytes()),
        "rankEligible": False,
    }


@dataclass(frozen=True)
class Attempt:
    """Only after verification of cost, reach, valid target, actions and spell source."""

    spell: str
    paid: bool
    touch: bool
    willing: bool = False
    holy_water_spent: bool = False
    concentrating: bool = False
    second_action: bool = False
    elapsed: int = 0
    inside: bool = False

    def resolve(self, *, possession):
        require(
            type(possession) is bool
            and type(self.elapsed) is int
            and self.elapsed >= 0
            and all(
                type(x) is bool
                for x in (
                    self.paid,
                    self.touch,
                    self.willing,
                    self.holy_water_spent,
                    self.concentrating,
                    self.second_action,
                    self.inside,
                )
            ),
            "invalid timing",
        )
        if not self.paid:
            return "no-source"
        if self.spell in SPECIAL:
            return "separate-300" if self.touch else "no-contact"
        if self.spell == WARD:
            if not (self.touch and self.willing and self.holy_water_spent):
                return "missing-requirement"
            if not self.concentrating or self.elapsed >= 600:
                return "expired"
            return "ward-only"
        if self.spell == BREAK:
            if not (
                self.touch
                and self.second_action
                and self.concentrating
                and self.elapsed < 60
            ):
                return "no-break"
            return "ends-possession" if possession else "unproved-classification"
        if self.spell == "Hallow":
            return (
                "while-inside" if possession and self.inside else "no-separation-proof"
            )
        if self.spell == "Magic Circle":
            return "circle-only" if self.inside else "outside"
        if self.spell == "Greater Restoration":
            return "curse-ruling"
        require(
            self.spell
            in {
                "Protection from Poison",
                "Dispel Magic",
                "Calm Emotions",
                "Antimagic Field",
                "Banishment",
                "Sanctuary",
                "Detect Evil and Good",
            },
            "review another effect",
        )
        return "no-separation-proof"


def actor_control(effect, *, current, will_repossess, new_save):
    require(
        effect in ("ward-only", "expired", "missing-requirement", "no-source")
        and all(type(v) is bool for v in (current, will_repossess, new_save)),
        "wrong ward",
    )
    active = effect == "ward-only"
    return {
        "forceExit": False,
        "blockNew": active and not current and will_repossess,
        "advantage": active and current and new_save,
        "bonusToDiplomat": False,
    }


def separation(spell, cast_at, zero_at, *, outside_confirmed, host_alive):
    require(
        spell in SPECIAL
        and type(cast_at) is int
        and cast_at >= 0
        and (zero_at is None or type(zero_at) is int and zero_at >= cast_at)
        and type(outside_confirmed) is type(host_alive) is bool,
        "missing sequence",
    )
    return bool(
        host_alive
        and outside_confirmed
        and zero_at is not None
        and zero_at - cast_at < 300
    )


def prices(
    *, ends, defeated, delivered, independent=False, first=F(1, 2), outcome=F(1, 2)
):
    """Three shared outcomes. Do not pay extra for a promise or the means used."""
    require(
        all(x is None or type(x) is bool for x in (ends, defeated, delivered))
        and type(first) is type(outcome) is F
        and 0 < first < 1
        and 0 < outcome < 1
        and type(independent) is bool
        and not (defeated and ends is not True)
        and not (defeated and delivered and not independent)
        and (not independent or defeated is True),
        "inconsistent mission",
    )
    parts = (
        (ends, first * outcome),
        (defeated, first * (1 - outcome)),
        (delivered, 1 - first),
    )
    return Span(
        sum((w for v, w in parts if v is True), F(0)),
        sum((w for v, w in parts if v is not False), F(0)),
    )


def for_both(event, *, witnessed_separate_kill=False, open_help=False):
    require(
        isinstance(event, jobs.Foundry)
        and type(open_help) is type(witnessed_separate_kill) is bool,
        "bad testimony",
    )
    facts = event.observe()
    require(
        facts["freedByParty"] == witnessed_separate_kill,
        "no actual defeat outside the body",
    )
    require(
        not open_help or (facts["rosa"] and not facts["endsAffliction"]), "not waiting"
    )
    return prices(
        ends=True if facts["endsAffliction"] else None,
        defeated=True if facts["defeated"] else False if facts["external"] else None,
        delivered=facts["rosa"],
        independent=witnessed_separate_kill,
    )


def rows():
    byspell = []
    for i, poss in product(X, (False, True)):
        s = read("spells/spells-xphb.json", "/spell/" + str(i))
        attempt = Attempt(s["name"], True, True, True, True, True, True, 6, True)
        effect = attempt.resolve(possession=poss)
        byspell.append(
            {
                "spell": s["name"],
                "level": s["level"],
                "treatAsPossession": poss,
                "resultWhenValid": effect,
                "listedWindow": 300 if effect == "separate-300" else 0,
                "automaticDeath": False,
                "rankEligible": False,
            }
        )
    outcomes = []
    for k, (a, b, c) in {
        "defeat-and-return": (True, True, True),
        "killed-hosted": (True, True, False),
        "external-complete": (True, False, True),
        "waiting-for-help": (None, None, True),
        "temporarily-out": (None, None, None),
        "defeated-return-open": (True, True, None),
        "return-only": (False, False, True),
    }.items():
        for p, q in product((F(1, 3), F(1, 2), F(2, 3)), (F(1, 4), F(1, 2), F(3, 4))):
            z = prices(
                ends=a,
                defeated=b,
                delivered=c,
                independent=k in ("defeat-and-return", "defeated-return-open"),
                first=p,
                outcome=q,
            )
            outcomes.append(
                {
                    "case": k,
                    "paloma": p,
                    "rosa": 1 - p,
                    "village": p * q,
                    "defeat": p * (1 - q),
                    "low": z.low,
                    "high": z.high,
                    "rankEligible": False,
                }
            )
    return {"effects": byspell, "values": outcomes}


def record(folder=None):
    meta = spells()
    if folder is not None:
        require(
            not folder.exists() and not folder.resolve().is_relative_to(ROOT.resolve()),
            "outside repository",
        )
        folder.mkdir()
        meta["tables"] = [save(folder, k, r) for k, r in rows().items()]
        (folder / "evidence.json").write_bytes(encode(meta))
        return
    baseline = json.loads((PUBLIC / "evidence.json").read_bytes())
    chunks = baseline.pop("tables")
    require(baseline == meta, "outdated version")
    for (name, c, h), (k, r) in zip(chunks, rows().items(), strict=True):
        require(
            name == k + ".csv"
            and len(r) == c
            and sha((PUBLIC / name).read_bytes()) == h
            and jobs.data(PUBLIC / name)
            == [{j: str(v) for j, v in val.items()} for val in r],
            "changed table",
        )


if __name__ == "__main__":
    record(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
