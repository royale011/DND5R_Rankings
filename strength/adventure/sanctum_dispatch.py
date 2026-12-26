"""A partly mobile party. Never infer an inventory or a later party from one arrival."""

import gzip
import json
import sys
from dataclasses import dataclass, replace
from pathlib import Path

from strength.adventure import sanctum_report as parent
from strength.adventure import sanctum_routes as route
from strength.adventure.chain_catalog import read, require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/sanctum-split-20261226"
PROGRAM = "adventure/sanctum_dispatch.mjs"
PINS = {
    673: "cfe65821db2bbd1e221a10dcb2b8d62e40d82851d6dfc8d2ee71f4a12e47f2c4",
    674: "5476dbf233b618e9bf7574f4443f041d3423a62bc3e0111a0d4c2d3d95da4e4e",
    1677: "ee08136924a7b1eab9f7b7803b48a4f33be5bc25ab3c87b2bc50f117881c01d5",
    1678: "9f28a501f1122bb027c571769299843fa7e51384a6ad7e961f332ede8b8398a8",
}
SOURCES = {"dust": 673, "potion": 1678}
DURATIONS = tuple(60 * (a + b) for a in range(1, 5) for b in range(1, 5))
POLICIES = ("pair", "solo", "dust", "potion", "dust-all", "dust-late", "dust-all-late")


def check():
    for i, pin in PINS.items():
        require(digest(read("items.json", f"/item/{i}")) == pin, "changed item")
    require(
        digest(read("spells/spells-xphb.json", "/spell/200"))
        == "cbc053545e4b8e50daaa74f66887601e5903594c39378a2a522e47f2d468bc43",
        "recheck spell",
    )
    require(
        read("items.json", "/item/1677/rarity") == "very rare"
        and read("items.json", "/item/1678/rarity") == "rare",
        "wrong catalogue",
    )
    parent.audit()
    return {
        "program": sha((HERE / Path(PROGRAM).name).read_bytes()),
        "python": sha(Path(__file__).read_bytes()),
        "prior": sha((parent.PUBLIC / "evidence.json").read_bytes()),
        "rankEligible": False,
    }


@dataclass(frozen=True)
class Supply:
    edition: str
    index: int
    holder: str
    chosen: bool
    consumption_allowed: bool
    unspent: bool

    def spend(self, member):
        row = read("items.json", f"/item/{self.index}")
        require(
            self.index in PINS
            and digest(row) == PINS[self.index]
            and row["rarity"] in ("rare", "uncommon")
            and self.edition == row["source"]
            and self.chosen is True
            and self.holder == member
            and self.consumption_allowed is True
            and self.unspent is True,
            "no valid issue",
        )
        return Supply(self.edition, self.index, self.holder, True, True, False)


def roster(people, policy):
    """Class, remaining slots, accessible equipment and need for care precede all travel rolls."""
    require(
        policy in POLICIES and len(people) == len({q["id"] for q in people}) == 4,
        "bad team",
    )
    live = [p for p in people if p["hp"] > 0]
    if not live or any(not p["hp"] and not (p["dead"] or p["stable"]) for p in people):
        return "unsafe"
    caretaker = any(p["stable"] for p in people)
    max_size = len(live) - caretaker
    if not max_size:
        return "need-carer"
    mage = next((p for p in live if p["id"] == "Wizard"), None)
    rank = 0

    def first(p):
        card = route.study.combat.cards()[p["id"]]
        return (p["id"] == "Rogue", card["perception"], card["stealth"], p["hp"])

    team = sorted(live, key=first, reverse=True)
    material = "spell" if policy in ("solo", "pair") else policy
    if policy.startswith("dust"):
        material = "dust"
    if material == "spell":
        if not mage:
            return "no-awake-mage"
        if policy == "pair" and max_size < 2:
            return "need-carer" if caretaker else "lack-partner"
        selected = sorted(
            [mage] + ([next(p for p in team if p != mage)] if policy == "pair" else []),
            key=first,
            reverse=True,
        )
        rank = next(
            (k for k, v in enumerate(mage["slots"], 1) if v and k > len(selected)), None
        )
        if rank is None:
            return "no-slot"
        item = None
    else:
        # This is a separate, prior-inventory condition, not a retroactive
        # issue from the cabinet at the sight of a future challenge.
        if policy.startswith("dust-all") and max_size < 4:
            return "incomplete"
        selected = (
            team
            if policy.startswith("dust-all")
            else team[: min(2, max_size) if material == "dust" else 1]
        )
        use = Supply(
            "DMG" if material == "dust" else "XDMG",
            SOURCES[material],
            people[1]["id"],
            True,
            True,
            True,
        )
        # The second seat deposited a single, authorized party dose before
        # the adventure. The cache is at the sanctum, not on a fallen body.
        issued = replace(use, holder=selected[0]["id"])
        item = dict(
            vars(issued.spend(selected[0]["id"])), assigned=use.holder, collect=6
        )
    left = [p["id"] for p in live if p not in selected]
    require(not caretaker or left, "abandoned patient")
    return (selected, left, material, rank, item)


