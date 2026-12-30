"""What changed when first aid was offered? Count the same 572 departures on both routes."""

import sys
from collections import Counter, defaultdict
from pathlib import Path

from road_care_check import pack
from west_check import read

from strength.adventure.chain_catalog import require
from strength.adventure.grid_policy import MODES
from strength.adventure.validation import digest, encode


def safe(v):
    require(
        not v["eligible"] and not v["quarantined"] and v["primary"] == "square",
        "incompatible grid",
    )
    return v


def view(z):
    fight = z.get("phase", {}).get("fight", {})
    high = z.get("high", {})
    r = z.get("home", {})
    return tuple(
        map(
            int,
            (
                "battle" in z["west"],
                bool(fight),
                fight.get("reason") == "parley",
                "action" in z.get("water", {}),
                "action" in high,
                "home" in z,
                "released" in r,
                r.get("reason") == "escorted",
                r.get("reason") == "escorted" and not r["casualties"],
            ),
        )
    )


def compare(root):
    policy = ("historical", "next")
    before, after = (root / name for name in ("west-old", "west-next"))
    contact = safe(read(root / "aid-arrival.json"))
    early = safe(read(root / "road-care-next.json"))
    legs = [safe(read(p / "proof.json")) for p in (before, after)]
    for i, source in enumerate((before, after)):
        require(legs[i]["policy"] == policy[i], "wrong order")
        for side in ("ranged", "close"):
            doc = read(source / side / "manifest.json")
            require(
                doc["first"] == 0
                and doc["last"] == 572
                and doc["proof"] == legs[i]["receipts"][side]
                and doc["source"] == legs[i]["source"]
                and doc["scenario"] == policy[i]
                and doc["side"] == side,
                "fragment",
            )
    require(
        contact["anchors"]["historical"][0] == early["old"]
        and contact["anchors"]["next"][0] == early["observed"],
        "mixed treatment",
    )
    bookend = {tuple(k[:-1]): Counter(k[-1]) for k in contact["summaries"]}
    require(len(bookend) == len(contact["summaries"]) == 96, "unpaired prelude")
    screens = (
        "onSlope",
        "inside",
        "parley",
        "water",
        "upperFight",
        "clearedChief",
        "released",
        "delivered",
        "living",
    )
    summary = {}
    for i, proof in enumerate(legs):
        for style, book, mode, role, rep, z in proof["summaries"]:
            x = bookend[style, policy[i], mode, book, role, rep]
            t = Counter(z)
            require(
                t["starts"] == x["starts"]
                and all(t[key] == x[key] for key in ("signed", "first", "split"))
                and t["firstHeld"] == x["endpoint-post-held"]
                and t["atPost"] == x["engaged"]
                and t["robbery"] == x["robbed"],
                "unlinked journey",
            )
            require(
                t["starts"] == (572 if rep == "all" else 286)
                and sum(v for k, v in t.items() if k.startswith("end-")) == t["starts"],
                "missing outcome",
            )
            summary[i, style, book, mode, role, rep] = t
    records = defaultdict(Counter)
    witnesses = {}
    for style in ("ranged", "close"):
        signatures = [[], []]
        for j in range(572):
            a, b = pack(before, style, j), pack(after, style, j)
            require(len(a) == len(b) == 8, "missing subject")
            for receipt, g in zip(signatures, (a, b), strict=True):
                receipt.append([j, digest(g)])
            for q, v in zip(a, b, strict=True):
                key = q["west"]["key"]
                require(
                    key[:6] == v["west"]["key"][:6] and key[0] == j, "missing companion"
                )
                _, i, _, role, mode, book, _ = key
                x, y = view(q), view(v)
                for k, old, new in zip(screens, x, y, strict=True):
                    for rep in ("all", 1 + j // 286):
                        records[style, book, mode, role, k, rep][
                            str(old) + str(new)
                        ] += 1
                if (
                    x[-2] != y[-2]
                    and style == "ranged"
                    and book == "XMM"
                    and mode == "square"
                ):
                    witnesses.setdefault((role, str(x[-2]) + str(y[-2])), [j, i])
        require(
            all(
                digest(v) == p["receipts"][style]
                for v, p in zip(signatures, legs, strict=True)
            ),
            "outcome drift",
        )
    for (*key, k, wave), z in records.items():
        require(
            key[2] in MODES
            and z["10"] + z["11"] == summary[0, *key, wave][k]
            and z["01"] + z["11"] == summary[1, *key, wave][k]
            and sum(z.values()) == summary[0, *key, wave]["starts"],
            "unpaired comparison",
        )
        if (
            key[:3] == ["ranged", "XMM", "square"]
            and wave == "all"
            and k in ("water", "delivered", "living")
        ):
            print(key, k, z)
    out = dict(
        eligible=False,
        policies=policy,
        verified=[digest(x) for x in legs],
        early=digest(early),
        approach=digest(contact),
        changes=[[*k, v] for k, v in records.items()],
        examples=[[*k, v] for k, v in witnesses.items()],
    )
    with (root / "care-delivery.json").open("xb") as f:
        f.write(encode(out))
    print(digest(out))


if __name__ == "__main__":
    compare(Path(sys.argv[1]))
