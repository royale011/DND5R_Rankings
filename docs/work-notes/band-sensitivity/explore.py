"""Embed only the reviewed trial data. The page has no network dependency."""

import json
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
data = json.loads((HERE / "audit.json").read_bytes())
data["notes"] = [
    "正式标准保持原样。主档按方案 E 的线性分查固定同阶 P，EX 单独判定。",
    "四阶都将分数线对应的 P 下限改为 20、40、50、60、67、73、80、87、93，便于记忆。",
    "只调 B+、A、A+、S、S+ 的下限。每条在原线附近 2 个百分位点内找跨线数加换档数最小的位置，跨线至少少 5 项才移动。",
    "同一个选择办法，允许 D/C、C/B、B+/A-、A+/S- 四条大档边界一起移动。",
    "所有线都可在原线附近 2 个百分位点内移动，按各线跨线数最少选取。这个试验未惩罚换档，容易过度适配。",
]
for t in data["tiers"]:
    rows = t["rows"]
    t["conflicts"] = [
        [i, j]
        for i, j in combinations(range(len(rows)), 2)
        if (rows[i]["scores"][1] - rows[j]["scores"][1]) * (rows[i]["scores"][2] - rows[j]["scores"][2]) < 0
    ]
    assert len(t["conflicts"]) == t["flips"]
    for rec in t["stats"]:
        rec.pop("folds")
    t.pop("robustness")
payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
html = (HERE / "explore.template.html").read_text("utf8")
assert html.count("@@DATA@@") == 1
(HERE / "explore.html").write_text(html.replace("@@DATA@@", payload), encoding="utf8", newline="\n")
