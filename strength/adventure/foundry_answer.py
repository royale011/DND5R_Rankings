"""A refusal, an answered plea, and an attack do not grant the same action."""

import json
import sys
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure import foundry_reach as reach
from strength.adventure import foundry_release as peace
from strength.adventure import grid_policy as grid
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/hollow-answer-20261227"


@dataclass(frozen=True)
class Appeal:
    """The audience shares one history. A successful first combat
    check is progress, not a refusal and not yet a transformation."""

    attacks: bool
    accepted: int = 0
    failed: int | None = None
    shown: bool = False
    finished: bool = False

    def __post_init__(self):
        require(
            all(type(x) is bool for x in (self.attacks, self.shown, self.finished))
            and type(self.accepted) is int
            and 0 <= self.accepted <= 1 + int(self.attacks)
            and self.finished == (self.accepted == 1 + int(self.attacks))
            and (
                self.failed is None
                or (type(self.failed) is int and self.failed >= 0 and not self.finished)
            ),
            "invalid appeal",
        )

    def can(self, at, *, obtained=None, display=False):
        require(
            type(at) is int
            and at >= 0
            and type(display) is bool
            and (obtained is None or type(obtained) is int and obtained >= 0)
            and (self.failed is None or at >= self.failed),
            "appeal clock",
        )
        if self.finished or (display and (obtained is None or obtained > at)):
            return False
        # Only a documented, newly available appeal is examined here.
        # A holder cannot manufacture it by hiding an already available item.
        return (
            self.failed is None
            or at >= self.failed + 86400
            or (display and not self.shown and self.failed < obtained <= at)
        )

    def reply(self, at, passed, *, obtained=None, display=False):
        require(
            type(passed) is bool and self.can(at, obtained=obtained, display=display),
            "same request",
        )
        count = self.accepted + int(passed)
        return Appeal(
            self.attacks,
            count,
            None if passed else at,
            self.shown or display,
            count == 1 + int(self.attacks),
        )


def physical(who, seed, *, surge):
    """Already attacked, even though the party has not yet spoken.
    Use the observed post-attack window, not two free social rolls."""
    team = peace.group(who)
    roller = peace.Stream(seed)
    ids = (who, "Rogue", "Wizard", "Druid")
    # Same seat and dice identities as in the opening. Test a complete
    # turn cycle after the observed wind on the south platform.
    slot = {
        who: "Fighter",
        "Rogue": "Rogue",
        "Wizard": "Wizard",
        "Druid": "Druid",
        "Fiend": "Fiend",
    }
    ability = {
        k: int(p)
        for k, p in zip(
            (*ids, "Fiend"), (4 if who == "Fighter" else 2, 4, 3, 2, 3), strict=True
        )
    }
    order = sorted(
        ability,
        key=lambda k: (
            -ability[k] - roller.number("start/" + slot[k], 20),
            roller.number("tie/" + slot[k], 2**32),
        ),
    )
    cut = order.index("Fiend")
    play = order[cut + 1 :] + order[:cut]
    stats = peace.duel.verified()
    damage = roller.dice("ledge/1/chill", 4, 12)
    missed = set()
    sick = set()
    for p in (who, "Rogue"):
        hp = stats[p]["hp"] if p != "Ref" else peace.duel.reserve_card()["hp"]
        modifier = (
            stats[p]["con"] if p != "Ref" else peace.duel.reserve_card()["save"][2]
        )
        if roller.number("ledge/1/save/" + slot[p], 20) + modifier < 13:
            sick.add(p)
            if damage >= hp:
                missed.add(p)
    # Separate conditional window: a second speaker can continue the
    # module's explicit progress. A refusal closes the same plea for all.
    state = Appeal(True)
    actions = wind = spent = 0
    before = False
    for p in play:
        if p == "Druid":
            before = state.finished
        if p in missed or not state.can(0):
            continue
        # This control allocates one action per available speaker, excluding
        # the Druid's action reserved for aid or a new familiar.
        if p == "Druid":
            continue
        for turn in range(1 + int(p == "Fighter" and surge)):
            if not state.can(0):
                break
            if turn:
                spent += 1
            actions += 1
            tag = f"afterWind/{p}/{turn}"
            die = roller.number(tag + "/roll", 20)
            if p not in sick:
                die = max(die, roller.number(tag + "/locket", 20))
            total = die + team[ids.index(p)][0][0][2]
            if (
                total < 14
                and p == "Fighter"
                and total + roller.number(tag + "/wind", 10) >= 14
            ):
                total = 14
                wind += 1
            state = state.reply(0, total >= 14, obtained=0, display=True)
    require(
        actions <= 2 and wind <= actions and spent <= int(surge and who == "Fighter"),
        "too many actions",
    )
    return {
        "down": len(missed),
        "poison": len(sick),
        "actions": actions,
        "surge": spent,
        "wind": wind,
        "one": int(state.accepted == 1),
        "calm": int(state.finished),
        "early": int(before),
        "open": int(not state.finished),
    }


