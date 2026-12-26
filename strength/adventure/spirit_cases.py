"""Specific text can confer immunity, interrupt control or make a *new* possession essential."""

import json
import sys
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure import hollow_rulings as rules
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/spirits-20261226"
SHEM = {
    "5/3": "fdf312d42e8f70c222303a8b353b28f9c387ba1237fee8baf9f8ce2ac7ffc566",
    "8/1/11": "0d9ebe2dec156c0fc209de14e0684945c182c1c2e1ea8baa86f6085c59f6cbc1",
    "8/5": "9991d8c2193edb274e0777e17e4963f9a43b9c4d9d80d6eebf881803416f9879",
    "8/6/7": "c347a5a6c7c4ee1a8ffec6855a2e58e2f1c73ef15480e2eb0a3e7a1e7e649399",
}
HEART = {
    "5": "c366568294e1047086c3d9dd16661e4ed43c85c8b515f212722a07f450a2300d",
    "10/3/5/4": "0bf5841e71bf8266ba8adcd8fbf5932b0a5e4304c9fd2354c956d6da583efade",
    "10/3/23/2": "91f189b426309b085c2894d331d1391033bc6f3e56e595a2c7f0e1f7653251aa",
    "10/3/23/3": "fe5944b33ab4b8f779a5fda571feaaa1b8a91f03bdbeef39246355f6901e7351",
    "10/3/23/4": "46ada55c5bd52e722e0f944fbb7b74b54086573f6c4a3104815b00949be5d075",
    "11": "e41930af16ec2e2ef854751dced3548ed2e42be73fbb8aedc5773fdf847f5444",
}
PINS = {
    "bestiary/bestiary-cm.json#/monster/32": "14230cbe01d79894eccb4c9a575e8d1f66820f74a6387c2ffe243dcc0a56c897",
    "items.json#/item/2062": "cb93ea110e30de9e63c544b4c144c362108f816b68d21f0cd8c4e9dac5f3b5c8",
    "bestiary/bestiary-mm.json#/monster/155": "b2774e66911251c6de7553a7529cc103c8faf28e83244fa1f8f136ab08a95e41",
    "bestiary/bestiary-xmm.json#/monster/168": "0f8c9b518b44e4281bcb2272531c23cab3e81ba6280e2258342001a437680d5a",
}


def check():
    rules.spells()
    for key, h in PINS.items():
        require(digest(read(*key.split("#"))) == h, "changed monster")
    for book, ch, cases in (("cm", 6, SHEM), ("kftgv", 9, HEART)):
        for k, h in cases.items():
            ptr = f"/adventureData/0/data/{ch}/entries/" + k.replace("/", "/entries/")
            require(
                digest(read(f"adventure/adventure-{book}.json", ptr)) == h,
                "changed ghost bargain",
            )
    return {
        "rankEligible": False,
        "program": sha(Path(__file__).read_bytes()),
        "rules": sha(Path(rules.__file__).read_bytes()),
        "pins": PINS,
        "heart": HEART,
        "song": SHEM,
    }


def turns(mod, *, warded=False, after=0, break_after=None):
    """One target already chosen in Event 5; count opportunities before each end-of-turn save.
    A new ward after the specified number of turns requires real consent and receipt upstream.
    """
    require(
        type(mod) is int
        and type(warded) is bool
        and type(after) is int
        and 0 <= after <= 10
        and (
            break_after is None or type(break_after) is int and 0 <= break_after <= 10
        ),
        "unknown time",
    )
    fail = 1 - rules.jobs.d20(mod, 15)
    p = F(0) if warded else fail
    loss = F()
    for turn in range(10):
        if break_after == turn:
            p = F()
        loss += p
        p *= fail ** (2 if after and turn >= after else 1)
    return loss


def crush(*, mass, position, spent, die, original=True, closed=False):
    require(
        type(mass) is int
        and mass >= 0
        and all(type(t) is bool for t in (position, spent, original, closed))
        and type(die) is int
        and 1 <= die <= 20,
        "unreviewed trigger",
    )
    if not (position and spent and mass >= 1000 and die + 3 < 15):
        return None
    if original:
        return "book"
    return "replacement" if closed else None


@dataclass(frozen=True)
class Host:
    name: str
    willing: bool
    humanoid: bool
    feet: int
    visible: bool = True
    living: bool = True
    immune: bool = False
    ward_until: int = 0
    controller: str | None = None

    def available(self, at, released):
        require(
            type(self.name) is str
            and self.name
            and all(
                type(t) is bool
                for t in (
                    self.willing,
                    self.humanoid,
                    self.visible,
                    self.living,
                    self.immune,
                )
            )
            and type(self.feet) is int
            and self.feet >= 0
            and type(self.ward_until) is int
            and self.ward_until >= 0
            and type(at) is int
            and at >= 0,
            "invalid host",
        )
        guarded = at < self.ward_until and not (
            self.controller and self.controller in released
        )
        return (
            self.willing
            and self.humanoid
            and self.living
            and self.feet <= 5
            and self.visible
            and not self.immune
            and not guarded
        )


