"""Independent turn/charge checks and negative tests on the actual new receipts."""

from collections import Counter
from copy import deepcopy

from bell_check import check, verify_bundle
from episode_negatives import reject
from episode_pairs import data, digest, encode, require, root, rows


def held(z):
    b = z["window"]
    e = b.get("window")
    if not e:
        return
    actors = b["order"]
    cast = next(r for r in b["spells"] if r[3] == "Power Word Stun")
    require(
        cast[0] + b["start"] == e["at"]
        and cast[1] == e["id"]
        and cast[4] == e["via"]
        and cast[2] == "Neverember",
        "unowned immobilization",
    )
    first = b["start"] + 6 * (e["rd"] - 1)
    require(e["at"] == first + actors.index(e["id"]), "not the caster's turn")

    def next_time(member):
        value = first + actors.index(member)
        return value if value > e["at"] else value + 6

    require(
        e["touch"] != e["id"]
        and e["payer"] != e["id"]
        and e["contactAt"] == next_time(e["touch"])
        and e["payAt"] == next_time(e["payer"])
        and e["deadline"] == next_time("Neverember"),
        "extra turn",
    )
    require(
        all(
            r[2] > 0 and not r[3] for r in b["last"] if r[0] in (e["touch"], e["payer"])
        ),
        "downed payer",
    )


def verify():
    addr = data("check-h/made.json")["chapter"]
    verify_bundle(root / "check-h" / addr, addr)
    bank = data("check-h/" + addr + "/packet.json")
    cards = data("permissions.json")["cards"]
    opening = data("bell/cases.json")
    seen = Counter()
    example = {}
    for j in range(144):
        for z in rows("chapter-self", j):
            held(z)
            b = z["window"]
            if b.get("window"):
                kind = "single" if b["window"].get("single") else "two"
                seen[kind] += 1
                example.setdefault(kind, (j, z))
            for r in b["turns"]:
                if r[2] == "recovery-cast":
                    seen[r[1]] += 1
                    example.setdefault(r[1], (j, z))
            if any(r[2] == "smite" for r in b["turns"]) and any(
                r[2] == "recovery-cast" and r[1] == "Paladin" for r in b["turns"]
            ):
                example.setdefault("both", (j, z))
            if any(
                e["kind"] == "personal-short-rest" and e["choices"] for e in z["seen"]
            ):
                example.setdefault("rest", (j, z))

    def mutate(kind, modify):
        j, z = example[kind]

        def inspect(case):
            held(case)
            check(case, opening[j], "chapter", cards, bank, later=True)

        inspect(z)
        copy = deepcopy(z)
        modify(copy)
        require(copy != z, "no mutation")
        reject(lambda: inspect(copy), kind)

    def rest(z):
        return next(
            e for e in z["seen"] if e["kind"] == "personal-short-rest" and e["choices"]
        )

    def credit(z):
        return next(r for r in z["window"]["turns"] if r[2] == "recovery-cast")

    mutate("single", lambda z: z["window"]["window"].update(deadline=999999))
    mutate("single", lambda z: z["window"]["window"].update(single=False))
    mutate("two", lambda z: z["window"]["window"].update(single=True))
    mutate(
        "single",
        lambda z: z["window"]["window"].update(payer=z["window"]["window"]["id"]),
    )
    mutate("rest", lambda z: rest(z)["choices"].__setitem__(0, 0))
    mutate("rest", lambda z: rest(z).update(at=rest(z)["at"] - 3600))
    mutate("rest", lambda z: z["final"][rest(z)["id"]].update(hd=20))
    mutate("Paladin", lambda z: credit(z).__setitem__(4, 0))
    mutate("Wizard", lambda z: credit(z).__setitem__(5, 71))
    mutate(
        "both",
        lambda z: next(e for e in z["window"]["turns"] if e[2] == "smite")[
            6
        ].__setitem__(0, 0),
    )
    out = dict(
        charges=seen,
        samples={k: [j, digest(z)] for k, (j, z) in example.items()},
        rejected=10,
        rankEligible=False,
    )
    print(out)
    (root / "recovery-proof.json").write_bytes(encode(out))


if __name__ == "__main__":
    verify()
