"""Build a standalone local viewer from verified trial outputs."""

import gzip, base64, json
from replay import HERE, VERSION, FLAGS, PUBLIC, read
from analyze import csvrows, SCEN, MODELS
from strength.bands import band


def render():
    rows = read(HERE / "scenarios.json.gz")
    metadata = read(HERE / "summary.json")
    assert (
        metadata["version"] == VERSION
        and metadata["days"] == [list(z) for z in SCEN]
        and metadata["models"] == MODELS
    )
    originals = {
        (r["身份"], int(r["Tier"])): float(r["综合分"])
        for r in csvrows(PUBLIC / "repeatability" / VERSION / "两批复算.csv")
    }
    names = {r["cls"]: r["zh"] for r in rows if r["family"] == "本职"}
    assert set(originals) == {(x["key"], x["t"]) for x in rows}
    for r in rows:
        r["classCN"] = names.get(r["cls"], r["cls"])
        r["displayed"] = originals[r["key"], r["t"]]
        r["fixed"] = [[band(r["t"], x) for x in s] for s in r["trials"]]
        assert r["fixed"][0][0] == r["official"]
        assert len(r["trials"]) == len(MODELS) and all(len(v) == len(SCEN) for v in r["trials"])
        for k in ["alternate", "environment_rechecks", "ab", "batches", "net", "main_ranks"]:
            r.pop(k, None)
    lines = [[metadata["summary"][str(t)]["models"][mode]["line"] for mode in MODELS] for t in range(1, 5)]
    data = dict(
        rows=rows,
        models=MODELS,
        scenes=SCEN,
        version=VERSION,
        lines=lines,
        names=[[r["name"] for r in FLAGS[t : t + 5]] for t in range(0, 20, 5)],
    )
    packed = gzip.compress(
        json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode(),
        compresslevel=6,
        mtime=0,
    )
    template = (HERE / "explore.template.html").read_text("utf8")
    assert template.count("@@DATA@@") == 1
    (HERE / "explore.html").write_bytes(
        template.replace("@@DATA@@", base64.b64encode(packed).decode("ascii")).encode("utf8")
    )
    print(len(rows), "stages", len(packed), "bytes compressed")


if __name__ == "__main__":
    from replay import require_snapshot
    require_snapshot()
    render()
