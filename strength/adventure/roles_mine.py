"""Gold for Fools and Princes, L7. Conditional on the actual evidence and a single prior briefing."""

import json
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache

from .chain_catalog import require
from .field_challenges import probability
from .goldwarren_inquiry import Brief, Window, decide
from .inquiry_cards import admitted, join
from .inquiry_report import PINS
from .landro_return import Stream, weights
from .roles_trials import HOLD, independent
from .social_actions import PRESS, Visit, assign, first_contact
from .social_evidence import paths


@lru_cache(None)
def backed(check, edge, die):
    # The die belongs to the speaker. It is only rolled on an actual failure.
    require(die in (0, 6, 8), "wrong Bard level")
    if not die:
        return probability(check._replace(advantage=edge), 14)
    value = F()
    for n in range(1, 21):
        remaining = max(0, 14 - check.modifier - max(n, check.floor))
        success = die if remaining == 0 else max(0, die + 1 - remaining)
        value += F(success * (2 * n - 1 if edge else 1), die * (400 if edge else 20))
    return value


def speaker(people, grants):
    # Preserve the ordinary speaker if a second plan offers the same expectation.
    first = assign(people, PRESS)

    def score(i, k, support):
        skill = people[i][k]
        return 40 * skill.modifier + skill.floor * (skill.floor - 1) + (20 * (support + 1) if support else 0)

    choices = [(score(*first, 0), *first, 0)]
    for j, die in enumerate(grants):
        if not die:
            continue
        for i in range(4):
            if i != j:
                for k in PRESS:
                    choices.append((score(i, k, die), i, k, die))
    return max(choices, key=lambda c: c[0])[1:]


@lru_cache(4096)
def accepted(two, spoke, support, answer):
    brief = Brief(True, True, two, spoke, True, True)
    return decide(brief, Window(), None, None, simbon=support, refuted=answer).held


@lru_cache(65536)
def inquiry(people, grants, public, two):
    # Start at the two actual conversations, not before the mine rescue.
    support = first_contact(people, Visit(public_duty=public))
    i, k, d = speaker(people, grants)
    j, alt = assign(people, PRESS)
    reply = probability(people[j][alt], 12)
    total = Counter()
    total["supported"] = support
    total["given"] = int(bool(d))
    total["otherSpeaker"] = int((i, k) != (j, alt))
    for help_, a in paths(support):
        first = people[i][k]
        raw = backed(first, help_, 0)
        revised = backed(first, help_, d)
        total["rolled"] += a * (1 - raw) * bool(d)
        total["savedRoll"] += a * (revised - raw)
        total["admit"] += a * revised
        for spoke, b in paths(revised):
            for answer, c in paths(reply if not help_ else F(1)):
                held = accepted(two, spoke, help_, answer)
                total["order"] += a * b * c * held
                total["only"] += a * b * c * (spoke and not held)
                total["both"] += a * b * c * (spoke and held)
                total["independent"] += a * b * c * (not spoke and held)
    require(
        total["order"] == total["both"] + total["independent"]
        and total["admit"] == total["both"] + total["only"],
        "duplicated confession",
    )
    return total


def choices(root, body):
    pins = json.loads(PINS.read_bytes())
    actual = join(root, body, pins["bodies"])
    careers = admitted()
    forms = {}
    for row in json.loads((root / "openings.json").read_bytes()):
        if row["level"] != 7:
            continue
        k = row["key"], row["role"], row["variant"]
        lv = (
            careers[k[0], k[2]].classes[:7].count("Bard")
            if k[1] == "build"
            else 7 * int(row["cls"] == "Bard")
        )
        require(forms.setdefault(k, lv) == lv, "changing Bard level")
    sheets = {k[:3]: weights(x) for k, x in actual.items() if k[-1] == 7}
    require(sheets.keys() == forms.keys(), "missing seventh level characters")
    return sheets, {k: (8 if lv >= 5 else 6 if lv else 0) for k, lv in forms.items()}


SCENES = {
    "duty": (True, False, True),
    "plain": (False, False, True),
    "papers": (True, True, True),
    "spent": (True, False, False),
    "plainSpent": (False, False, False),
    "papersSpent": (True, True, False),
}
COLUMNS = (
    "supported",
    "given",
    "otherSpeaker",
    "rolled",
    "savedRoll",
    "admit",
    "order",
    "only",
    "both",
    "independent",
)


def run(root, body):
    sheets, dice = choices(root, body)
    # Equal skill sheets with the same permission are identical in this conversation.
    groups = {}
    for k, v in sheets.items():
        data = tuple((q.actor, m) for q, m in v)
        groups.setdefault((data, dice[k]), []).append(k)
    trials = {}
    for seed, order, trio in independent():
        stream = Stream(seed)
        j = order.index(0)
        party = [
            stream.hand(sheets[trio[n - 1], "base", ""], i).actor if n else None for i, n in enumerate(order)
        ]
        dice_left = [dice[trio[n - 1], "base", ""] if n else 0 for n in order]
        for (hands, die), keys in groups.items():
            party[j] = stream.hand(hands, j)
            dice_left[j] = die
            for tag, (duty, two, grant) in SCENES.items():
                receipt = inquiry(tuple(party), tuple(dice_left) if grant else (0,) * 4, duty, two)
                cell = trials.setdefault((keys[0], tag, seed // 10000), Counter())
                cell.update(receipt)
                cell["n"] += 1
    for keys in groups.values():
        for k in keys:
            for tag in SCENES:
                for b in HOLD:
                    cell = trials[keys[0], tag, b]
                    require(cell["n"] == 286, "missing conversations")
                    yield [k, tag, b, [str(cell[x]) for x in COLUMNS]]


if __name__ == "__main__":
    import sys
    from pathlib import Path

    from strength.storage import ROOT

    hands, body, out = map(Path, sys.argv[1:])
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external file needed")
    with out.open("x", encoding="utf8") as fp:
        json.dump(list(run(hands, body)), fp, ensure_ascii=False, separators=(",", ":"))
