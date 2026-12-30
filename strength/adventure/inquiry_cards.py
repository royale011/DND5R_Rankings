"""Bind speeds, saves and base abilities to the already audited hands, outside the checkout."""

import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path
from typing import NamedTuple
from unittest.mock import patch

from strength.build_scope import admitted
from strength.damage import named_cards
from strength.function.named_profiles import inputs
from strength.physical_workers import Job, run_jobs
from strength.resources.cold_cards import options
from strength.storage import ROOT

from .chain_catalog import require
from .inputs import full_vocabulary
from .social_report import verify
from .social_roster import EXTRA, Actor, actor, companions, families, todo
from .validation import digest


class Seat(NamedTuple):
    actor: Actor
    speed: int
    con_save: int
    strength: int
    dex_save: int
    sending: bool = False
    special: bool = False
    stored: bool = False
    dispel: bool = False
    invisible: bool = False
    wis_save: int = 0
    escape: tuple = ()
    swift: bool = False
    tools: bool = False
    reliable: bool = False

    def lock(self):
        # The original Tools modifier already includes proficiency. In the
        # original skill projection its separate training bit may be absent.
        check = self.actor["Tools"]
        if not self.tools and not check.trained:
            return None
        return check._replace(trained=True, floor=max(10 if self.reliable else 1, check.floor))


def other_seats(level):
    guard, guide = companions(level)
    return Seat(guard, 30, 3, 3, 2, wis_save=1), Seat(guide, 30, 2, 1, 3, wis_save=2)


def spells(c, save):
    # Visibility flags only. They do not pay materials or slots.
    known = set(c["known"])
    return [
        "Sending" in known,
        "Sending" in set(c["free"]) | set(c.get("always", [])),
        "Sending" in c.get("stored", []),
        "Dispel Magic" in known,
        bool({"See Invisibility", "True Seeing"} & known),
        save,
        [
            sorted({"Passwall", "Stone Shape", "Gaseous Form", "Wind Walk", "Disintegrate"} & known),
            list(c.get("slots", c.get("normal_slots", ()))),
            bool(c.get("readyDI", False)),
        ],
    ]


def collect(chunk):
    rows = {}
    with full_vocabulary() as modules:
        prep = modules[2]
        try:
            with patch.dict(prep.inputs.SKILLS, EXTRA):
                for key, _, level in chunk:
                    for _, (card,) in options(key, level, 0, 0):
                        rows[digest(card)] = [
                            card["speed"],
                            card["save"][2],
                            card["stat"][0],
                            card["save"][1],
                            *spells(card, card["save"][4]),
                        ]
        finally:
            prep.normal.cache_clear()
    return rows


def tables(root, out, n):
    require(1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external working directory")
    rows = json.loads((root / "openings.json").read_bytes())
    verify(rows)
    out.mkdir()
    jobs = [
        Job(
            str(j),
            (
                sys.executable,
                "-B",
                "-m",
                "strength.adventure.inquiry_cards",
                "part",
                str(out),
                str(j),
                str(n),
            ),
            env={"DND5R_SOURCE_ONLY_ROSTER": "1"},
            timeout=900,
        )
        for j in range(n)
    ]
    for r in run_jobs(jobs, n):
        require(r.exitcode == 0, str(r.stderr[-700:]))
    bodies = {}
    for j in range(n):
        for k, entry in json.loads((out / f"{j}.json").read_bytes()).items():
            require(bodies.setdefault(k, entry) == entry, "body mismatch")
    for r in rows:
        if r["role"] == "build":
            c = named_cards.card(root / "cards", r["key"], r["level"], r["variant"])
            require(r["source"] == digest(c), "changed named hand")
            q = inputs(c)
            bodies[r["source"]] = [
                q["speed"],
                q["saves"][2],
                c["modifiers"]["str"],
                q["saves"][1],
                *spells(q, q["saves"][4]),
            ]
    require({r["source"] for r in rows} == bodies.keys(), "unpaired checks")
    (out / "bodies.json").write_text(json.dumps(bodies, sort_keys=True), encoding="utf8")
    print(len(bodies), digest(bodies))


def join(root, bodies_dir, signature):
    rows = json.loads((root / "openings.json").read_bytes())
    verify(rows)
    model = families(rows)
    bodies = json.loads((bodies_dir / "bodies.json").read_bytes())
    require(digest(bodies) == signature, "physical card drift")
    careers = admitted()
    data = defaultdict(Counter)
    for r in rows:
        key = (r["key"], r["role"], r["variant"], r["level"])
        a = actor(r["scores"], r["trained"], r["rogue"], r["silver"])
        levels = (
            Counter(careers[key[0], key[2]].classes[: key[3]])
            if key[1] == "build"
            else Counter({r["cls"]: r["level"]})
        )
        require(levels["Rogue"] == r["rogue"], "wrong Rogue level")
        physical = bodies[r["source"]]
        spells, slots, divine = physical[-1]
        require(all(type(n) is int and n >= 0 for n in slots) and type(divine) is bool, "missing slots")
        body = Seat(
            a,
            *physical[:-1],
            escape=(tuple(spells), tuple(slots), divine),
            swift=max(levels["Monk"], levels["Rogue"]) >= 2,
            tools=key[1] != "build" and r["cls"] in ("Artificer", "Rogue"),
            reliable=levels["Rogue"] >= 7,
        )
        require(
            all(type(v) is int for v in (*body[1:5], body.wis_save))
            and all(type(v) is bool for v in body[5:10])
            and body.speed > 0,
            "invalid movement or save",
        )
        data[key][body] += F(str(r["mass"]))
    for key, amounts in data.items():
        total = sum(amounts.values())
        checks = Counter()
        for body in amounts:
            amounts[body] /= total
            checks[body.actor] += amounts[body]
        require(checks == model[key], "lost distribution")
    require(data.keys() == model.keys(), "lost identity")
    return dict(data)


if __name__ == "__main__":
    if sys.argv[1] == "part":
        _, _, folder, i, n = sys.argv
        (Path(folder) / f"{i}.json").write_text(
            json.dumps(collect(todo()[int(i) :: int(n)])), encoding="utf8"
        )
    else:
        tables(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
