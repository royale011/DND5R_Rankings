"""Scope of an address collision. Only correct records may feed downstream actions."""

from collections import Counter, defaultdict

from west_check import digest, encode, home, packet, require, roll


def verify_pair(old, new):
    require(
        old["key"] == new["key"] and old["stop"] == new["stop"], "different arrival"
    )
    if "battle" not in old:
        require(old == new, "irrelevant change")
        return Counter(skipped=1)
    a, b = old["battle"], new["battle"]
    result = Counter(attempts=1)
    before = {}
    hits = []
    for idx, x in enumerate(a["draws"]):
        key = tuple(x[:5])
        if key in before:
            p, raw = before[key]
            require(
                key[2] == "rubble"
                and raw[-2] == 6
                and x[-2] == 20
                and key[1] == key[3]
                and p < idx
                and roll(a["seed"], 6, *["west-lane", *key]) == raw[-1]
                and roll(a["seed"], 20, "west-lane", *key) == x[-1],
                "other collision",
            )
            require((x[-1] - raw[-1]) % 2 == 0, "unexpected rejection sampling")
            hits.append((key, idx, p))
        else:
            before[key] = idx, x
    if not hits:
        require(old == new and not a["disrupted"], "unrelated change")
        return result
    require(
        len(hits) == 1
        and a["disrupted"] == b["disrupted"]
        and a["seed"] == b["seed"]
        and a["prior"] == b["prior"],
        "invalid update",
    )
    require(len({tuple(x[:5]) for x in b["draws"]}) == len(b["draws"]), "unfixed draw")
    cut = next(i for i, x in enumerate(a["draws"]) if x[-2] == 20 and x[2] == "rubble")
    require(
        a["draws"][:cut] == b["draws"][:cut] and b["draws"][cut][2] == "rubble-save",
        "changed prefix",
    )
    decisive = next(i for i, v in enumerate(a["moves"]) if v[3] == "collapse")
    require(
        a["moves"][: decisive + 1] == b["moves"][: decisive + 1], "premature effect"
    )

    def collect(info, method):
        return {v[5]: v[6:] for v in info["moves"] if v[3] == "save" and v[4] == method}

    first = collect(a, "rubble")
    second = collect(b, "rubble-save")
    # An unconscious target is exposed but cannot roll a Dexterity save.
    # Check the actual recipient and full damage separately.
    exposed = set(a["moves"][decisive][-1])
    require(
        first.keys() == second.keys()
        and set(first) <= exposed
        and a["moves"][decisive][4] in first,
        "changed exposed set",
    )
    for record, throws in ((a, first), (b, second)):
        injuries = {e[5]: e for e in record["moves"] if e[3:5] == ["injury", "rubble"]}
        require(set(injuries) == exposed, "missing fallen target")
        for name, event in injuries.items():
            require(
                (event[6] > 0) == (name in throws), "unconscious creature made a save"
            )
            raw = a["moves"][decisive][5]
            require(
                event[8] == (raw // 2 if name in throws and throws[name][-1] else raw),
                "wrong rock damage",
            )
    result["automatic"] = len(exposed) - len(first)
    require(
        all(
            1 <= v[0] <= 20 and (v[0] + v[1] + v[2] >= v[3]) == v[4]
            for table in (first, second)
            for v in table.values()
        ),
        "save result",
    )

    trigger = a["moves"][decisive][4]
    result["collision"] = 1
    result["subjects"] = len(first)
    result["changedSave"] = sum(first[k][-1] != second[k][-1] for k in first)
    result["otherSaved"] = int(first[trigger][-1] != second[trigger][-1])
    result["priorOnly"] = int(a["key"] == "upper" and b["key"] != "upper")
    result["correctedOnly"] = int(a["key"] != "upper" and b["key"] == "upper")
    result["deathsChanged"] = int(a["fallen"] != b["fallen"])
    result["outcomeChanged"] = int(a["key"] != b["key"])
    return result


def run():
    tests = defaultdict(Counter)
    count = 0
    seen = set()
    samples = {}
    for old, new in (("immediate", "no-stop"), ("protected", "stopover")):
        for mode in ("ranged", "close"):
            for j in range(572):
                for a, b in zip(
                    packet(home, old, mode, j), packet(home, new, mode, j), strict=True
                ):
                    effect = verify_pair(a, b)
                    _, i, seed, role, grid, book, _ = b["key"]
                    tests[new, mode, book, grid, role].update(effect)
                    if effect["collision"]:
                        seen.add(j)
                    if effect["outcomeChanged"] and new not in samples:
                        samples[new] = [mode, j, i, digest(a), digest(b)]
                    count += 1
    require(count == 18304, "uneven conditions")
    score = dict(
        eligible=False,
        affectedOpenings=len(seen),
        rows=[[*key, c] for key, c in tests.items()],
        witness=samples,
    )
    total = sum(tests.values(), Counter())
    print(count, len(seen), total)
    (home / "rejected-tosses.json").write_bytes(encode(score))


if __name__ == "__main__":
    run()
