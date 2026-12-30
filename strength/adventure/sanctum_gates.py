"""Location-specific barriers. Learning the passphrase, crossing and arriving are distinct facts."""

from dataclasses import dataclass
from functools import lru_cache

from strength.adventure.chain_catalog import read, require
from strength.adventure.validation import digest

BOOK = "adventure/adventure-aud.json"
CITES = {
    "6/10/3": "2dbaccdc57cec1f07b5064b5b9921435831ff6403255000deb886f7219f55ccd",
    "6/12/3/3": "70f5225e3cb134ed84d10053524cea15f7b107913f495f8985679bfe862e1e64",
    "6/12/4/3/4": "665e72faada53b9e9e07170dba711756340e34294869cdf3f57dfdee4d94f4f1",
    "6/12/4/11": "59522dd4399e17c81c741d639e67a56507f628a01bca4fd1abfe2081725d8daf",
    "6/12/4/14": "2b563ba3e81e28a4f328c96eea5ba1259ef6f9c041fbf587845a3801422257de",
    "6/13": "84bfd7234b2fbbed561863570ee9afc64ef283c549ab655d8fc8105fbe185d00",
    "6/5/1": "faeae74411b4ba459329fcb9639774b1cff490c6f21ea5d2527a41726adf78e9",
    "7/6": "ef8eff7be17eb68987e012aea066c70bce502ea0961fd89403dbf3e84156e927",
    "7/7": "073bdf908ed105fe0d2ccbe4858764942e28b929b7a7f9af12a45cc4a0cf8bdc",
    "7/8/2": "b4f9e757a13ed192cb3511747ca141fb861c64c463e804e7b4ed4203083f8e08",
    "7/8/3/14": "f9d47600bdeff02323e24fba3f6edff793d5859153d215e156faee76a1fe653a",
}
SPELLS = {
    10: "77c22be7cb6cc3aec5e8d395c0fbd78109b4dbcc34cecb3eccde0e1f774bb6f9",
    14: "80c8281e37b7c5c622e1e2be77e26c06804c50ded9c609d96c9b9ae94c2b2996",
    203: "acf13049fac445fa84085a53b7d1ba6176d28c1b321430ec8eb10ffb685f8d2a",
    103: "124d48b815d7ae1acdbdd52f7c3d1159b92f9f86dcacba89b9f6f40895741837",
    318: "6403ebdb1f895dd5d079304d184e50f99fec688026fdc765b8fb7e813d3864d8",
}


@lru_cache(None)
def verify():
    for k, h in CITES.items():
        require(
            digest(read(BOOK, "/adventureData/0/data/" + k.replace("/", "/entries/")))
            == h,
            "changed ward",
        )
    for n, h in SPELLS.items():
        require(
            digest(read("spells/spells-xphb.json", "/spell/" + str(n))) == h,
            "different casting rules",
        )
    return {"book": CITES, "spells": {str(k): v for k, v in SPELLS.items()}}


BLOCKED = (
    "Arcane Eye",
    "Beast Sense",
    "Clairvoyance",
    "Locate Creature",
    "Locate Object",
    "Passwall",
    "Scrying",
)


def phrase(
    *, read_seconds=0, journal=False, answer=False, victim_area=None, received=False
):
    require(
        all(type(t) is bool for t in (journal, answer, received))
        and type(read_seconds) is int
        and read_seconds >= 0,
        "no observation",
    )
    require(not answer or victim_area in ("C2", "C3", "C4"), "different witness")
    return received and ((journal and read_seconds >= 600) or answer)


def gallery(*, knows, heard, spoke, crossed):
    require(
        type(knows) is type(heard) is bool
        and type(spoke) is type(crossed) is int
        and min(spoke, crossed) >= 0,
        "invalid passage",
    )
    return knows and heard and spoke <= crossed < spoke + 60


def adjudicate(zone, spell, *, paid=False, second=0, covered=False):
    require(
        zone in ("C10", "Z13", "ward")
        and type(paid) is type(covered) is bool
        and type(second) is int
        and second >= 0,
        "wrong barrier",
    )
    if not paid:
        return "no-proof"
    if spell in BLOCKED:
        return "spent-no-effect"
    if zone == "C10":
        if spell in ("Disintegrate", "Antimagic Field", "Knock", "Dispel Magic"):
            return "passphrase-still-required"
        return "unverified"
    if spell == "Antimagic Field":
        if covered and second < 3600:
            return "suppressed-in-area"
        return "unprotected"
    if zone == "ward":
        return "cannot-dispel" if spell == "Dispel Magic" else "unverified"
    if spell == "Dispel Magic":
        return "ends-arcane-lock"
    if spell == "Knock":
        return "noisy-suppression" if second < 600 else "expired"
    return "unverified"


@dataclass(frozen=True)
class Transit:
    """Bind only the exercise's objective; movement is still an upstream obligation."""

    level: int
    locations: tuple
    spell_or_passphrase: bool = False
    decision_ended: bool = False

    def outcome(self):
        require(
            type(self.level) is int
            and self.level in (18, 19)
            and type(self.locations) is tuple
            and type(self.decision_ended) is type(self.spell_or_passphrase) is bool,
            "different departure",
        )
        prior = -1
        last = None
        reached = False
        for at, origin, dest in self.locations:
            require(
                type(at) is int
                and at > prior
                and type(origin) is str
                and origin
                and type(dest) is str
                and dest
                and origin != dest
                and (last is None or last == origin),
                "invalid crossing",
            )
            prior, last = at, dest
            reached |= (self.level == 18 and (origin, dest) == ("C13", "tunnels")) or (
                self.level == 19 and dest == "Z14-threshold"
            )
        require(not (reached and self.decision_ended), "achievement cannot be revoked")
        return True if reached else False if self.decision_ended else None
