# 一次可观察的巨像分工决定

[结论](../../../docs/work-notes/2026-12-30-field-choice.md) · [事前约定](plan.md) · [已有的 16 种分工](../discovery/README.md)

仅用原 78 个开局和同一判定时刻。没有改变正式执行器、上游准备、后续动作、骰流、配法、评分或题目。单个受保护物理核，Python 3.12，原程序与留档对应 `03adc051`。以下指令在项目根作为受保护负载运行，输出保留在同步区域外。

## 从公开资料独立重做选择

`individual.json.gz` 同时含有输入和结局，先只导出 `inputs`。选择程序独立运行，读不到职业、参评位置、旧方案、开局号或结果。每名成员的 `side` 是会合前在井口横轴上的实际位置。位置决定平局，不用数组插入顺序。重新排列四人和候选的回归见[测试](../../../tests/test_adventure_field_choice.py)。

```bash
set -eu
out=$(mktemp -d)
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1 DND5R_SOURCE_ONLY_ROSTER=1
export PYTHONPATH="$PWD/tools/adventure_assignment/discovery:$PWD/tools/adventure_assignment:$PWD"
export TMPDIR="$out"
lab=tools/adventure_assignment/policy
records=docs/work-notes/field-choice-20261230
python -B - "$records" "$out" <<'PY'
from pathlib import Path
import gzip, json, sys
from strength.adventure.validation import encode
src, dst = map(Path, sys.argv[1:])
rows = json.loads(gzip.decompress((src / "individual.json.gz").read_bytes()))
(dst / "inputs.json").write_bytes(encode([v["inputs"] for v in rows]))
PY
python -IB "$lab/choice.py" "$out/inputs.json" "$out/selected.json"
cmp "$out/selected.json" "$records/selected.json"
python -B -m unittest discover -s tests -p 'test_adventure_field_choice.py'
```

## 从卡和原始回执复算

需要经过上一轮核对的人物库 `ROLES`、`requests.json`、原分工 `choice.tar` 与抽查归档 `discovery.tar`。签收目录为包内的 `life/picksearch/live3`。完整原件保留在本地。上一步足以重做分工和公开证据核验，但不能代替从原卡绑定现场。

```bash
python -B "$lab/before.py" "$ROLES" "$REQUESTS" "$out/observation"
python -IB "$lab/choice.py" "$out/observation/seen.json" "$out/observation/selected.json"
cmp "$records/selected.json" "$out/observation/selected.json"
python -B "$lab/verify_policy.py" "$DISCOVERY" "$ARCHIVE" "$out/observation" "$out/result"
for name in comparison.json contrasts.json individual.json.gz; do
    cmp "$records/$name" "$out/result/$name"
done
python -B "$lab/time_choice.py" "$out/observation" "$out/times.json"
```

- `before.py` 只补到支付绳索准备和激励之后，禁止调用原先自动交接和后程执行。来源和补充解释留在 `source.json`，与 `seen.json` 分开。`choice.py` 先封存选择。更换假设须另立试验，原签名不随结果变更。
- `verify_policy.py` 对照前段摘要与已付费用，读回所有 2,496 条，与旧快手的逐场物理记录逐一配对。汇总中 `fast` 是旧快手，`chosen` 是现场选择。`more` 和 `less` 只比较确认交付。人员分别统计为 `through` 过门、`outside` 已脱险未过门、`unknown` 安危未决、`dead` 死亡。每个前缀的 `People` 是人数，`Used` 是分工点以后耗槽次数，`Total` 是全程耗槽次数，`Left` 是末尾各环位个数之和。不同环位价值不可互换。死亡者与未决者的余额绝不能当成已经归队的资源。
- `individual.json.gz` 的 `plan` 是第二块保管人、第三块首选、交接额外轮数。席号从零起，`actual` 是实际最先取到第三块的人，负一表示无人。`clock` 是交接前、交接后和记录结束的时点。`people` 每人依次为状态、选择前和结束时的分环余额、选择前和结束时的累计耗槽次数。`casts` 只列分工以后的时点、施法者、法术和实付环位。`contrasts.json` 另存 238 全部方案和 156 两条反例。这些对照不增加出发数。
- `time_choice.py` 交替执行 12 轮，只计同一批角色信息上的选择，不读取胜负。`timing.json` 区分首次封存、补齐证据后的复核、热态选择、文件开销与监控等待。
