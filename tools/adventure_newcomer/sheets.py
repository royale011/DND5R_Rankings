"""Recreate a simulated first insertion. No read of the subject's scores."""

import sys
from pathlib import Path
from time import perf_counter_ns as tick
from unittest.mock import patch
from itertools import product

SUB = "Fighter/Champion/XPHB"
BASE = "Fighter"


def block_prior():
    def audit(event, args):
        if event != "open" or not isinstance(args[0], str):
            return
        name = args[0].replace(chr(92), "/")
        if (
            "/Rankings/" in name
            or any(
                k in name
                for k in (
                    "score-basis",
                    "design-edits",
                    "damage-tiers",
                    "damage-class-tiers",
                    "function-l0",
                    "function-l1",
                    "function-current",
                )
            )
            or name.endswith((".xz", ".json.gz"))
            and "adventure" in name
        ):
            raise ValueError("not a source or pre-registered input: " + name)

    sys.addaudithook(audit)


def rebuild(dest):
    from strength.adventure import (
        inputs,
        source_access,
        party_expansion as expansion,
        social_roster as roster,
    )
    from strength.adventure import (
        inquiry_cards,
        tier_three_cards,
        chapter_hands,
        militia_hands,
        trail_cards,
        station_cards,
        fort_cards,
        relay_hands,
    )
    from strength.adventure.validation import encode, digest
    from strength.adventure.chain_catalog import require
    from strength.resources.cold_cards import options

    dest.mkdir()
    stages = {}
    cards = []

    def write(name, data):
        p = dest / (name + ".json")
        with p.open("xb") as f:
            f.write(encode(data))

    begin = tick()
    for lv in range(1, 21):
        person = BASE if lv < 3 else SUB
        q = inputs.produce(person, lv)
        if lv > 2:
            sel, refs = expansion._selection(
                person + f":{lv}:0:0:0:0", q, source_access.build(person, lv)
            )
            features = [v["ref"]["name"] for v in sel["subclass"]["features"]]
            require(
                len(features) == 3 + sum(lv >= k for k in (7, 10, 15, 18)),
                "changed levels",
            )
            for ref in refs:
                expansion.party.read_ref(ref)
        else:
            features = []
        cards.append([lv, digest(q), features])
    stages["ancestry"] = tick() - begin
    write("active", cards)
    print("ancestry", len(cards), stages, flush=True)
    samples = []
    start = tick()
    for key in (SUB, BASE, "Ref"):
        for lv in range(3, 21):
            for w, s in product(range(4), repeat=2):
                q = inputs.produce(key, lv, window=w, stock=s)
                opts = q["profiles"]
                require(
                    abs(sum(p["weight"] for p in opts) - 1) < 1e-9
                    and all(p["alternatives"] for p in opts),
                    "weights",
                )
                samples.append(
                    [
                        key,
                        lv,
                        w,
                        s,
                        digest(q),
                        digest(opts),
                        [len(v["alternatives"]) for v in opts],
                    ]
                )
                if lv == 13 and w == s == 0:
                    write(
                        "profile-" + key.split("/")[0] + ("-new" if key == SUB else ""),
                        opts,
                    )
    write("profiles", samples)
    stages["profiles"] = tick() - start
    print("profiles", len(samples), stages, flush=True)
    start = tick()
    cls = roster.roster()[SUB]
    entries = [(SUB, cls[0], lv) for lv in (7, 13)]
    base = roster.export(entries)
    write("openings", base)
    maps = {"body": inquiry_cards.collect(entries)}
    with inputs.full_vocabulary() as m:
        prep = m[2]
        try:
            with patch.dict(prep.inputs.SKILLS, roster.EXTRA):
                for _, (profile,) in options(SUB, 13, 0, 0):
                    uid = digest(profile)
                    for key, fn in (
                        ("casts", tier_three_cards.direct),
                        ("party", chapter_hands.port),
                        ("prices", militia_hands.ordinary),
                        ("stock", trail_cards.stock),
                        ("controls", station_cards.stock),
                        ("arms", fort_cards.ordinary),
                        ("health", relay_hands.wellness),
                    ):
                        maps.setdefault(key, {})[uid] = fn(profile)
        finally:
            prep.normal.cache_clear()
    for key, items in maps.items():
        require(
            set(items)
            == {r["source"] for r in base if r["level"] == 13 or key == "body"},
            "card records",
        )
        write(key, items)
    stages["road"] = tick() - start
    write("times", stages)
    print("built", len(base), stages, flush=True)


if __name__ == "__main__":
    block_prior()
    rebuild(Path(sys.argv[1]))
