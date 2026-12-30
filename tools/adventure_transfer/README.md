# 用既有记录检验替补队的进度能否帮助预测

[结果和限制](../../docs/work-notes/2026-12-30-team-gaps.md) · [输入、输出与分母](../../docs/work-notes/transfer-20261230/holdout.json) · [分析前列出的办法](design.md)

这里没有游戏执行器、开局生成器或计分写入口。脚本在 Python 3.12 下运行。回归和矩阵复核使用 NumPy 2.3.5，档案测试只用标准库。请按项目允许的物理核、内存和温度限制运行，下面是被监控的单核负载。保留独立输出目录。

```bash
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
study=tools/adventure_transfer
records=docs/work-notes
out=$(mktemp -d)
python -B "$study/holdout.py" "$records" "$out/primary"
python -B "$study/review_check.py" "$records" "$out/primary"
python -B "$study/neighbour.py" "$records" "$records/transfer-20261230/life-cells.json" "$out/supplement.json"
python -B -m unittest discover -s tests -p 'test_adventure_transfer.py'
```

- `gap_records.py` 核对每份输入证据及出发者、三人组、席序、角色和汇总。按历史版已有的短射程修正、驻守复核以及当时选择的岔口回访或原地等待处理。四批共 1,144 个不同的种子。巨像和民团按各题、各量距分开，不以相同种子推断不同版本的角色或后续相同。
- `earlier` 指用 947531、947561 预测 362041、362057。`confirm` 反向。每组搭档在每个历史批次各有一个观测。模型用历史第一批的输入预测历史第二批的差额，再用历史第二批输入预测历史第一批差额。合并估计一次，将历史两次输入各自的预测取均值。每组三人只有一个预测，比较对象是两个留出开局的平均差额。所有拟合均为单独的线性预测，不能解释成概率或职业强度分数。
- `class` 只含 13 个职业是否在组内。`total` 用两个受测位置和替补的历史确认交付指示，同一身份只保留一次。`both` 合用。`plus` 再加普通替补队本题历史进度。巨像分为 den、mouth、ready、acquired、departed。民团分为 patrol、arrived、clear、reach、attempt、back。再加历史 open、dead、slots、paid。部分是使用次数，未必等于尚可用的资源。旧表的 open、safe 与过门绑定，不提供全部脱险信息。
- 预处理只用历史批次。各列减均值、除总体标准差，排除常量。截距不惩罚。损失为均方误差加系数平方和乘 1/4。系数敏感性取 1/16 与 1，另看职业两两组合、仅加入进度、先从补充字段剔除职业和总成绩可线性解释的部分。用最小二乘独立验算主条件，目标批屏蔽所有非结果列，再调换结果验证预测摘要。浮点库及版本不同可能影响末位，表内计数和逐组误差可单独重算。
- `pair.csv.gz` 是压缩的 `pair.csv`。四列预测与 out1、out2 均用 1 表示完整任务。输出的 rmse、mae、bias 和波动量用百分点。均方根误差先按三人组求平均差额，再平方平均开方。选择数用固定预测的正负决定，恰好为零时各半。`review.csv` 的改善量为合用误差减追加分段误差。40 个位置的汇总只算曾有完整历史记录的 40 条路线，未将它们当作 40 个独立检验。分层剔除一类同伴的范围只在留出记录上重算误差，不重新训练。
- 只有两批时，`neighbour.py` 使用独立固定的邻组均值。只按已有一批的职业、总成绩和替补所在节点计算，再在另一批核对。巨像的节点取首次路径，交付使用实际接回下层与付费重试后的结果。民团使用已确认脱险和交付的分项。每种条件等额保留全部 286 组三人。找不到同阶段的邻组时退回只要求同一替补成绩，仍没有则用一般职业邻组。相同职业组合自己的先前观测不重复作为邻组。
- `life-cells.json` 仅含两批聚合后位置，按任务、组别和量距隔开，同一天的配法、续程与 d20 分支都已按原质量合回。读表时按文件中的 mass 除回，不能以这些整数计数代表样本量。可选地从同版保留的原始非公开运行目录核对导出，参数依次为工作笔记、[十三级治疗](../adventure_life/README.md#十三级两题把队友配法和救援选项分别接回)的 treated、巨像的 exits、again 以及全新的输出文件。

```bash
python -B "$study/read_carriers.py" "$records" "$trial/treated" "$trial/exits" "$trial/again" "$out/life-cells.json"
cmp "$out/life-cells.json" "$records/transfer-20261230/life-cells.json"
```

历史档和本轮治疗组只各自复算。分析不接触或改变正式分数及权重，结局未决的记录不解释为已证实失败。
