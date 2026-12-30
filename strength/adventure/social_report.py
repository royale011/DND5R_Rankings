"""Compare the same openings under declared, mutually exclusive evidence rulings."""

import csv
import json
import sys
from collections import Counter, defaultdict
from dataclasses import replace
from functools import lru_cache
from pathlib import Path

from .chain_catalog import read, require
from .live_pilot import sha
from .margin_review import LABELS, classify
from .social_actions import Visit
from .social_evidence import Custody, Library, Mine, dynasty, gold
from .social_roster import COLUMNS, ROOT, Actor, companions, families
from .validation import digest

HERE = Path(__file__).parent
PINS = HERE / "social_sources.json"
FOURTH = ("Ref", "Bard")
SENSITIVITY = (("Cleric", "Persuasion", "Religion"), ("Bard", "Deception", "Arcana"))


def verify(rows):
    manifest = json.loads(PINS.read_bytes())
    require(manifest["hands"] == digest(rows), "different hands")
    sources(manifest)


def sources(manifest):
    require(
        manifest["companions"] == sha((HERE / "companion_skills.mjs").read_bytes()), "different companions"
    )
    pairs = manifest["sources"]
    require(len(pairs) == len({(f, p) for f, p, _ in pairs}) == 49, "incomplete sources")
    for f, p, h in pairs:
        require(digest(read(f, p)) == h, "source review required: " + p)


def exchange(person, identity, outgoing, incoming):
    """Pre-adventure choices. Ordinary 7th-level base cards only. No free training."""
    require((identity, outgoing, incoming) in SENSITIVITY, "unsupported trade")
    old = person[outgoing]
    new = person[incoming]
    require(old.trained and not new.trained and old.floor == new.floor == 1, "invalid proficiency")
    change = 3 - (1 if identity == "Bard" else 0)
    skills = dict(zip(COLUMNS, person.checks, strict=True))
    skills[outgoing] = old._replace(modifier=old.modifier - change, trained=False)
    skills[incoming] = new._replace(modifier=new.modifier + change, trained=True)
    return Actor(tuple(skills.values()))


