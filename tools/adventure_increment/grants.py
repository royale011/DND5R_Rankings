"""Trace a spell that a class list alone could not justify on the level-13 card."""

from pathlib import Path
from fractions import Fraction
import sys
from strength.adventure import inputs, feat_evidence, source_access, adept_cohorts
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from stage_opening import SUB
from rotate13 import schedule


def inspect(folder):
    cfg, bag, maps, cases = schedule(folder)
    proof = []
    for actor in SUB[1:]:
        v = inputs.produce(actor, 13)
        binding = feat_evidence.review(actor, 13)
        require(binding["input_sha256"] == source_access.stamp(v), "different card")
        lines = []
        for i, q in enumerate(v["profiles"]):
            [z] = q["alternatives"]
            [a] = [
                u
                for u in binding["options"]
                if u["family"] == i and u["alternative"] == 0
            ]
            require(source_access.stamp(z) == a["profile_sha256"], "source signature")
            candidates = [
                n
                for n, (card, share, _) in enumerate(bag[actor])
                if adept_cohorts.signature(card) == adept_cohorts.raw(z)
                and abs(Fraction(share, 10**12) - Fraction(str(q["weight"])))
                < Fraction(1, 10**9)
            ]
            option = {
                k: dict(
                    first=t["firstLevels"],
                    basis=t["basis"],
                    source=t["spellRef"]["sourceId"],
                )
                for k, t in a["accepted"].items()
                if t.get("basis") == "evocation-adept-always"
            }
            if z["evocation"]:
                require({"Fireball", "Wall of Force"} <= set(option), "no feat witness")
            require(candidates, "no payment history")
            lines.append(
                dict(
                    family=i,
                    weight=q["weight"],
                    choices=candidates,
                    source=a["profile_sha256"],
                    evocation=z["evocation"],
                    receipts=option,
                    unresolved=len(a["unresolved"]),
                )
            )
        proof.append(
            dict(
                actor=actor,
                source=digest(binding),
                status=binding["status"],
                profiles=lines,
            )
        )
        print(
            actor,
            binding["status"],
            [(x["choices"], x["evocation"], len(x["receipts"])) for x in lines],
            flush=True,
        )
    return dict(rankEligible=False, subjects=proof)


if __name__ == "__main__":
    Path(sys.argv[2]).write_bytes(encode(inspect(Path(sys.argv[1]))))
