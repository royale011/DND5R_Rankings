"""Exact comparison of questioners at one hearing. No guessed frequencies or whole-day results."""

import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import hearing_roles as rules
else:
    import hearing_roles as rules

stock = rules.stock
base = stock.mine_groups
PUBLIC = ROOT / "docs/work-notes/questions-20261226"
BUDGET = "grants.json"
PRIOR = base.PUBLIC / "routes.csv.gz"
FIELDS = rules.Outcome._fields


def cases(actors):
    # Every teammate can pay too. Count each trio once, with the distribution
    # of its actual starting roles inside that weight.
    layouts = base.trial.TRIOS
    require(len(set(layouts)) == 286, "altered rotation")
    for trio in layouts:
        yield tuple(actors[k, "base", ""] for k in trio)


def statements(grants):
    roster = stock.prepare(grants)
    pools = list(dict.fromkeys([roster[base.trial.BASE], *roster.values()]))
    index = {p: i for i, p in enumerate(pools)}
    teams = tuple(cases(roster))
    paired = defaultdict(Counter)
    numbers = defaultdict(Counter)
    groups = {}
    for t, team in enumerate(teams):
        for i, person in enumerate(pools):
            # Every contribution in the window uses the same four people,
            # not a second selection of the strongest check on another hand.
            combo = list(base.trial.weighted((person, *team)))
            require(sum(f for _, f in combo) == 1, "unbalanced")
            signature = tuple(sorted((tuple(sorted(k)), p) for k, p in combo))
            groups.setdefault(signature, []).append((t, i))
    observations = {}
    for voices, way in product(rules.BREADTH, rules.WAYS):
        win = rules.Window(voices, way)
        scores = {}
        for combination, ids in groups.items():
            trial = [(rules.party(people, win), v) for people, v in combination]
            values = [
                sum((step[j] * prob for step, prob in trial), F())
                for j in range(len(FIELDS))
            ]
            for t, i in ids:
                scores[t, i] = values[0]
                row = numbers[voices, way, i]
                for label, val in zip(FIELDS, values, strict=True):
                    row[label] += val
        require(len(scores) == len(pools) * 286, "missing team")
        for i in range(len(pools)):
            pairs = [(scores[t, i], scores[t, 0]) for t in range(286)]
            z = paired[voices, way, i]
            z["gain"] = sum(q > r for q, r in pairs)
            z["loss"] = sum(q < r for q, r in pairs)
            z["same"] = sum(q == r for q, r in pairs)
            require(z.total() == 286, "lost outcome")
            # How often does the apparent average mask both directions?
            require(
                sum(x - y for x, y in pairs)
                == numbers[voices, way, i]["success"]
                - numbers[voices, way, 0]["success"],
                "wrong counterpart",
            )
        if way in ("checks", "ready"):
            observations[voices, way] = scores
    old = {
        (r["identity"], r["role"], r["variant"]): F(r["verified"])
        for r in data(PRIOR)
        if r["case"] == "near" and r["mode"] == "square" and r["team"] == "trios"
    }
    require(old.keys() == roster.keys(), "wrong roster")
    detailed = []
    summary = []
    flags = []
    byclass = []
    setup = {
        tuple(k): (edition, status) for k, edition, status, values in json.loads(grants)
    }
    for k, person in roster.items():
        i = index[person]
        name, role, variant = k
        info, flag = setup[k]
        require(old[k] == numbers[1, "checks", i]["success"] / 286, "changed testimony")
        for voices, way in product(rules.BREADTH, rules.WAYS):

            def result(size, plan, j=i):
                return numbers[size, plan, j]["success"] / 286

            now = result(voices, way)
            reserve = result(voices, way, 0)
            relative = now - reserve
            movements = {}
            for effect, x, y in (("use", voices, "checks"), ("more", 1, way)):
                a, b = now - result(x, y), reserve - result(x, y, 0)
                movements[effect] = base.value(a, b)
                if k != base.trial.BASE and movements[effect].startswith("opposite"):
                    flags.append(
                        {
                            "identity": name,
                            "variant": variant,
                            "voices": voices,
                            "method": way,
                            "test": effect,
                            "own": a,
                            "ref": b,
                            "net": a - b,
                            "direction": movements[effect],
                            "rankEligible": False,
                        }
                    )
            detailed.append(
                dict(
                    identity=name,
                    role=role,
                    variant=variant,
                    profile=i,
                    edition=info,
                    grant=flag,
                    voices=voices,
                    method=way,
                    **{f: numbers[voices, way, i][f] / 286 for f in FIELDS},
                    ref=reserve,
                    net=relative,
                    **dict(paired[voices, way, i]),
                    **movements,
                    rankEligible=False,
                )
            )
            if name in base.trial.watch_teams.CLASSES and way in ("ready", "checks"):
                pts = observations[voices, way]
                for label, keep in (("shared", True), ("different", False)):
                    names = [
                        t
                        for t, classes in enumerate(base.trial.TRIOS)
                        if (name in classes) == keep
                    ]
                    require(
                        len(names) == (66 if keep else 220),
                        "incorrect duplication check",
                    )
                    byclass.append(
                        {
                            "name": name,
                            "voices": voices,
                            "method": way,
                            "group": label,
                            "n": len(names),
                            "own": sum(pts[t, i] for t in names) / len(names),
                            "reference": sum(pts[t, 0] for t in names) / len(names),
                            "net": sum(pts[t, i] - pts[t, 0] for t in names)
                            / len(names),
                            "rankEligible": False,
                        }
                    )
    for voices, way in product(rules.BREADTH, rules.WAYS):
        subset = [
            x
            for x in detailed
            if x["role"] != "replacement"
            and (x["voices"], x["method"]) == (voices, way)
        ]
        gains = [x["net"] for x in subset]
        require(
            len(gains) == 565
            and len({x["ref"] for x in subset}) == 1
            and all(0 <= x["success"] <= 1 for x in subset),
            "different denominator",
        )
        summary.append(
            dict(
                voices=voices,
                method=way,
                ref=subset[0]["ref"],
                higher=sum(x > 0 for x in gains),
                lower=sum(x < 0 for x in gains),
                level=gains.count(0),
                unique=len(set(gains)),
                lowest=min(gains),
                highest=max(gains),
                above99=sum(x["success"] >= F(99, 100) for x in subset),
                ceiling=sum(x["success"] == 1 for x in subset),
                **{
                    f + "Reverse": sum(x[f].startswith("opposite") for x in subset)
                    for f in ("use", "more")
                },
                rankEligible=False,
            )
        )
    return {
        "summary": summary,
        "cases": detailed,
        "partners": byclass,
        "opposite": flags,
    }


