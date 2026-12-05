"""Optional migration from retained *measurements*. Never open a score matrix or a saved qualification."""

from __future__ import annotations
from contextlib import closing
from collections import defaultdict
from pathlib import Path
import json, gzip

from .observations import alias, controls, damage_rows, key, named_scene, put, read, record, write_bundle
from ..damage.reference import physical_edition
from ..damage.store import connection, unpack
from ..function.core import REF, FIXED
from ..function.store import FunctionStore
from ..storage import ROOT, PUBLIC, read_only

AUTHORED = PUBLIC / "inputs" / "editorial"


def authored(source, output):
    """One-time extraction of text and design judgements. Exclude numeric review sections and navigation."""
    from ..editorial import split_document

    files = {
        "review-index.sqlite3": {
            "document": ("identity,path,title,original_sha256,origin_path,authority,shared_source,role", ""),
            "section": (
                "identity,ordinal,title,body,section_kind",
                " WHERE section_kind NOT IN ('historical_strength','historical_measurement','navigation','design')",
            ),
            "design": ("identity,axis,grade,rationale", " WHERE grade IS NOT NULL AND length(rationale)>0"),
        },
        "design-edits.sqlite3": {n: ("*", "") for n in ("design_addition", "commentary", "source_citation")},
        "explanations.sqlite3": {"note": ("*", "")},
    }
    result = {}
    for file, tables in files.items():
        with closing(read_only(source / file)) as db:
            result[file] = {}
            for table, (columns, condition) in tables.items():
                q = db.execute(f"select {columns} from {table}{condition}")
                result[file][table] = {
                    "columns": [r[0] for r in q.description],
                    "records": [list(row) for row in q],
                }
    put(output / "text.json.gz", result)
    for path in ("Rankings/法师/神圣奇术/README.md", "Rankings/血猎手/渎魂圣约（血猎手）.md"):
        text = (ROOT / path).read_text("utf8")
        for section in split_document(text)[2]:
            if section.title == "兼容版原文":
                dest = output / "hubs" / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(("## 兼容版原文\n\n" + section.body.strip() + "\n").encode())


def witnesses(root, named=None):
    """The encounter model stores individual meteor trials separately from the six task results."""
    names = {}
    for path in sorted(root.glob("damage-current-witness*.sqlite3")):
        with closing(connection(path)) as db:
            for k, variant, lv, lane, raw in db.execute(
                "select identity,variant,level,lane,detail from trial"
            ):
                rec = unpack(raw)
                tag = (
                    k,
                    variant,
                    lv,
                    lane,
                    rec["source"],
                    rec["task"],
                    rec["target"],
                    rec.get("dc"),
                    rec.get("physics_route"),
                )
                selected = {
                    n: rec[n]
                    for n in (
                        "task",
                        "target",
                        "dc",
                        "physics_route",
                        "conditions",
                        "success",
                        "required_gear_budget",
                        "required_setup_budget",
                    )
                    if n in rec
                }
                if tag in names and names[tag] != selected:
                    raise ValueError("Conflicting actor evidence")
                names[tag] = selected
    rows = [[k, v, lv, lane, data] for (k, v, lv, lane, *_), data in names.items()]
    if named is not None:
        with closing(read_only(named / "damage-build-results.sqlite3")) as db:
            for k, variant, lv, lane, _, blob in db.execute("select * from ex order by 1,2,3,4,5"):
                rec = unpack(blob)
                rows.append(
                    [
                        k,
                        variant,
                        lv,
                        lane,
                        {
                            n: rec[n]
                            for n in ("task", "target", "success", "physics_route", "conditions")
                            if n in rec
                        },
                    ]
                )
    return rows


def migrate(source, plan, out):
    """Construct a small regression fixture of individual, unweighted values from the frozen numerical generation."""
    source = Path(source)
    from .compat import BEFORE, SCHEDULER
    from ..damage.rebuild import roster

    original = read(plan / "function-source-basis.json")["authored"][SCHEDULER]
    plan = read(plan / "function-rebuild-plan.json")
    plan["legacy_labels"] = original == BEFORE
    out.mkdir(parents=True, exist_ok=True)
    by_level = defaultdict(list)
    for k, lv, area, kind in plan["units"]:
        if kind.endswith("all"):
            by_level[lv].append((k, area, kind.startswith("publisher-")))
    with FunctionStore(source) as f, closing(read_only(source / "function-builds.sqlite3")) as books:
        for l, units in sorted(by_level.items()):
            bank = {}
            for k, area, pub in units:
                co = 1 if pub else f._cohort(k, l)
                bank[key(co, k, area)] = record(f, co, k, l, area)
                for who in (REF, FIXED):
                    tag = key(co, who, area)
                    if tag not in bank:
                        bank[tag] = record(f, co, who, l, area)
                if co:
                    tag = key(co, "Bard", "standard")
                    if tag not in bank:
                        bank[tag] = record(f, co, "Bard", l, "standard")
            for k, v, scene, c in books.execute(
                "select identity,variant,scene,controlled from build where level=? order by identity,variant",
                (l,),
            ):
                data = named_scene(json.loads(gzip.decompress(scene)), l, "candidate")
                data[2] = controls(json.loads(gzip.decompress(c)))
                bank[key(1, alias(k, v), "standard")] = data
            put(out / f"function-{l:02}.gz", bank)
            print("functional level", l, len(bank), flush=True)
    with closing(connection(source / "damage.sqlite3")) as db:
        edition = physical_edition(db)
        pairs = list(
            map(
                list,
                db.execute("""select i.calculation_key,l.level,l.environment,l.ordinal,
            cast(generic_mixed as real),cast(generic_bard as real),cast(local_mixed as real),cast(local_bard as real)
            from local_window l join identity i on i.id=l.who order by 1,2,3,4"""),
            )
        )
    put(out / "regions.gz", pairs)
    with closing(read_only(source / "function-regional-peers.sqlite3")) as db:
        peers = [
            [lv, z, json.loads(gzip.decompress(raw))]
            for lv, z, raw in db.execute("select level,env,original from roster order by level,env")
        ]
    put(out / "peers.gz", peers)
    allowed = {(alias(k, s), l) for k, s, cls, cap, role in roster(source) for l in range(1, cap + 1)}
    damage_rows(source, edition, source, out, allowed=allowed)
    put(out / "witnesses.gz", witnesses(source, source))
    return write_bundle(out, plan, "retained physical observations", edition=source.name)