@lru_cache(None)
def conditions(team, level):
    if level == 7:
        # The observed drop has a source trigger, no imputed incidence.
        drop = Mine("prone")
        take = Library("take")
        ordinary = Visit()
        doubt = Visit(public_duty=False)
        prompt = Visit(public_duty=False, heard_assessment=False, followup="confirmed")
        led = replace(doubt, policy="experienced", leadership="completed")
        baseline = gold(team, scene=drop)
        page = gold(team, desk=take)
        both = gold(team, desk=take, scene=drop)
        recovery = replace(drop, saw_recovery=True, take_from_person=True)
        return {
            "encouraged": baseline["encouraged"],
            "extraHour": baseline["hour"],
            "minerFallback": baseline["pointed"],
            "seeCopy": baseline["noticed"],
            "takeCopy": baseline["copy"],
            "far": gold(team, scene=replace(drop, reachable=False))["record"],
            "farRecovery": gold(team, scene=replace(recovery, reachable=False))["record"],
            "admit": baseline["pressed"],
            "paperAndAdmission": baseline["admission"],
            "paperAndInference": baseline["inference"],
            "corroboratedAdmission": baseline["witnesses"],
            "private": baseline["record"],
            "verified": gold(team, scene=replace(drop, account="verified"))["record"],
            "noDropVerified": gold(team, scene=Mine(account="verified"))["record"],
            "requested": gold(team, scene=replace(drop, account="requested"))["record"],
            "beforeDenial": gold(team, doubt, scene=drop)["believed"],
            "doubtfulSupport": gold(team, doubt, scene=drop)["encouraged"],
            "doubtful": gold(team, doubt, scene=drop)["admission"],
            "diceOnly": gold(team, replace(ordinary, policy="check"), scene=drop)["admission"],
            "missed": gold(team, Visit(attends=False), scene=drop)["admission"],
            "confirmedSupport": gold(team, prompt, scene=drop)["encouraged"],
            "confirmed": gold(team, prompt, scene=drop)["admission"],
            "clueOnly": gold(team, replace(prompt, followup="doubt"), scene=drop)["admission"],
            "askedAgain": gold(team, replace(doubt, followup="confirmed"), scene=drop)["admission"],
            "askedAgainSupport": gold(team, replace(doubt, followup="confirmed"), scene=drop)["encouraged"],
            "noAnswer": gold(team, replace(prompt, followup="unavailable"), scene=drop)["admission"],
            "declinedLead": gold(team, replace(led, leadership="declined"), scene=drop)["admission"],
            "completedLead": gold(team, led, scene=drop)["admission"],
            "allSee": gold(team, scene=replace(drop, all_observe=True))["admission"],
            "recovered": gold(team, scene=recovery)["admission"],
            "noDropWitnesses": gold(team)["witnesses"],
            "research": page["recognized"],
            "dismissed": page["dismissed"],
            "understood": page["understood"],
            "pageOnly": page["admission"],
            "both": both["admission"],
            "bothPrivate": both["record"],
            "bothVerified": gold(team, desk=take, scene=replace(drop, account="verified"))["record"],
            "bothInference": both["inference"],
            "bothWitnesses": both["witnesses"],
            "noSurvivor": gold(team, scene=replace(drop, survivor=False))["admission"],
        }
    require(level == 13, "unsupported level")
    common = Custody(1, 1)
    baseline = dynasty(team, common)
    help_case = dynasty(team, replace(common, help_search=True))
    return {
        "noticeWithoutSlip": dynasty(team, common, hears=False)["admitted"],
        "noticed": baseline["noticed"],
        "slip": baseline["slip"],
        "admitted": baseline["admitted"],
        "earlyDice": dynasty(team, common, roleplay=False)["admitted"],
        "history": baseline["history"],
        "documents": baseline["documents"],
        "sufficient": baseline["sufficient"],
        "full": baseline["full"],
        "appeal": baseline["appeal"],
        "afterDenialOpen": baseline["other_appeal_open"],
        "twoPlusSearch": baseline["accepted"],
        "onePlusSearch": dynasty(team, Custody(1))["accepted"],
        "searchAlone": dynasty(team, Custody())["accepted"],
        "noSearch": dynasty(team, replace(common, shelves=False))["accepted"],
        "noSpy": dynasty(team, replace(common, spy=False))["accepted"],
        "helped": help_case["helped"],
        "withHelp": help_case["accepted"],
        "alchemist": dynasty(team, replace(common, alchemist=True))["accepted"],
    }


def rate(players, others, level):
    total = Counter()
    for p, w in players.items():
        for fourth, z in others.items():
            team = (p, *companions(level), fourth)
            for name, value in conditions(team, level).items():
                require(0 <= value <= 1, "out of bounds: " + name)
                total[name] += value * w * z
    require(sum(players.values()) == sum(others.values()) == 1, "invalid seat")
    return dict(total)


def evaluate(groups):
    for (key, role, variant, level), players in sorted(groups.items()):
        for anchor in FOURTH:
            others = groups[anchor, "base" if anchor == "Bard" else "replacement", "", level]
            yield (level, anchor, role, key, variant), rate(players, others, level)
            if level == 7 and role == "base":
                for identity, outgoing, incoming in SENSITIVITY:
                    if key == identity:
                        alt = {exchange(p, key, outgoing, incoming): w for p, w in players.items()}
                        yield (
                            (level, anchor, "exchange", key, outgoing + "->" + incoming),
                            rate(alt, others, level),
                        )