def prepare(mode, key, start, policy):
    seed, _case, _plan, _sub, end = key
    crew = start["crew"]
    group = roster(crew, policy)
    if isinstance(group, str):
        return group
    team, left, material, rank, item = group
    # Election of an alert party member to remain by the stabilized wounded.
    # Allow extra time for smaller parties to move from the triage area.
    return {
        "key": digest([mode, key, start, policy]),
        "seed": seed,
        "mode": mode,
        "party": team,
        "withStaff": end == "departed-empty",
        "late": policy.endswith("-late"),
        "material": material,
        "payment": rank,
        "consumed": item,
        "at": start["seconds"]
        + 13
        + (48 if len(team) < 4 else 0)
        + (item["collect"] if item else 0),
        "remain": left,
    }


def child(root, prior):
    files = route.ed.opened(prior)
    route.ed.install(
        files,
        "adventure/continuity_field.mjs",
        [
            (
                "  assert.equal(team.length,4);",
                "  assert.ok([1,2,4].includes(team.length));",
            ),
            ("positions=e.group.slice()", "positions=e.group.slice(0,team.length)"),
            ("e.out+3-j)continue;", "e.out+team.length-1-j)continue;"),
            ("Math.min(e.out+3-j,", "Math.min(e.out+team.length-1-j,"),
            ("pending ||= at<e.out+3-j;", "pending ||= at<e.out+team.length-1-j;"),
            ("x>=e.out+3-i", "x>=e.out+team.length-1-i"),
            (
                "assert.equal(new Set(positions).size,4);",
                "assert.equal(new Set(positions).size,team.length);",
            ),
        ],
    )
    files[PROGRAM] = (HERE / Path(PROGRAM).name).read_bytes()
    return route.ed.seal(root, files)


def batches(trails):
    proof = json.loads((parent.PUBLIC / "evidence.json").read_bytes())
    require(
        proof["trails"] == json.loads((trails / "trail.json").read_bytes()),
        "different parent",
    )
    for mode, run in proof["trails"]["runs"].items():
        block = json.loads(gzip.decompress((trails / (mode + ".gz")).read_bytes()))
        require(digest(block) == run["records"], "changed inputs")
        yield (
            mode,
            run,
            [
                (k, b, "aid" if not t else t["stop"])
                for k, b, t in block
                if not t or t.get("stop") == "no-group-spell"
            ],
        )


def run(root, trails, out, n):
    require(
        not any(p.resolve().is_relative_to(ROOT.resolve()) for p in (root, out, trails))
        and 1 <= n <= 16,
        "external working directory",
    )
    out.mkdir()
    record = check()
    for mode, run, rows in batches(trails):
        program = child(root, root / run["program"])
        plans = [
            prepare(mode, k, b, policy) for k, b, reason in rows for policy in POLICIES
        ]
        requests = [q for q in plans if type(q) is dict]
        results = route.jobs([*route.NODE, str(program / PROGRAM)], requests, n, 24)
        verify_bundle(program, program.name)
        require(
            [a["key"] for a in results] == [q["key"] for q in requests],
            "unmatched traveler",
        )
        record[mode] = {
            "program": program.name,
            "rows": len(rows),
            "plans": digest(plans),
            "results": digest(results),
        }
        (out / (mode + ".gz")).write_bytes(gzip.compress(encode(results), mtime=0))
        print(mode, len(rows), len(results), flush=True)
    (out / "index.json").write_bytes(encode(record))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), int(sys.argv[4]))
