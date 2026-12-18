# 模组题材、法术书与平常准备的对照

[先看结论和例子](../2026-12-18-module-context.md) · [任务净增](daily.csv) · [比较换序](grid.csv) · [分项](scores.csv) · [原始数据与脚本的指纹](report.json)

工作基线为 `6dd6edbc5c0b203349ce0af3dcc25655a92bb984`，使用 [5etools-src](../../../5etools-src) 的 `59e39df`。脚本只服务这次对照。原始数据为同场比较汇总和实际支付计数，不含逐骰重放。以下文件均不供榜单生成程序读取。

## 读数

- `order=lock` 是正文的补位顺序。先取已经入书、未准备的敲击术，再取秘法眼。`eye` 将两者对调。两次均从每一级原有选择重新核对，所有普通准备位确实填满。每种顺序覆盖 113 张缺位卡。侦察卡其中 23 张还要另测常备魔法飞弹，故有 136 个需要重跑的配置。两种顺序合计 272 个，去重后实际重跑 212 个。`legacy` 留作对照，沿用上轮本来有空位的配置，检验魔法飞弹时能直接补一格就不换出通晓语言。
- `daily.csv` 里 `mixed` 是混合型法术书，`scout` 是备通晓语言的侦察书，`missile` 是同书调整一格。`team` 的 `mixed` 则指混合队。`level=0` 为本阶全部等级的平均，不能当作原作等级。`first` 是两批各 256 次，`next` 是另两批各 512 次。每一批内角色、队伍、外部条件和替补对应。分支会改变后续用骰，不能保证每个事件的掷骰都一样。新批次只核冒险日，不算一次新的跨路线综合评测。
- `scores.csv` 和 `grid.csv` 用原来的两批结果。对每个法师子职，设 p 为劫案中侦察书份额，其他四题保持 25%。设 q 为侦察书内部通常准备魔法飞弹的份额。四个端点 `base / heist / slot / both` 对应 (25%, 0)、(50%, 0)、(25%, 100%)、(50%, 100%)。每题给十分之一权重，现场岗位占 22%，其书目占比取五题平均。其他项未加入。先按每题分支算再合计，与按整体占比加上各题差异调整的算法互相核验。
- `batch=0` 合看原两批。现场岗位沿用[交叉选人](../../../strength/function/core.py)，在另一批决定谁接手，回到本批结算。部署倾向在题目开始前确定。改变配法会重新执行岗位，不在任务结束后挑最高分。
- `slotFlips` 始终保持 p 为 25%，比较 q 从零到当前值。`heistFlips` 固定当前 q，比较 p 从 25% 到 50%。二者不能相加。同一批内严格从领先变落后或反向才算换序，绝对差不超过 0.00000001 当作相等。`anyCorner` 数四个端点中既有正又有负的配对。此处两项比例按同一规则用于所有子职，差值对每一项分别呈线性，端点给出这个范围内的界限。`tieOrFlip` 还包括可能持平的配对。没有在这两个范围之外推断结果。
- [其他职业](spells.csv)按左减右列出任务成绩差。诗人是两条[完整成长记录](../../../strength/adventure/bard_study.md)。其他职业用相同级别的首份合法职业模板。法术名称表示原带或换入，`omit` 表示让出该法术的位置给同一候选。德鲁伊换入疗伤术，游侠换入援助术，牧师换入强化属性。两边都从同一初始卡分别变化，至多一格，不代表能在两个终点间直接换一格。普通准备不限制已核实的独立授予。`oraclePP` 仅展示事后逐题挑较优与事先只挑一种的差异。支付数见 [costs.csv](costs.csv)。
- [武器和弹药](arms.csv)沿用同起点 [support 配法](../../../strength/adventure/portfolios.md)。两边都带 40 支箭的条件下按三种武器路线比较。弹药另外看 40 减 20、60 减 40。只列冒险日分量，不重算 DPR。

## 复算

在项目根目录使用已配置的 Python 和 Node。生成物始终放在同步区外。第一段只需读取已保存的汇总。临时目录每次新建，避免混用旧观察。

```bash
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD"
d=docs/work-notes/module-context-20261218
w=$(mktemp -d /tmp/5r-context.XXXXXXXX)
python -B "$d/measure.py" "$d" "$w/tables"
diff "$d/report.json" "$w/tables/report.json"
```

[report.json](report.json)保存了 Python 与 Node 的版本。版本不同时分别核对输入和产物指纹。复算目录另含 `sensitivity.csv` 的每对临界点、`one.csv` 的鹰眼术材料对照、`adjusted.csv` 的旧卡单格变化、`levels.csv` 的逐级差值。其余 `wizard.csv`、`pairs.csv`、`routes.csv` 是未补位时的诊断，主要比较固定现场权重不动时的冒险日差异。只有 `full72` 同步调整现场岗位书目份额。按各任务成绩事后分配份额的上下限只用于压力测试。

从原人物生成程序重新模拟时，外部工作目录要有独立空间。并发数不超过本机可用物理核心数。这里按顺序执行，`module_runs.py` 创建初始目录，其他步骤复用已核过的输入。

```bash
workers=8
for step in module_runs book_runs focus_runs field_runs fill_runs
do
  python -B "$d/$step.py" "$w/run" "$workers" || exit 1
done
python -B "$d/measure.py" "$w/run" "$w/replayed"
diff "$w/tables/report.json" "$w/replayed/report.json"
```

五个步骤分别保留 `panel.json.gz`、`books.json.gz`、`focus.json.gz`、`field.json.gz` 和 `filled.json.gz`。法师沿用[原书目程序](../../../strength/adventure/career_wizard.py)重建，合并重复卡时按实际份额折回。总共 400 张低阶原卡，200 张侦察卡改备，另有 21 张已入书的火球术或蛛网术对照，后两种不进入比例试算。鹰眼术无材料对照覆盖原先 471 份第二阶段配置，只阻断受测法师该项支付。没有将后续补位的效果重复累加。

本次核对了 400 份初始卡每份 20 项原始任务结果、128 组诗人原始五日均分、两队替补与现场岗位输入、法术来源与成长记录，并复算所有汇总。新增开场只能检查数值能否重现。选魔法飞弹做对照是在观察到差异以后，因此这里没有验证玩家偏好或在陌生模组中的预测能力。
