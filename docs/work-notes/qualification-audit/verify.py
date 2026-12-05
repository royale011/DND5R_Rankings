"""Cross-check the discussion tables and compare positions with a moving official cohort."""

import base64, gzip, json
from itertools import combinations
from statistics import median
from replay import HERE, PUBLIC, VERSION, RAW, checksum, read
from analyze import MODELS, SCEN, SCOPE, csvrows
from strength.bands import EX, band
from strength.percentiles import Reference, approved, class_weights


def main():
    assert __debug__, "Use normal Python, without -O"
    report = read(HERE / "summary.json")
    records = read(HERE / "scenarios.json.gz")
    signed = csvrows(PUBLIC / "repeatability" / VERSION / "两批复算.csv")
    source = {(r["身份"], int(r["Tier"])): r for r in signed}
    data = {(r["key"], r["t"]): r for r in records}
    assert len(records) == len(signed) == len(data) == 2372 and source.keys() == data.keys()
    assert report["version"] == VERSION and report["models"] == MODELS
    assert [list(p) for p in SCEN] == report["days"]
    assert read(HERE / "level-votes.json.gz")["observation_sha256"] == checksum(RAW / "observations.json")
    assert sum(x["n"] for x in records) == 11840
    embedded = (HERE / "explore.html").read_text("utf8").split('id="data">')[1].split("</script>")[0]
    viewer = json.loads(gzip.decompress(base64.b64decode(embedded)))
    assert len(viewer["rows"]) == len(records)
    for row, v in zip(records, viewer["rows"], strict=True):
        cell = source[row["key"], row["t"]]
        assert row["score"] == float(cell["未舍入综合分"]) and row["label"] == cell["综合档位"]
        assert all(
            v[field] == row[field] for field in ("key", "t", "rank", "trials", "custom", "matrix", "level")
        )
        assert abs(sum(map(sum, row["matrix"])) * 0.5 - row["net"]) < 1e-8
        assert all(len(r) == 16 for r in row["trials"])
        assert len(row["trials"]) == 5 and len(row["rank"]) == (5 if row["family"] == SCOPE else 0)
        assert len(set(row["cap"])) == 1
        for i, (q, c) in enumerate(zip(row["raw"], row["cap"])):
            u = q - c
            f = q if u <= 0 or c == 65 else c + 5 * u / (5 + u)
            common = q if q <= 55 else 55 + 5 * (q - 55) / (q - 50)
            for m, val in enumerate([f, (q + f) / 2, q - min(1, q - f), common, q]):
                assert abs(val - row["trials"][m][i]) < 1e-8
                assert v["fixed"][m][i] == band(row["t"], val)
    classes = {z["identity"]: z["class"] for z in approved()[0]["official_subclasses"]}
    mass = class_weights(classes)
    info = {}
    for tier in range(1, 5):
        roster = {r["key"]: r for r in records if r["family"] == SCOPE and r["t"] == tier}
        result = report["summary"][str(tier)]
        assert len(roster) == result["n"]
        info[tier] = {}
        for m, name in enumerate(MODELS):
            values = [{k: r["trials"][m][i] for k, r in roster.items()} for i in range(16)]
            refs = [Reference.make({k: st[k] for k in classes}, mass) for st in values]
            for i, v in enumerate(values):
                ordered = sorted(v, key=v.get, reverse=True)
                for j, k in enumerate(ordered):
                    if not j or v[k] != v[ordered[j - 1]]:
                        pos = j + 1
                    assert roster[k]["rank"][m][i] == pos
            if m == 0:
                assert result["models"][name]["line"] == EX[tier - 1]
            if m in (3, 4):
                assert all(r["rank"][m] == r["rank"][4] for r in roster.values())
            info[tier][name] = {}
            for typ, wanted in [("双向微调", (8, 12)), ("撤日", (0,))]:
                indices = [i for i, (_, w) in enumerate(SCEN) if w in wanted]
                shift = [
                    max(
                        abs(refs[i].percentile(values[i][k]) - refs[0].percentile(values[0][k]))
                        for i in indices
                    )
                    for k in roster
                ]
                info[tier][name][typ] = {
                    "max_abs_p_median": median(shift),
                    "at_least_5": sum(x >= 5 for x in shift),
                    "at_least_10": sum(x >= 10 for x in shift),
                }
        # Directly recount mutually contradictory predictions, separately from agreement on all pairs.
        for day in range(5):
            snap = SCEN.index((day, 0))
            wins = changes = 0
            for x, y in combinations(roster.values(), 2):
                target = x["days"][day] - y["days"][day]
                diff = [u[snap] - v[snap] for u, v in zip(x["trials"], y["trials"])]
                if abs(target) < 1e-9 or min(map(abs, diff)) < 1e-9 or diff[0] * diff[-1] >= 0:
                    continue
                changes += 1
                wins += diff[0] * target > 0
            logged = result["leave_one_predictions"][day][0]["models"][0]
            assert (changes, wins) == (logged.get("versus_linear", 0), logged.get("wins", 0))
        assert result["models"]["现行"]["ab_cross"] == [36, 48, 13, 32][tier - 1]
    (HERE / "relative.json").write_text(
        json.dumps(info, indent=2, ensure_ascii=False) + "\n", encoding="utf8", newline="\n"
    )
    print(
        "OK:",
        len(data),
        "stages,",
        sum(r["n"] for r in records),
        "levels,",
        len(records) * len(MODELS) * len(SCEN),
        "projections",
    )


if __name__ == "__main__":
    from replay import require_snapshot
    require_snapshot()
    main()