def compare(data):
    """Audit signs before rounding, not from headline team scores or pooled hands."""
    tables = defaultdict(list)
    changes = Counter()
    flips = []
    for (level, anchor, role, key, var), row in data.items():
        ref = data[level, anchor, "replacement", "Ref", ""]
        pairs = (
            [
                ("paperAndAdmission", name)
                for name in (
                    "doubtful",
                    "missed",
                    "allSee",
                    "recovered",
                    "both",
                    "paperAndInference",
                    "verified",
                    "noSurvivor",
                )
            ]
            + [
                ("noAnswer", "confirmed"),
                ("doubtful", "askedAgain"),
                ("far", "farRecovery"),
                ("declinedLead", "completedLead"),
                ("pageOnly", "both"),
                ("both", "bothPrivate"),
                ("bothPrivate", "bothVerified"),
            ]
            if level == 7
            else [
                ("twoPlusSearch", name)
                for name in ("onePlusSearch", "noSpy", "noSearch", "withHelp", "alchemist")
            ]
        )
        meta = {"anchor": anchor, "role": role, "identity": key, "variant": var}
        entries = meta.copy()
        for name, p in row.items():
            entries[name] = percent(p)
            entries[name + "Net"] = percent(p - ref[name])
        tables[level].append(entries)
        if role in ("replacement", "exchange"):
            continue
        for old, new in pairs:
            team = row[new] - row[old]
            replacement = ref[new] - ref[old]
            diff = team - replacement
            direction = classify((team, team), (replacement, replacement))
            changes[level, anchor, old, new, direction] += 1
            if direction.startswith("opposite-"):
                flips.append(
                    dict(
                        level=level,
                        **meta,
                        start=old,
                        end=new,
                        team=percent(team),
                        reference=percent(replacement),
                        net=percent(diff),
                    )
                )
    summary = []
    for level, anchor, start, end in sorted({k[:4] for k in changes}):
        summary.append(
            dict(
                level=level,
                anchor=anchor,
                start=start,
                end=end,
                **{name: changes[level, anchor, start, end, name] for name in LABELS},
            )
        )
    return {
        "gold": tables[7],
        "dynasty": tables[13],
        "changes": summary,
        "opposite": flips,
        "history": history(summary),
    }


def history(summary):
    # Do not pool exact checks, pilot adventures, rerun batches and this new comparison.
    directory = ROOT / "docs/work-notes"

    def total(scope, records):
        counts = {k: sum(int(r.get(k, 0)) for r in records) for k in LABELS}
        return {"scope": scope, "n": sum(counts.values()), **counts}

    def load(path):
        with (directory / path).open(encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))

    checks = load("adventure-policy-evidence/margin-shelter-20261218/checks.csv")
    prior = [r for r in load("wizard-options-20261218/movements.csv") if r["scope"] == "cumulative"]
    require(len(prior) == 1, "missing cumulative trial")
    result = [total("prior-runs", prior)]
    for team in ("mixed", "bard", "half"):
        result.append(total("prior-checks-" + team, [r for r in checks if r["team"] == team]))
    require([r["n"] for r in result] == [22191, 37686, 37686, 37686], "review earlier cohorts")
    for lv in (7, 13):
        for team in FOURTH:
            result.append(
                total(f"social-{lv}-{team}", [r for r in summary if r["level"] == lv and r["anchor"] == team])
            )
    return result


def percent(p):
    return f"{float(p * 100):.6f}".rstrip("0").rstrip(".") or "0"


def report(root, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "generate outside the repository")
    rows = json.loads((root / "openings.json").read_bytes())
    verify(rows)
    groups = families(rows)
    data = dict(evaluate(groups))
    tables = compare(data)
    out.mkdir()
    checks = {}
    for name, entries in tables.items():
        if entries:
            f = out / (name + ".csv")
            with f.open("w", encoding="utf8", newline="") as sink:
                w = csv.DictWriter(sink, list(entries[0]), lineterminator="\n")
                w.writeheader()
                w.writerows(entries)
            checks[f.name] = [len(entries), sha(f.read_bytes())]
    audit = {
        "openings": len(rows),
        "families": len(groups),
        "source": sha(PINS.read_bytes()),
        "files": checks,
        "traitReview": sorted({t[1] for r in rows for t in r["traits"] if t[1] != "Silver Tongue"}),
        "code": {
            name: sha((HERE / name).read_bytes())
            for name in (
                "social_actions.py",
                "social_roster.py",
                "social_evidence.py",
                "social_report.py",
                "chain_windows.py",
                "margin_review.py",
                "field_challenges.py",
            )
        },
    }
    (out / "audit.json").write_text(json.dumps(audit, indent=2, sort_keys=True) + "\n", encoding="utf8")
    return audit


if __name__ == "__main__":
    print(report(Path(sys.argv[1]), Path(sys.argv[2]))["files"])