def reactions():
    # These are intervention opportunities, not complete encounters. The
    # common wind is a conditional starting event, not a surprise round.
    info = grid.choose(
        {m: {"south": peace.home.fight.SQUARES} for m in grid.MODES},
        peace.home.fight.layout,
    )
    tallies = {}
    for who, surge in product(peace.PARTIES, (False, True)):
        for i, seed in enumerate(peace.duel.SEEDS):
            out = physical(who, seed, surge=surge)
            for b in (i // 512, 2):
                t = tallies.setdefault((who, surge, b), Counter())
                t.update(out)
                t["n"] += 1
    return info, [
        dict(who=who, allowSurge=s, batch=b, **t, rankEligible=False)
        for (who, s, b), t in sorted(tallies.items())
    ]


def calm_table():
    prior = data(peace.PUBLIC / "results.csv")
    index = {(s["who"], s["mode"], int(s["batch"]), s["case"]): s for s in prior}
    rows = []
    for who, m, b in product(peace.PARTIES, grid.MODES, (0, 1, 2)):
        n = 1024 if b == 2 else 512
        first = index[who, m, b, "pocket"]
        late = index[who, m, b, "show"]
        not_yet = F(first["withoutWindow"]) / n
        require(not_yet == 1 - sum(peace.speech(who, "pocket")[1:]), "lost opening")
        for plan, at in (("repeat", None), ("held", 0), ("late", 12)):
            # Original failure consumes time but no Wind. No intervening
            # attacks, displacement or expiry in this explicit control.
            gate = Appeal(False).reply(6, False, obtained=0 if plan == "held" else None)
            again = gate.can(18, obtained=at, display=at is not None)
            require(again == (plan == "late"), "invented offer")
            added = not_yet if again else F()
            total = {
                k: (F(first[k]) + added * F(late[k])) / n
                for k in ("expected", "confirmed", "expectedWind", "expectedDeaths")
            }
            require(total["confirmed"] <= total["expected"] <= 1, "extra mass")
            rows.append(
                dict(
                    who=who,
                    mode=m,
                    batch=b,
                    plan=plan,
                    n=n,
                    second=added,
                    **total,
                    open=1 - total["confirmed"],
                    rankEligible=False,
                )
            )
    return rows


def build(out=None):
    info, hot = reactions()
    old = json.loads((peace.PUBLIC / "evidence.json").read_bytes())
    require(
        old["program"] == sha(Path(peace.__file__).read_bytes())
        and old["tables"][1][2] == sha((peace.PUBLIC / "results.csv").read_bytes()),
        "opening changed",
    )
    probe = read("class/class-fighter.json", "/classFeature/26")
    require(
        probe["name"] == "Action Surge" and probe["source"] == "XPHB", "different move"
    )
    meta = {
        "code": sha(Path(__file__).read_bytes()),
        "prior": digest(old),
        "action": digest(probe),
        "restriction": digest(read("actions.json", "/action/27")),
        "chapter": digest(read(*reach.CHAPTER.split("#"))),
        "geometry": info,
        "rankEligible": False,
    }
    items = {"new": calm_table(), "turns": hot}
    if out is None:
        saved = json.loads((PUBLIC / "evidence.json").read_bytes())
        pieces = saved.pop("tables")
        require(saved == meta, "changed request")
        for (k, t), (file, n, h) in zip(items.items(), pieces, strict=True):
            require(
                file == k + ".csv"
                and n == len(t)
                and sha((PUBLIC / file).read_bytes()) == h
                and data(PUBLIC / file)
                == [{p: str(q) for p, q in v.items()} for v in t],
                "new branch",
            )
    else:
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
            "outside",
        )
        out.mkdir()
        meta["tables"] = [save(out, k, t) for k, t in items.items()]
        (out / "evidence.json").write_bytes(encode(meta))
        print(meta["tables"])


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