def inputs(folder):
    return {
        "sources": stock.sources(),
        "programs": {
            p.name: sha(p.read_bytes())
            for p in (
                Path(stock.__file__),
                Path(rules.__file__),
                Path(__file__),
                PRIOR,
                base.PUBLIC / base.PANEL,
                folder / BUDGET,
            )
        },
        "rankEligible": False,
    }


def publish(src, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    out.mkdir()
    raw = stock.capture(src)
    (out / BUDGET).write_bytes(raw)
    rows = statements(raw)
    info = inputs(out) | {
        "tables": [
            save(out, k, v, compress=k in ("cases", "opposite"))
            for k, v in rows.items()
        ]
    }
    (out / "evidence.json").write_bytes(encode(info) + b"\n")
    return {k: len(v) for k, v in rows.items()}


def verify(folder=PUBLIC, src=None):
    record = json.loads((folder / "evidence.json").read_bytes())
    tables = record.pop("tables")
    require(encode(record) == encode(inputs(folder)), "different setup")
    raw = (folder / BUDGET).read_bytes()
    if src:
        require(raw == stock.capture(src), "different character")
    rows = statements(raw)
    for (name, n, h), (k, v) in zip(tables, rows.items(), strict=True):
        require(
            name == k + (".csv.gz" if k in ("cases", "opposite") else ".csv")
            and len(v) == n
            and sha((folder / name).read_bytes()) == h
            and data(folder / name)
            == [{key: str(z) for key, z in a.items()} for a in v],
            "wrong comparison",
        )
    return {k: len(v) for k, v in rows.items()}


if __name__ == "__main__":
    if sys.argv[1:2] == ["--write"]:
        print(publish(*map(Path, sys.argv[2:])))
    else:
        print(verify(*map(Path, sys.argv[1:])))
