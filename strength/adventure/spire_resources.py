"""Conditional transport in the Lower Spire. Not proof of clearing the dock or a chapter victory."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import career_continuity as careers
from strength.adventure import chapter_endings as ends
from strength.adventure import opening_checks as runs
from strength.adventure import opening_index as idx
from strength.adventure import portrait_rules as prior
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/ascent-20261226"
ICC = {
    "0/6/6/1/2": "c26ca3886d03c4a3888e981eb7ed63e7e79f64d8a55408ee7eb6364f87364329",
    "1/4/3/2/0": "ba2bae94bb11c9d0a2f6d562b60a9d8df3797a897ed169b34b85106d2e7fc4b9",
    "2/4/3/5/5": "0ae6d72fe99cf76c31b529794fcb65d4639d6d2ed69a6763d16956e45de00365",
    "4/5": "9aeb6bf8a3aa23da7d9e8f44804403c1cc4b4227656dd575a4357696dfabfae2",
    "5/3": "1ef8e485466836825bcee31a7e6fde62fea3cd53fb89ae09f68ee2a0c14174c8",
}
SPELLS = {
    99: "15b4889caf4d9360e662431bfd36698fec60222841fa7048c153fe62e309eb8a",
    148: "afd7d7348c32c90d660e40494231a733d145e57702f3962cb875c44eed3d72cd",
    350: "97247c2523e710db51eed7ee2d7b964cf242d6d48506cc05c12cee175e45e1bc",
}
BOSSES = frozenset(
    (
        "Marrowgar",
        "Deathwhisper",
        "Saurfang",
        "Putricide",
        "Lanathel",
        "Svalna",
        "Sindragosa",
    )
)


def p5(*, slain, arrived, past_guard, used):
    ends.check(arrived, past_guard, used)
    require(type(slain) is frozenset and slain <= BOSSES, "unidentified boss")
    live = slain == BOSSES
    require(not used or live and arrived and past_guard, "unverified use")
    return live, used


def teleport(kind):
    # Probability of accurate placement. Repeat mishaps on the same casting.
    # No claim about the state of the passengers or what follows a miss.
    require(
        kind in ("linked", "visible", "casual", "described", "false"),
        "unknown destination",
    )
    miss, on = {
        "linked": (0, 100),
        "visible": (5, 76),
        "casual": (33, 47),
        "described": (43, 27),
        "false": (50, 0),
    }[kind]
    return F(on, 100), F(on, 100 - miss), F(miss, 100 - miss) * F(33, 2)


def stock(c):
    """Upper-tier slots present at departure. No free spell from being on a list."""
    known = set(c["known"])
    slots = [i for i, n in enumerate(c["slots"], 1) for _ in range(n)]
    pact = c["pact"]
    if pact:
        slots += [pact["rank"]] * pact["count"]
    highest = max(slots, default=0)
    return (
        min(5, sum(q >= 4 for q in slots)) if "Dimension Door" in known else 0,
        "Teleport" in known and highest >= 7,
        min(4, max(0, highest - 2)) if "Fly" in known else 0,
    )


def shuttle(counts, *, calibrated, distance, clear):
    """Prove a schedule only for two fixed staging points. Four willing actors.
    A caster and one willing ally may move together. A return leg costs a full slot.
    """
    ends.check(calibrated, clear)
    require(
        len(counts) == 4
        and all(type(n) is int and n >= 0 for n in counts)
        and type(distance) is int
        and distance > 0,
        "invalid resources",
    )
    if not calibrated or not clear or distance > 500:
        return ()
    active = [i for i, n in enumerate(counts) if n]
    if not active:
        return ()
    lead = active[0]
    if len(active) > 1:
        other = active[1]
        a, b = sorted({0, 1, 2, 3} - {lead, other})
        return ((lead, a), (other, b))
    if counts[lead] < 5:
        return ()
    a, b, c = sorted({0, 1, 2, 3} - {lead})
    return ((lead, a), (lead, None), (lead, b), (lead, None), (lead, c))


@lru_cache(None)
def transport(team):
    calls = tuple(t[0] for t in team)
    paired = sum(x > 0 for x in calls) >= 2
    relay = bool(shuttle(calls, calibrated=True, distance=500, clear=True))
    spell = any(t[1] for t in team)
    clear = teleport("described")[0] * spell
    # The named controls concern accurate, damage-free placement only.
    return (
        paired,
        relay,
        spell,
        clear,
        (1 if relay else clear),
        sum(t[2] for t in team) >= 4,
    )


def facts():
    for k, v in ICC.items():
        require(
            digest(
                read(
                    "adventure/adventure-icc.json",
                    "/adventureData/0/data/" + k.replace("/", "/entries/"),
                )
            )
            == v,
            "ICC changed",
        )
    for k, v in SPELLS.items():
        require(
            digest(read("spells/spells-xphb.json", "/spell/" + str(k))) == v,
            "reread travel rules",
        )
    prior.run()
    return {
        "code": {
            p.name: sha(p.read_bytes())
            for p in map(
                Path,
                (
                    __file__,
                    ends.__file__,
                    careers.__file__,
                    careers.celestial.__file__,
                    runs.__file__,
                ),
            )
        },
        "source": digest(ends.verify()),
        "chapters": ICC,
        "spells": {str(k): v for k, v in SPELLS.items()},
        "previous": sha((prior.PUBLIC / "evidence.json").read_bytes()),
        "rankEligible": False,
    }


FIELDS = ("two", "relay", "teleport", "description", "mapped", "flySupply")


def compare(root):
    scores = {}
    roles = {}
    for key, role, n, v, f in idx.records(root):
        if n != 16:
            continue
        if role == "build":
            saved = idx.named_cards.card(root / "cards", key, n, v)
            require(f[0][1][0]["proof"] == digest(saved), "wrong named card")
            f = [[1, [idx.sheet(careers.current(saved), True)]]]
        scores[key, v] = runs.distribution(f, stock)
        roles[key, v] = role
    require(len(scores) == 548, "missing route")
    partners = runs.bin_companions(scores)

    @lru_cache(None)
    def by_signature(tag):
        out = Counter()
        for trio, p in partners.items():
            for k, v in zip(FIELDS, transport((tag, *trio)), strict=True):
                out[k] += p * v
        return out

    measured = {}
    for k, alts in scores.items():
        result = Counter()
        for shape, p in alts.items():
            for field, x in by_signature(shape).items():
                result[field] += x * p
        require(
            0 <= result["two"] <= result["relay"] <= result["mapped"] <= 1
            and result["description"] <= result["mapped"],
            "invalid comparison",
        )
        measured[k] = result
    ref = measured["Ref", ""]
    rows = []
    pairs = []
    contrasts = (("two", "relay"), ("description", "mapped"))
    for (k, v), trial in measured.items():
        role = roles[k, v]
        rows.append(
            dict(
                identity=k,
                variant=v,
                role=role,
                **{n: float(trial[n]) for n in FIELDS},
                **{n + "Delta": float(trial[n] - ref[n]) for n in FIELDS},
                rankEligible=False,
            )
        )
        if k == "Ref":
            continue
        for x, y in contrasts:
            pairs.append(
                ledger.flow(
                    "16/spire/" + y,
                    k,
                    v,
                    role,
                    "transport-only",
                    "Ref",
                    (trial[x], trial[y], ref[x], ref[y]),
                    lambda t: (t, t),
                )
            )
    history = data(prior.PUBLIC / "history.csv")
    require(len(history) == 2038, "missing prior review")
    for x, y in contrasts:
        scope = "16/spire/" + y
        count = Counter(row["known"] for row in pairs if row["scope"] == scope)
        require(sum(count.values()) == 547, "missing pairing")
        history.append(dict(scope=scope, n=547, **{k: count[k] for k in ledger.LABELS}))
    return {"transport": rows, "changes": pairs, "history": history}


def run(root=None, folder=None):
    info = facts()
    if folder is not None:
        require(
            not folder.exists()
            and all(
                not z.resolve().is_relative_to(ROOT.resolve()) for z in (root, folder)
            ),
            "external folder",
        )
        require(
            json.loads((root / "manifest.json").read_bytes()) == runs.verify()["raw"],
            "wrong generation",
        )
        folder.mkdir()
        info["tables"] = [
            save(folder, n, v, compress=n != "history")
            for n, v in compare(root).items()
        ]
        (folder / "evidence.json").write_bytes(encode(info))
        return
    meta = json.loads((PUBLIC / "evidence.json").read_bytes())
    tabs = meta.pop("tables")
    require(info == meta, "admission changed")
    for (name, n, h), (f, c) in zip(
        tabs,
        (("transport.csv.gz", 548), ("changes.csv.gz", 1094), ("history.csv", 2040)),
        strict=True,
    ):
        require(
            name == f
            and n == c == len(data(PUBLIC / f))
            and h == sha((PUBLIC / f).read_bytes()),
            "unverified sample",
        )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