@dataclass(frozen=True)
class Delivery:
    # Route after the four spirits are actually released. That condition
    # makes entry safe. An alternative entry is not ruled out by a missing row.
    spirits: tuple[str, ...]
    hosts: tuple[Host, ...]
    host: str
    at: int
    left: int
    fitted: int
    shard_holder: str
    ghost_released: bool
    ended: int | None = None
    dropped: tuple[str, ...] = ()

    def resolves(self):
        require(
            len(set(self.spirits)) == len(self.spirits) <= 4
            and all(type(s) is str and s for s in self.spirits)
            and all(isinstance(h, Host) for h in self.hosts)
            and len(self.hosts) == len({h.name for h in self.hosts})
            and type(self.ghost_released) is bool
            and all(type(q) is int for q in (self.at, self.left, self.fitted))
            and 0 <= self.at < self.left < self.fitted
            and (
                self.ended is None or type(self.ended) is int and self.ended >= self.at
            )
            and set(self.dropped) <= {h.controller for h in self.hosts if h.controller},
            "inconsistent sequence",
        )
        who = next((h for h in self.hosts if h.name == self.host), None)
        if (
            not who
            or not who.available(self.at, self.dropped)
            or not self.ghost_released
            or len(self.spirits) < 4
        ):
            return None
        if self.ended is not None and self.ended <= self.fitted:
            return None
        return True if self.shard_holder == who.name else None


def tables():
    puppet = []
    for mod in (-1, 0, 2, 4, 6):
        for policy, kw in (
            ("none", {}),
            ("prior", {"warded": True}),
            ("ward-after-one", {"after": 1}),
            ("break-after-one", {"break_after": 1}),
        ):
            puppet.append(
                {
                    "charismaSave": mod,
                    "case": policy,
                    "firstControl": 0
                    if policy == "prior"
                    else 1 - rules.jobs.d20(mod, 15),
                    "turns": turns(mod, **kw),
                    "rankEligible": False,
                }
            )
    impact = []
    for mass, there, used, original, closed in product(
        (999, 1000), (False, True), (False, True), (False, True), (False, True)
    ):
        total = sum(
            crush(
                mass=mass,
                position=there,
                spent=used,
                die=d,
                original=original,
                closed=closed,
            )
            is not None
            for d in range(1, 21)
        )
        impact.append(
            {
                "pounds": mass,
                "under": there,
                "action": used,
                "intact": original,
                "alternativeBook": closed,
                "confirmed": total,
                "faces": 20,
                "rankEligible": False,
            }
        )
    trials = []
    for guarded, stop, second, retained, interrupt in product((False, True), repeat=5):
        a = Host(
            "first",
            True,
            True,
            5,
            ward_until=600 if guarded else 0,
            controller="caster" if guarded else None,
        )
        b = Host("second", True, True, 5)
        if stop and not guarded:
            continue
        chosen = "second" if second else "first"
        route = Delivery(
            ("a", "b", "c", "d"),
            (a, b),
            chosen,
            60,
            66,
            120,
            chosen if retained else "carrier",
            True,
            100 if interrupt else None,
            ("caster",) if stop else (),
        )
        trials.append(
            {
                "warded": guarded,
                "endedConcentration": stop,
                "chosen": chosen,
                "hasShard": retained,
                "expelledEarly": interrupt,
                "outcome": "mended" if route.resolves() else "open",
                "rankEligible": False,
            }
        )
    return {"puppets": puppet, "ending": impact, "hosts": trials}


def run(out=None):
    stamp = check()
    if out is not None:
        require(
            not out.resolve().is_relative_to(ROOT.resolve()) and not out.exists(),
            "external output",
        )
        out.mkdir()
        stamp["tables"] = [save(out, n, t) for n, t in tables().items()]
        (out / "evidence.json").write_bytes(encode(stamp))
        return
    stored = json.loads((PUBLIC / "evidence.json").read_bytes())
    table = stored.pop("tables")
    require(stored == stamp, "source drift")
    for (name, rows, h), (k, v) in zip(table, tables().items(), strict=True):
        require(
            name == k + ".csv"
            and rows == len(v)
            and sha((PUBLIC / name).read_bytes()) == h
            and data(PUBLIC / name) == [{i: str(j) for i, j in s.items()} for s in v],
            "different evidence",
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
