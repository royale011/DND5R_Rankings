"""3A only. Compare two plans after the observed camp decision, before taking a step."""

import sys
from copy import deepcopy
from pathlib import Path

import batch
import play

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode


def after_order(left, right, opening, pool, mode):
    # The second argument is the *request*, never the other party's outcome.
    if mode != "team" or not pool or not opening:
        return None
    if (
        left["plan"] != "posts"
        or right["plan"] != "rotate"
        or left["q"]["map"] != "posts"
    ):
        return None
    x = deepcopy(left)
    x["plan"] = x["q"]["map"] = "rotate"
    if x != right:
        return None
    kind, at, knowledge, choices = opening
    if (
        kind != "cover-two-roads"
        or at != 3630
        or knowledge != {"knows": True, "who": ["warlock", "rogue"], "pool": pool}
        or set(choices.values()) != {"posts"}
    ):
        return None
    return [
        kind,
        at,
        knowledge,
        {"parent": "rotate", "fixed": "rotate", "orders": "posts", "team": "posts"},
    ]


def own_plan(episode, question, first):
    # The native steps, terminal result, inventory, actions and expenditure
    # remain untouched. Reconstruct only the new question and plan notes.
    person = episode["journal"]
    tests = [first, *person["tests"][1:]]
    changes = {}
    for k in ("parent", "fixed", "orders", "team"):
        for i, (_, _, _, entries) in enumerate(tests):
            if entries[k] != entries[person["mode"]]:
                changes[k] = i
                break
    return {
        **episode,
        "q": question,
        "record": {**episode["record"], "spec": question},
        "journal": {**person, "tests": tests, "first": changes},
    }


def run(f, root, program):
    from schedule import PROGRAM

    requests = play.read(f / "catalog.json")
    # Require the exact controller revision. It consults the proposed plan
    # once at camp and uses only the actual decision from then on.
    data = play.read(program / "setup.json")
    require(digest(data) == PROGRAM, "other controller")
    start = range(500, 516)
    bound = {}
    for i in start:
        first = requests[i]
        last = requests[i + 56]
        require(first["unit"] == last["unit"], "different clocks or scene")
        for card in batch.hands("3A", i):
            episode = play.data(batch.file(root / "road", i, card))
            value = episode["value"]
            journal = value["journal"]
            require(
                first["request"] == value["q"]
                and value["record"]["spec"] == value["q"],
                "wrong original offer",
            )
            proposal = after_order(
                value["q"],
                last["request"],
                journal["tests"][0] if journal["tests"] else None,
                journal["initial"],
                journal["mode"],
            )
            if not proposal:
                continue
            projected = own_plan(value, last["request"], proposal)
            bound[i, card] = digest(
                [
                    projected,
                    episode["identity"],
                    episode["labels"],
                    proposal[-1]["team"],
                ]
            )
    checks = []
    for (i, card), evidence in sorted(bound.items()):
        target = play.data(batch.file(root / "road", i + 56, card))
        require(
            evidence
            == digest(
                [
                    target["value"],
                    target["identity"],
                    target["labels"],
                    target["policy"],
                ]
            ),
            ("later difference", i, card),
        )
        checks.append([i, card, evidence])
    print("matched", len(checks), flush=True)
    (root / "meeting.json").write_bytes(
        encode({"cases": checks, "rankEligible": False})
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
