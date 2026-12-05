"""Build both score banks from absolute measurements. No historical scores, votes or cap imports."""

from __future__ import annotations
from collections import defaultdict
from contextlib import closing
import shutil
from .. import baseline, basis, build_careers
from ..compile_vectors import CURVES, NAMES
from ..contracts import LEVELS
from ..policy import Policy
from ..scoring import Scores
from ..storage import PUBLIC, checksum, csv_rows, new_database, read_only, write_json
from ..validation import compare_direct
from .archive import AUTHORED
from .observations import alias, read


def build_roster(out, m):
    """Only use the print registry for names and the fresh catalog for eligibility."""
    scope = {x["identity"]: x for x in csv_rows(out / "public-scope.csv") if x["status"] == "included"}
    names = {x["身份"]: x for x in csv_rows(NAMES)}
    expected = set()
    with closing(read_only(out / "resource-index.sqlite3")) as catalog:
        for k, s in catalog.execute("select distinct identity,variant from shelf"):
            if k in scope and s in ("same", "related"):
                expected.add((k, s))
        people = {r["identity"]: r for r in catalog.execute("select * from career") if r["identity"] in scope}
    actual = defaultdict(list)
    for k, s, lv, cls, role, zone, share in m.plan["shelves"]:
        if s not in ("same", "related"):
            continue
        if people[k]["class_name"] != cls or role != "public" or not 0 <= share <= 1:
            raise ValueError((k, s, lv))
        actual[k, s].append(lv)
    if set(actual) != expected or {k for k, s in actual if s == "same"} != set(scope):
        raise ValueError("Incomplete public printings")
    with new_database(out / "baseline.sqlite3", baseline.SCHEMA) as db:
        for row in csv_rows(CURVES):
            db.execute(
                "insert into calibration values(?,?,?,?)",
                (int(row["Tier"]), *(float(row[q]) for q in ("净增中心pp", "档序中心", "每pp斜率"))),
            )
        for sid, (k, s) in enumerate(sorted(expected), 1):
            cap = int(scope[k]["level_limit"])
            n = names[k]
            person = people[k]
            if sorted(actual[k, s]) != list(range(1, cap + 1)) or person["limit_level"] != cap:
                raise ValueError((k, s, cap))
            db.execute(
                "insert into subject values(?,?,?,?,?,?,?,?,?,?,?)",
                (
                    sid,
                    alias(k, s),
                    k,
                    person["class_name"],
                    n["名称"],
                    n["中文"],
                    scope[k]["source"],
                    s,
                    n["范围"],
                    scope[k]["role"],
                    cap,
                ),
            )
            for t, (a, b) in enumerate(LEVELS, 1):
                if a <= cap:
                    db.execute(
                        "insert into tier values(?,?,?,?)", (sid, t, min(b, cap) - a + 1, "unmeasured")
                    )
    return len(expected)


def author_sources(out):
    """Rebuild the slim narrative index and independently parse the original character progressions."""
    from ..reviews.builds import manuscript_index
    from ..reviews.original import INPUTS

    tables = read(AUTHORED / "text.json.gz")
    structure = {
        "review-index.sqlite3": {"document", "section", "design"},
        "design-edits.sqlite3": {"design_addition", "commentary", "source_citation"},
        "explanations.sqlite3": {"note"},
    }
    if set(structure) != set(tables):
        raise ValueError("Unexpected editorial file")
    for name, expected in structure.items():
        if set(tables[name]) != expected:
            raise ValueError("Unexpected editorial table")
        with new_database(out / name, "") as db:
            for table, source in tables[name].items():
                fields = source["columns"]
                if not all(q.isidentifier() for q in fields):
                    raise ValueError(fields)
                schema = ",".join('"' + q + '"' for q in fields)
                db.execute(f"create table {table}({schema})")
                db.executemany(
                    f"insert into {table} values(" + ",".join("?" for q in fields) + ")", source["records"]
                )
                if "identity" in fields:
                    db.execute(f"create index {table}_identity on {table}(identity)")
            if name == "review-index.sqlite3":
                with closing(manuscript_index()) as sources:
                    for table in ("build", "build_level"):
                        cursor = sources.execute("select * from " + table)
                        db.execute(
                            f"create table {table}(" + ",".join(r[0] for r in cursor.description) + ")"
                        )
                        db.executemany(
                            f"insert into {table} values(" + ",".join("?" for r in cursor.description) + ")",
                            cursor,
                        )
                expected = {
                    r["identity"] for r in csv_rows(out / "public-scope.csv") if r["status"] == "included"
                } | set(read(INPUTS / "sources.json"))
                if set(r[0] for r in db.execute("select identity from document")) != expected:
                    raise ValueError("Editorial/public scope mismatch")


def matrices(m, out):
    from ..damage.named_rules import PLANS
    from ..reviews.original import INPUTS

    build_roster(out, m)
    build_careers.roster(out)
    counts = {}
    for named, table, roster in [
        (False, "score-basis.sqlite3", "baseline.sqlite3"),
        (True, build_careers.MATRIX, build_careers.ROSTER),
    ]:
        print("compiling", table, flush=True)
        result = basis.build(
            out, providers=m.terms, gate_provider=m.qualifications, roster_name=roster, basis_name=table
        )
        bank = Scores(out, table, baseline_name=roster)
        stages = bank.evaluate()
        if len(bank.gates) != 2 * len(stages):
            raise ValueError("Missing gate decisions")
        for policy in ({}, {"groups": {"days": 0.6, "damage": 0}}, {"teams": {"mixed": 0.7, "bard": 0.3}}):
            compare_direct(bank, Policy.from_dict(policy))
        counts[table] = dict(
            **result, stages=len(stages), subjects=len(bank.by_key), matrix_sha256=checksum(out / table)
        )
        if named:
            manuscript = read(INPUTS / "sources.json")
            starts = []
            for sub in bank.by_key.values():
                k = sub.identity_key
                spec = PLANS[k.split("：", 1)[-1]]
                starts.append(
                    dict(
                        identity=k,
                        variant="default" if sub.shelf == "same" else sub.shelf,
                        printed_complete_start=spec["source_fixes"],
                        source_path=manuscript[k]["original_path"],
                        original_sha256=manuscript[k]["sha256"],
                    )
                )
            write_json(
                out / "build-score-ready.json",
                dict(
                    **result,
                    complete=True,
                    kind="independent-named-builds",
                    scores=len(stages),
                    careers=len(starts),
                    manuscripts=len(manuscript),
                    roster_sha256=checksum(out / roster),
                    matrix_sha256=checksum(out / table),
                    character_sources=starts,
                ),
            )
        print(counts[table], flush=True)
    return counts


def initialize(resources, out):
    out.mkdir(exist_ok=True, parents=True)
    if (out / "release.json").exists() or out.resolve().is_relative_to(PUBLIC.resolve()):
        raise ValueError("Unpublished stage required")
    for n in ("public-scope.csv", "resource-index.sqlite3", "resource-manifest.json"):
        shutil.copyfile(resources / n, out / n)
    author_sources(out)
