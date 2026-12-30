"""Limited 1A policy. Contact plans promise close travel, not success on an unseen map."""

from dataclasses import replace

from strength.adventure import convoy_policy as baseline
from strength.adventure import junction_audit
from strength.adventure.chain_catalog import require


def junction(view, close):
    answer = junction_audit.independently(view, "unknown", "regular")
    if not close or any(row["word"] for row in view["members"]):
        return answer
    if all(row["support"] is None for row in view["members"]):
        return answer
    if view["phase"] == "road":
        return "short"
    return (
        "pursue"
        if all(row["hp"] * 2 > row["max"] for row in view["members"])
        else "regroup"
    )


def planning(view, sheet, close):
    crew = baseline.brief(view, sheet)
    if not close or baseline.candidates(crew, "regular"):
        return crew
    # Keep the original preference for ranged support. Only open a
    # close-formation option if there is no such eligible split.
    touch = {v["id"] for v in view["members"] if v["support"]}
    return replace(
        crew,
        people=tuple(replace(p, heal=p.heal or p.name in touch) for p in crew.people),
    )


def verify(origin, after):
    """Check the candidate, current balance and original owner before dispatch."""
    import json

    from check_contact import verify_caster

    people = {r[0]: r for r in origin["after"]}
    for entry in after:
        row = entry["members"]
        require(
            len(row) == 4 and {m["id"] for m in row} == set(people), "missing traveler"
        )
        for m in row:
            kind = m["support"]
            if not kind:
                continue
            actor = m["id"]
            claim, amount, proof = kind
            if claim == "Lay on Hands":
                require(
                    origin["picks"][int(actor[-1])].split(":", 1)[0] == "Paladin"
                    and people[actor][8] == amount > 0
                    and proof == actor,
                    "absent pool",
                )
            else:
                require(
                    claim == "Cure Wounds" and amount == 1 and m["slots"][0] >= 1,
                    "absent slot",
                )
                grant = verify_caster(origin, actor, claim, proof, "main")
                require(
                    json.loads(json.loads(proof)[-1])[-1] == claim
                    and grant["profile"]["level"] == 1,
                    "wrong spell identity",
                )
