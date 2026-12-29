"""Analyze measured modes. No remote deployment, no inferred speed on unsupported jobs."""

import json, lzma, sys
from pathlib import Path
from statistics import median

if __package__:
    from .routing import scope, allocate, qualify, Offer
    from .report import HOSTS, table, verify, js
else:
    from routing import scope, allocate, qualify, Offer
    from report import HOSTS, table, verify, js


def pack(src, folder):
    data = {
        k: js(src / f"joint-{host}.json")
        for k, host in zip(HOSTS, ("flow", "pc"), strict=True)
    }
    data["before"] = js(src / "joint/prior.json")
    raw = json.dumps(data, separators=(",", ":"), sort_keys=True, allow_nan=False)
    verify(
        all(
            t not in raw.lower()
            for t in ["/tmp/", "/home/", "users", "nero-", "homebrew", "ssh"]
        ),
        "local material",
    )
    with (folder / "gpu.json.xz").open("xb") as f:
        f.write(lzma.compress(raw.encode("ascii")))


def choice(report, host, key, samples, stamp):
    evaluation = qualify(samples)
    gpu = evaluation["pick"]
    v = report["devices"][report["chosen"]]
    models = {}
    modes = {}
    for method, cost in evaluation["wallMS"].items():
        tag = scope(
            v[:2],
            v[2:],
            report["kernel"],
            key,
            [
                report["cores"],
                report["flags"],
                report["compiler"],
                report["platform"],
                report["profiles"],
            ],
            stamp,
        )
        models[host, method] = dict(
            scope=tag, passed=method in ("cpu", gpu), wallMS=cost
        )
        modes[method] = Offer(
            host,
            method,
            tag,
            0,
            0,
            report["setupGpuMS"] + report["enumerateMS"] if method != "cpu" else 0,
            method == "cpu",
            True,
            True,
        )
    base = modes.pop("cpu")
    cold = allocate(base, modes.values(), models)[0].mode
    return evaluation["pick"], evaluation["reason"], cold


def analyze(folder, target):
    data = json.loads(lzma.decompress((folder / "gpu.json.xz").read_bytes()))
    earlier = data["before"]
    count = earlier["coverage"]
    verify(
        len(count) == 7
        and (
            sum(t["rows"] for t in count),
            sum(t["attacks"] for t in count),
            sum(t["analytical"] for t in count),
            sum(t["accepted"] for t in count),
        )
        == (189, 167, 7, 15),
        "different input tickets",
    )
    outputs = []
    mixed = []
    seen = {}
    for host in HOSTS:
        r = data[host]
        devices = r["devices"]
        verify(
            r["rankEligible"] is False
            and r["allowOfficial"] is False
            and 0 <= r["chosen"] < len(devices),
            "not a research run",
        )
        verify(
            r["profiles"] == data[HOSTS[0]]["profiles"]
            and r["kernel"] == data[HOSTS[0]]["kernel"]
            and len(r["proof"]) == 13,
            "different device trial",
        )
        verify(
            r["proof"]["real-8192"]["frame"]
            == "a149fc679f38eb4d025fa83d95f24dc268f6e2b6fa9c41546f2480823bfc456d"
            and r["proof"]["real-8192"]["raw"]
            == "09193780c35f1b03dbef030413274435468b1190fa9e971cf2bd7d1db57f2de8",
            "changed archived integer result",
        )
        for name, proof in sorted(r["proof"].items()):
            identity = (proof["raw"], proof["frame"], proof["jobs"], proof["trials"])
            verify(
                seen.setdefault(name, identity) == identity, "different dice or output"
            )
            stats = {}
            columns = {}
            for mode in ("cpu", "gpu"):
                rows = [a for a in r["records"] if a[0] == name and a[2] == mode]
                verify(
                    [v[1] for v in rows] == list(range(8))
                    and all(abs(sum(x[3:6]) - x[6]) < 1e-6 for x in rows),
                    "clock changed",
                )
                stats[mode] = [dict(totalMS=x[6], verified=True) for x in rows]
                for i, label in enumerate(
                    ("PackMS", "ExecuteAndReadMS", "VerifyMS", "TotalMS"), 3
                ):
                    columns[mode + label] = round(median(v[i] for v in rows), 5)
            warm, why, cold = choice(r, host, name, stats, identity)
            outputs.append(
                dict(
                    host=host,
                    case=name,
                    jobs=proof["jobs"],
                    trials=proof["trials"],
                    **columns,
                    hot=warm,
                    reason=why,
                    cold=cold,
                    rankEligible=False,
                )
            )
        if "mixture" not in r:
            continue
        m = r["mixture"]
        verify(
            len(m["segments"]) == 6 and len({v[-1] for v in m["segments"]}) == 1,
            "sustained runs differ",
        )
        for stage, series, keys, repeats in m["cases"]:
            rows = [v for v in m["records"] if v["stage"] == stage]
            verify(
                len(rows) == 32
                and len({x["proof"] for x in rows}) == 1
                and all(
                    x["packets"] == len(keys) * repeats
                    and x["peakQueue"] <= 2
                    and x["cases"] == (232 if series == "all" else 36)
                    for x in rows
                ),
                "different workload",
            )
            samples = {
                key: [dict(row, verified=True) for row in rows if row["mode"] == key]
                for key in ("cpu", "sequential", "reserve", "share")
            }
            verify(
                all(
                    [x["round"] for x in z] == list(range(8)) for z in samples.values()
                ),
                "missing comparison",
            )
            warm, why, cold = choice(
                r, host, stage, samples, [rows[0]["proof"], series, keys, repeats]
            )
            for mode, vals in samples.items():
                mixed.append(
                    dict(
                        stage=stage,
                        cases=rows[0]["cases"],
                        diceRequests=rows[0]["packets"],
                        mode=mode,
                        cores=vals[0]["cpuCores"],
                        **{
                            k: round(median(x[k] for x in vals), 4)
                            for k in ("sceneMS", "diceMS", "finalMS", "totalMS")
                        },
                        hot=warm,
                        reason=why,
                        cold=cold,
                        rankEligible=False,
                    )
                )
    target.mkdir(exist_ok=True, parents=True)
    table(target / "devices.csv", outputs)
    table(target / "mixed.csv", mixed)


if __name__ == "__main__":
    analyze(*map(Path, sys.argv[1:3]))
