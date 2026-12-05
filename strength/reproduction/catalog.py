"""Minimal print registry for the optional measurement-only replay; no grades or results."""

from contextlib import closing
from ..storage import checksum, read_only, write_json, new_database, atomic_bytes
from .observations import read, put

TABLES = {
    "publication": ("source", "native", "category"),
    "career": ("identity", "class_name", "name", "base_source", "limit_level", "object_id"),
    "shelf": ("identity", "variant", "source", "permission"),
    "resource": ("id", "kind", "name", "file", "pointer", "page"),
    "feature_gate": ("identity", "level", "resource_id", "condition"),
}


def export(resources, out):
    source = read(resources / "resource-manifest.json")
    result = {
        "sources": source["sources"],
        "scope": (resources / "public-scope.csv").read_bytes().decode("utf-8"),
    }
    with closing(read_only(resources / "resource-index.sqlite3")) as db:
        for table, columns in TABLES.items():
            where = (
                " where id in (select object_id from career union select resource_id from feature_gate)"
                if table == "resource"
                else ""
            )
            result[table] = [
                list(r)
                for r in db.execute(
                    "select " + ",".join(columns) + " from " + table + where + " order by 1,2"
                )
            ]
    put(out, result)


def restore(file, dest):
    data = read(file)
    path = dest / "resource-index.sqlite3"
    schema = "\n".join(f"create table {t}(" + ",".join(fields) + ");" for t, fields in TABLES.items())
    with new_database(path, schema) as db:
        for t, fields in TABLES.items():
            db.executemany(f"insert into {t} values(" + ",".join("?" for _ in fields) + ")", data[t])
        db.execute("create unique index by_source on publication(source)")
        db.execute("create index by_shelf on shelf(identity,variant)")
        db.execute("create unique index by_id on resource(id)")
        db.execute("create unique index by_career on career(identity)")
        db.execute("create index by_gate on feature_gate(identity)")
    atomic_bytes(dest / "public-scope.csv", data["scope"].encode("utf8"))
    write_json(
        dest / "resource-manifest.json",
        dict(
            sources=data["sources"],
            scope="public print and citation projection",
            files={path.name: checksum(path)},
        ),
    )
    return dest
