"""Source-qualified defense for the unarmored Forge Theurgist. No edits to v1 release data."""

from collections import Counter
from copy import deepcopy
from pathlib import Path

from strength.adventure import inputs
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import sha
from strength.adventure.validation import digest
from strength.resources.cold_cards import options

if __package__:
    from . import forge_defense as rule
else:
    import forge_defense as rule

KEY = rule.MAPPED[0]
VERSION = "theurgy-forge-unarmored-v1"


def check_ac(row, *, paid=False):
    """Read a single unarmored selection. Quoting a prepared spell does not activate it."""
    n = row["level"]
    dex = row["stat"][1]
    items = row["gear"]
    require(
        type(n) is int
        and 1 <= n <= 20
        and type(paid) is bool
        and row["cls"] == "Wizard"
        and set(items)
        <= {
            "cloak",
            "ring",
            "gloves",
            "potion",
            "helm",
            "jug",
            "soft",
            "stones",
            "cube",
            "bangle",
            "crystal",
            "cape",
        }
        and len(items) == len(set(items)),
        "revisit armor or items",
    )
    if n >= 3:
        rec = row["publication"]
        require(
            rec["form"] == "Theurgy — Forge Domain"
            and rec["source"] == "UAWizardRevisited"
            and not rec.get("equipment")
            and not rec.get("feat"),
            "changed grants",
        )
    standard = sum(item in items for item in ("cloak", "ring"))
    require(not paid or rule.MAGIC in row["known"], "unprepared protection")
    return (13 if paid else 10) + dex + standard


def revise(raw):
    require(
        raw["identity"] == KEY
        and raw["input_edition"] == inputs.VERSION
        and raw["variant"] == "same"
        and not raw["paid"],
        "not a default mapped card",
    )
    rule.sources()
    orig = sha(inputs.packed(raw).encode())
    copy = deepcopy(raw)
    proofs = iter(copy["book_evidence"])
    changes = []
    for family in copy["profiles"]:
        for p in family["alternatives"]:
            require(p["level"] == raw["level"], "wrong level")
            book = next(proofs, None)
            require(
                book and book["profile_sha256"] == sha(inputs.packed(p).encode()),
                "foreign book",
            )
            old = p["ac"]
            unarmored = check_ac(p)
            prepared = rule.MAGIC in p["known"]
            after = check_ac(p, paid=prepared)
            # Base defense before a new session has actually paid. The L13
            # adapter independently verifies Body.pay against the same value.
            p["ac"] = unarmored
            book["profile_sha256"] = sha(inputs.packed(p).encode())
            changes.append(
                {
                    "sourceAC": old,
                    "unarmored": unarmored,
                    "spellAC": after if prepared else None,
                    "spell": rule.MAGIC if prepared else None,
                    "requiresPayment": prepared,
                    "profile": book["profile_sha256"],
                }
            )
    require(next(proofs, None) is None, "unassigned spellbook")
    copy.update(
        input_edition=VERSION,
        baseline=orig,
        defenses=changes,
        producer_sha256=sha(Path(__file__).read_bytes()),
        rankEligible=False,
    )
    return copy


def produce(level, *, window=0, stock=0):
    return revise(inputs.produce(KEY, level, window=window, stock=stock))


def scan():
    stamps = []
    with inputs.full_vocabulary() as mods:
        roster, templates = mods[:2]
        mapped = sorted(k for k in roster if k.startswith("Wizard/Theurgy/"))
        suspects = {}
        for k in mapped:
            for _, entry in templates.cards(k, 13, False):
                values = entry.rule("armor") + entry.rule("ac")
                if values:
                    suspects.setdefault(k, set()).update(values)
        require(
            suspects
            == {
                KEY: {
                    ("Soul of the Forge", "heavy-shield"),
                    ("Blessing of the Forge", "1"),
                    ("Soul of the Forge", "1"),
                }
            },
            "additional AC mappings",
        )
        for n in range(1, 21):
            for stock in range(4):
                for window in range(4):
                    rows = options(KEY, n, window, stock)
                    tally = Counter()
                    for mass, (v,) in rows:
                        require(mass > 0 and v["level"] == n, "invalid option")
                        plain = check_ac(v)
                        protected = check_ac(v, paid=True)
                        extra = (
                            0
                            if n < 6
                            else 1
                            if n < 10
                            else (21 if n == 10 else 22) - (13 + v["stat"][1])
                        )
                        require(
                            protected == plain + 3 and v["ac"] == protected + extra,
                            "changed armor generation",
                        )
                        tally[v["ac"], plain, protected] += 1
                    stamps.append(
                        {
                            "level": n,
                            "stock": stock,
                            "window": window,
                            "options": len(rows),
                            "changed": sum(
                                count for (a, b, c), count in tally.items() if a != c
                            ),
                            "values": " ".join(
                                f"{a}/{b}/{c}x{count}"
                                for (a, b, c), count in sorted(tally.items())
                            ),
                            "profiles": digest(rows),
                        }
                    )
    return mapped, stamps
