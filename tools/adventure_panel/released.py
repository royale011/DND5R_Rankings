"""复核原日程的正式发行和本次重放。"""

import json
import lzma
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import locked as cp

from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.storage import checksum


def db(path):
    x = sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)
    x.row_factory = sqlite3.Row
    return x


RELEASE = "v2.41.4-strength-1d3c266b34a63cca"
VERSION = "b2ee970b594dee6059a5d2bd71dd69ed3a18e7e476c1ea31ce06641a429c04d4"
FIELDS = ("success", "combat", "civil", "primary_rate", "secondary_rate", "both_rate")


def field(dbpath):
    manifest = dbpath.parents[1] / "releases" / RELEASE / "release.json"
    require(checksum(manifest) == VERSION, "unconfirmed old edition")
    files = json.loads(manifest.read_bytes())["files"]

    def store(name):
        filename = name + ".sqlite3"
        src = dbpath / filename
        require(
            checksum(src) == files[filename]["sha256"],
            "unconfirmed old observation " + name,
        )
        return db(src)

    with (
        closing(store("function")) as base,
        closing(store("function-current")) as changed,
    ):
        actors = {r["name"]: r["id"] for r in base.execute("select * from actor")}
        require(
            base.execute("select name from env where id=0").fetchone()[0] == "standard",
            "different environment",
        )
        result = {}
        for lv in range(1, 21):
            with closing(store(f"function-l{lv:02}")) as src:
                for key in (*cp.SUBJECTS, "Ref"):
                    rows = src.execute(
                        "select * from day where actor=? and lv=? and cohort=0 and env=0 and mode=0",
                        (actors[key], lv),
                    )
                    for v in rows:
                        require(
                            v["n"] == 2048
                            and v["seed"] == cp.cold.CONFIRMS["official"][v["rep"]],
                            "replication",
                        )
                        result[
                            key, lv, v["di"], ("mixed", "bard")[v["team"]], v["seed"]
                        ] = [v["policy"], [v[n] for n in FIELDS], v["margin"]]
        for v in changed.execute("select * from day_result"):
            if v["who"] not in cp.SUBJECTS:
                continue
            require(v["who"] == cp.SUBJECTS[0], "unreviewed identity")
            k = (
                v["who"],
                v["lv"],
                v["di"],
                ("mixed", "bard")[v["team"]],
                cp.cold.CONFIRMS["official"][v["rep"]],
            )
            raw = json.loads(v["metrics"])[:6]
            result[k] = [
                v["policy"],
                raw,
                100 * (raw[0] - result[("Ref", *k[1:])][1][0]),
            ]
        records = []
        for (key, *idx), v in sorted(result.items()):
            if key == "Ref":
                continue
            ref = result[("Ref", *idx)]
            require(
                abs(v[2] - 100 * (v[1][0] - ref[1][0])) < 2e-8,
                "replacement inconsistency",
            )
            records.append([key, *idx, v[0], v[1], ref[0], ref[1]])
        require(len(records) == 6400, "missing original receipts")
        return records


if __name__ == "__main__":
    rows = field(Path(sys.argv[1]))
    Path(sys.argv[2]).write_bytes(lzma.compress(encode(rows)))
    print(len(rows))
