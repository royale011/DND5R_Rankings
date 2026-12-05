"""Post-generation checks. Neither reference hashes nor a previous release are compilation inputs."""

import hashlib, re
from ..storage import ROOT, checksum
from ..scoring import Scores
from ..percentiles import official_position
from ..scope import public_keys
from ..function.core import packed
from .observations import read


def signature(data):
    return hashlib.sha256(packed(data).encode()).hexdigest()


def numeric(folder):
    """Hash by stable identity, independently of SQLite row ids, timestamps and page layout."""
    public = public_keys(folder)
    from ..bands import band
    from ..independent import votes_by_stage
    grades = []
    witnesses = []
    stages = []
    positions = []
    unrounded = []
    for named, table, base in [
        (False, "score-basis.sqlite3", "baseline.sqlite3"),
        (True, "build-score-basis.sqlite3", "build-roster.sqlite3"),
    ]:
        bank = Scores(folder, table, baseline_name=base)
        results = bank.evaluate()
        evidence=votes_by_stage(bank)
        ranks = {}
        for (name, t), row in sorted(results.items()):
            if not named and row.subject.identity_key not in public:
                continue
            for endpoint in (row.primary, row.alternate):
                votes=evidence[row.subject.id,t,endpoint.environment]
                if votes is None:raise ValueError(("Incomplete independent evidence",name,t))
                witnesses.append([name,t,endpoint.environment,sorted(votes.items())])
                grades.append([name,t,endpoint.environment,band(t,endpoint.continuous)])
                unrounded.append([name, t, endpoint.environment, f"{endpoint.continuous:.9f}"])
                stages.append(
                    [
                        name,
                        t,
                        endpoint.environment,
                        f"{endpoint.displayed_score:.3f}",
                        f"{official_position(t, endpoint.continuous):.1f}",
                    ]
                )
            if row.subject.shelf == "same":
                ranks.setdefault((row.subject.kind, t), []).append(row)
        for group, items in sorted(ranks.items()):
            order = sorted(items, key=lambda r: (-r.primary.continuous, -r.primary.net_pp, r.subject.key))
            positions.append([group, [r.subject.key for r in order]])
    return dict(
        tier_environments=len(stages),
        scores_and_p=signature(stages),
        continuous_9dp=signature(unrounded),
        bands=signature(grades),
        witnesses=signature(witnesses),
        primary_order=signature(positions),
    )


def normalized(path):
    s = path.read_text("utf8").replace("\r\n", "\n")
    s = re.sub(r"(?m)^<!-- strength_edition: [a-zA-Z0-9_.-]+ -->$", "<!-- strength_edition: @edition -->", s)
    return re.sub(
        r"(data/strength/score-tables/)(?:reproduced-|v[0-9.]+-strength-)[0-9a-f]+/", r"\1@edition/", s
    )


def outputs(root):
    data = root / "data/strength"
    registry = read(data / "formal-review-files.json")
    documents = {"Rankings/" + k for k in registry}
    documents.update(
        [
            "Rankings/README.md",
            "Rankings/构筑/README.md",
            "Rankings/法师/神圣奇术/README.md",
            "Rankings/血猎手/渎魂圣约（血猎手）.md",
            *[f"Rankings/Tier-{i}.md" for i in range(1, 5)],
        ]
    )
    rows = [[k, signature(normalized(root / k))] for k in sorted(documents)]
    board = root / "docs/work-notes/overall-percentiles/清单"
    tables = [[p.name, signature(normalized(p))] for p in sorted(board.glob("*.md"))]
    if not registry or len(documents) != len(registry) + 8 or len(tables) != 6:
        raise ValueError(("Missing public pages", len(documents), len(tables)))
    return dict(
        formal_pages=len(rows),
        formal_text=signature(rows),
        percentile_pages=len(tables),
        percentile_text=signature(tables),
    )


def audit_site(root, *, compare=False):
    data = root / "data/strength"
    pointer = read(data / "current.json")
    folder = data / "local" / pointer["release"]
    if checksum(folder / "release.json") != pointer["manifest_sha256"]:
        raise ValueError("Invalid reproduced release")
    report = read(data / "formal-publication.json")
    if not report["complete"] or report["edition"] != pointer["release"]:
        raise ValueError("Incomplete publication")
    result = {**numeric(folder), **outputs(root)}
    if compare:
        expected = read(ROOT / "docs/work-notes/from-observations/expected.json")
        if expected["score_format"]!=report["score_format"]:
            raise ValueError("Different scoring format")
        errors = {k: (expected[k], v) for k, v in result.items() if expected[k] != v}
        if errors:
            raise ValueError(("Independent reproduction differs from the fixed public edition", errors))
    return result
