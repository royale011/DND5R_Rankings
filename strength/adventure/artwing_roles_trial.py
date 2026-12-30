"""A guide is chosen before the shift, never after seeing an unfavourable guest roll."""

from . import artwing_batch as batch
from . import artwing_edition as source
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest


def build(folder, label):
    files = opened(source.build(folder, label))
    change(
        files,
        "museum.mjs",
        [
            (
                "const maySpeak=id=>!!galaChallenge",
                "const maySpeak=id=>(!rr.singleGuest||id===traveler)&&!!galaChallenge",
            )
        ],
    )
    return seal(folder / "museum-code", files)


def cases(rows):
    peer = {(k, c, a): p for k, c, a, _, w, _, _, _, p, *_ in rows if w == "appeal"}
    cards = batch.parent.prior.full.gem.earlier.party()

    def score(who):
        z = cards[who]
        return (
            z["sleight"]
            + z["acrobatics"]
            + z["athletics"]
            + z["dex"]
            + 2 * int(z["tools"])
        )

    require(score("Ref") == score("Bard") == 7 and score("Wizard") == 5, "not a tie")
    for key, c, a, _, w, prev, src, label, q, *_ in rows:
        if w != "appeal" or a not in ("base-kit", "skip-kit"):
            continue
        s = q["expedition"]
        yield (
            key,
            c,
            a,
            prev,
            src,
            label,
            "self",
            q | {"expedition": s | {"singleGuest": True}},
        )
        if a != "base-kit":
            continue
        other = peer[key, c, "skip-kit"]
        b = other["expedition"]
        require(
            s["prep"]["agent"] == "examined"
            and b["prep"]["agent"] == "one"
            and q["team"] == other["team"] == "patrol"
            and q["subject"] == "Ref"
            and other["subject"] == "Wizard"
            and {i for i in s if s[i] != b[i]} == {"prep", "night"},
            "different expedition",
        )
        # The same Bard, same roll sequence, same training. Verify the whole
        # preparation from that seat; keep the paying party's own cash.
        kit = s["prep"]["resources"]
        require(
            kit == b["prep"]["resources"] | {"cash": 3500}
            and kit["spent"] + s["night"]["cost"] <= kit["cash"]
            and kit["bought"]
            and s["night"]["cost"] == b["night"]["cost"],
            "unaffordable assignment",
        )
        prep = b["prep"] | {"resources": kit}
        yield (
            key,
            c,
            a,
            prev,
            src,
            label,
            "bard",
            q
            | {
                "expedition": s
                | {"prep": prep, "night": b["night"], "singleGuest": False}
            },
        )


def tag(label):
    return label.replace("bay-", "speaker-")


def run(p, n):
    items = {}
    for _, _, _, _, _, label, _, q in cases(list(batch.cases())):
        items.setdefault(label, {})[digest(q)] = q
    for k, group in sorted(items.items()):
        code = build(p, k)
        batch.museum_credit.execute(
            p, n, code, tag(k), source.driver(k), list(group.values())
        )
