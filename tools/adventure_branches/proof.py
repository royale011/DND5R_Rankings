"""Turn isolated replay folders into checkable receipts without copying source material."""

import sys
from pathlib import Path

import assemble
import audit_cases
import ledger
import play

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import checksum


def collect(work, out):
    ledger.check_space(out)
    out.mkdir()
    rows = play.read(work / "catalog.json")
    layers = {}
    for tag, k, mode in [
        ("pressure", "2E", "team"),
        ("watchOrders", "2E", "orders"),
        ("wide", "doors", "team"),
        ("wideOrders", "doors", "orders"),
    ]:
        folder = work / "relative" / tag
        meta = play.read(folder / "index.json")
        records = []
        for i, m, f, h in meta["records"]:
            path = ledger.file(folder, i, m, f)
            require(
                rows[i]["day"] == k and m == mode and f == 0 and h == checksum(path), "new trial"
            )
            r = play.data(path)
            require(r["q"] == rows[i]["request"], "unexpected briefing")
            ledger.validate(r["journal"])
            records.append(
                [i, ledger.identify(r), digest(r["journal"]), audit_cases.dungeon(r), digest(r)]
            )
        layers[tag] = {"day": k, "mode": mode, "times": meta["timings"], "rows": records}
    layers["checks"] = {}
    for tag, mode in [
        ("fixed0", "fixed"),
        ("fixed1", "fixed"),
        ("team0", "team"),
        ("team1", "team"),
        ("second", "team"),
    ]:
        folder = work / "relative" / tag
        ref = work / "relative" / "pressure" if tag == "second" else work / "shrine" / mode
        note = play.read(folder / "result.json")
        need = []
        for i, m, fields, key in note["rows"]:
            x = play.data(ledger.file(ref, i, mode, 0))
            require(key == digest(x), "wrong dependency result")
            need.append([i, ledger.identify(x), digest(x["journal"])])
        layers["checks"][tag] = [note, need]
    resource = {}
    for tag in ("one", "empty", "last"):
        folder = work / "history" / tag
        observed = []
        for i, f, h, k in play.read(folder / "index.json"):
            row = play.data(ledger.file(folder, i, "team", f))
            require(
                row["q"] == rows[i]["request"]
                and h == ledger.identify(row)
                and k == digest(row["journal"]),
                "changed witness",
            )
            j = row["journal"]
            if tag == "one":
                report = row["record"]["report"]
                mapping = audit_cases.road_audit.transfer(row["record"])
                facts = [
                    sum(bool(x["halted"]) for x in report["forces"]),
                    int(mapping),
                    sum(v[2] for v in report["actors"]),
                ]
            else:
                facts = []
            observed.append([i, f, h, j, facts])
        resource[tag] = observed
    layers["resource"] = resource
    independent = {}
    for k in assemble.MODES:
        folder = work / "strict" / k
        offset = []
        meta = play.read(folder / "index.json")
        for i, m, f, h in meta["records"]:
            path = ledger.file(folder, i, m, f)
            require(m == k and checksum(path) == h, "missing unmerged run")
            row = play.data(path)
            offset.append([i, ledger.identify(row), digest(row["journal"])])
        independent[k] = [offset, meta["timings"]]
    layers["perTurn"] = independent
    (out / "controls.json").write_bytes(encode(layers))


def receipts(work, fast, out, prefix):
    rows = play.read(work / "catalog.json")
    data = {}
    for k in ledger.PLACES:
        path = fast / k
        meta = play.read(path / "binding.json")
        stamp = ledger.key(work, rows, k)
        manifest = ledger.load(work, k, path / "bank", meta["entry"], stamp)
        parents = [[i, m, receipt[0]] for (i, m), receipt in manifest.items()]
        entry = {"bank": meta, "parents": parents, "runs": {}}
        for m in ("team", "fixed"):
            if k == "doors":
                continue
            action = play.read(path / m / "route.json")
            check = play.read(path / m / "matched.json")
            require(
                action["key"] == meta["key"] == stamp and check["rankEligible"] is False, "bad bank"
            )
            entry["runs"][m] = [action, check]
        data[k] = entry
    joined = []
    for rep in range(2):
        dest = work / (prefix + str(rep))
        note = play.read(dest / "index.json")
        full = []
        require(note["key"] == data["4C"]["bank"]["key"], "another library")
        for i, f in note["order"]:
            row = play.data(ledger.file(dest, i, "team", f))
            hit = row.pop("hit")
            owner = row.pop("owner")
            slow = play.data(ledger.file(work / "bridge/team", i, "team", f))
            require(encode(row) == encode(slow), "changed price")
            full.append([i, f, hit, owner, ledger.identify(row), digest(row["journal"])])
        joined.append([note, full])
    data["tail"] = joined
    (out / "receipts.json").write_bytes(encode(data))


if __name__ == "__main__":
    work = Path(sys.argv[1])
    output = work / "compact"
    collect(work, output)
    receipts(work, work / "fast", output, "covered")
