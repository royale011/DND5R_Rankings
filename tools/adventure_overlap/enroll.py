"""Reuse signed numerical inputs only after all 292 archived references agree."""

import lzma, json, shutil, sys
from pathlib import Path
from strength.storage import ROOT
from strength.adventure.validation import encode
from strength.adventure.chain_catalog import require


def enroll(out):
    require(
        out.is_dir()
        and out.resolve().is_relative_to("/tmp")
        and not out.resolve().is_relative_to(ROOT),
        "isolate receipts",
    )
    data = ROOT / "docs/work-notes/native-20261229/short.json.xz"
    record = json.loads(lzma.decompress(data.read_bytes()))["C"]
    rows = list(record.values())
    require(
        len(rows) == 2
        and all(
            rows[0][key] == rows[1][key] for key in ("answers", "hashes", "kernel")
        ),
        "historical clocks",
    )
    controls = dict(
        devices=[q["devices"][q["chosen"]] for q in rows],
        kernel=rows[0]["kernel"],
        answers=rows[0]["answers"],
        batchEstimateNS=max(
            sum(v[3] for v in q["periods"] if v[1] == "gpu") // 1024 for q in rows
        ),
    )
    (out / "controls.json").write_bytes(encode(controls))
    trial = ROOT / "docs/work-notes/overlap-20261229/timings.json.xz"
    if trial.exists():
        fresh = json.loads(lzma.decompress(trial.read_bytes()))["boot"]["followup"]
        rows = [
            dict(backend=key, cores=r["cores"], kernel=r["kernel"], rows=r["rows"])
            for key, r in zip(
                ("amd", "nvidia"), (fresh["linux16"], fresh["windows8"]), strict=True
            )
        ]
        (out / "calibration.json").write_bytes(encode(rows))
    for k in ("cold.py", "handoff.py", "dispatch_ready.py"):
        shutil.copyfile(Path(__file__).with_name(k), out / k)


if __name__ == "__main__":
    enroll(Path(sys.argv[1]))
