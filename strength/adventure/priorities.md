# 复算 1A 的题内等份与单人交付

[比较结果](../../docs/work-notes/2026-12-21-priorities.md) · [调节比例](../../docs/weight-preview/priorities.html) · [等份验证清单](../../docs/work-notes/priorities-20261221/evidence.json) · [驾驶者凭据](../../docs/work-notes/priorities-20261221/driver.json)

只验证项目预设的委托顺序。现行排名、冒险日配比和职业文章不读这里的试算结果。

## 计算单位

1. [沿用路口执行包](junction.md)。保留上一轮的两段种子，复跑使用 146221001 和 148221001 开始的两段，各连续 128 个。每个开场都跑一、二级、两套量距、两队和两种共同顺序。在同一开场内配对，不把不同量距或不同顺序视为独立开场。
2. [执行](priority_runs.py)读取已核验的分地点生命骰版本，锁定受测席和普通替补的输入。[审核](priority_audit.py)核实官道战斗、口供、带路与受伤。2,048 次读路口状态只用于校验选择，不能增加样本。常规决策中只要一队可能需要过夜，就为同级、同开场两队与两套量距补齐有资格的过夜路线。官道战败保留原状。新开局实际执行 4,096 条指定顺序、264 条过夜路线。
3. [汇总](priority_balance.py)以每队每场签收记三个单位、活着送回人质记一个单位。设同一顺序下两队累计相差 D 个单位，共 N 个开场，差额为 25D/N 个百分点。逐场等份与先在同序内配对再等份须相等。只有指定要求参与。未决、早救、伤亡和安危未决均独立保留。相同开场在分岔前就战败，也不能因两种安排下的轨迹相同就删除一项。重复同一条输入不增加份额，缺少一队、冲突或未审查的标签会中止。
4. [查停止时点](priority_stops.py)按完整执行指纹读取实际最后一步。确认签收、确认失败和未决相加等于开场数。行动停止时无人有正生命值，和观察期结束时有人恢复正生命值，可以同时成立。两项都不等于实际返回村庄。
5. [交货对照](priority_driver.py)保留四人参与官道伏击，只在路口前往凡达林的这一段改变同行者。起身代价只看驾驶者，路上四小时，保持原有八小时行军上限。用[原会话](priority_driver.js.inc)取得签收记录，检查牛、车、货的实际保管权。任务引擎在观察期关闭前返回未决，因此先保留签收时的记录，再等到观察期结束仅核验货物项。没有继续模拟其余三人进洞，也不将等待解释为安全休整。[复核](priority_driver_report.py)比对相同伏击、骰序前缀、人员健康和原四人路线的首次接触。
6. 固定斜格五尺为默认，五尺十尺交替作对照。整批由既有量距核对程序判定。前者出现实质几何冲突时，核对后者并整批切换。后者也不自洽则隔离，不按得分择尺。单人送货沿用同一段官道，后续走既定公路，没有增加格图判定。此轮六组新路线的几何检查无冲突。
7. [跨题核对](priority_report.py)重读 1B 的队伍试验记录与实际赠礼，不将两种法师护甲条件共用的替补样本当作两批开局。[3B 分队](priority_delivery.mjs)从开场重新读取装备、变更准备和出发，逐笔检查粮包、药品或治疗和收件时刻。诊所已停止收件且尚未出发时，不再启动最后一段无效行程。若已经在路上则保留迟到时刻。

## 读表

- `teams.csv` 是各队的原始次数。`full` 与 `ref` 分别为法师队和普通替补队。`deliver` 和 `pursue` 是共同约定的顺序，`regular-unknown` 表示没有可靠的额外伤情消息，由两队自主选择。原开局记为 `archive`，新开局为 `repeat`。每组的 `first` 和 `second` 合成 `all`。
- `points.csv` 中两队已确认部分为百分数，差额为百分点。`low` 在差额中扣除替补队的未决份额，`high` 加上法师队的未决份额。`sharedLow` 与 `sharedHigh` 改为两队对同种目标、同种顺序的未决部分使用相同完成比例，分别取端点。均未拟合概率。`road` 与 `both` 依是否有一队没能通过官道分组，各除以全部开场数。
- `sensitivity.csv` 的 `rescue50` 是两种要求各半，`maxShift` 为等份移动至任一端点的最大幅度。`falseVotes` 为原开局误算过夜对照的示范，不用于新开局。`common` 与 `choice` 沿用[实际选择互换](junction.md)的对称分解。`decisions.csv` 按两队实际决定分组，另列同一批开场在指定顺序下的结果。分组用于解释，不按后续行为挑选参评样本。
- `changes.csv` 用原始单位记录切换做法时的变化。两边引用同一次执行的部分相抵，其他未决保留。`history.csv` 追加当次没有在前轮记过的比较。`allocation.csv` 复查所有题位的阶内份额。没有改变已发布的正式题卡。
- `repeat.csv.gz` 按开场保存新结果，含从当时状态选用已有执行的自主组。`stops.csv.gz` 按执行指纹保存新旧两批的停止快照。`exposure.csv` 分地点统计，`cargoNoActor` 是货物未决且停止时无人有正生命值的次数，`cargoLater` 是其中观察期末有人有正生命值的次数。
- `driver.csv` 仅限一级。秒数从伏击起算。`receipt` 为单人签收，`wholeReceipt` 为全队签收，`pursuitH6`、`pursuitActor`、`pursuitTarget` 是同开场走四人追踪路线时抵达 H6 的时刻和魔契师的交战记录。未跑三人救援，表中没有分队总分。`rescue.csv` 和 `supply.csv` 是 1B 与 3B 的分项对照。

## 重新生成

先按[路口重放](junction.md)运行至完成分地点取骰，沿用外部工作目录 `w`、物理核心数 `n`、环境变量和函数。使用新的外部输出目录，核验后仅把公开表格和清单保存在项目里。

```bash
v="$w/priorities"
mkdir -p "$v"
run_adventure_module priority_runs "$w/junction/clock" "$v/hold" "$n" "$w/junction/day/probe"
run_adventure_module priority_audit "$v/hold" "$v/checked"
run_adventure_module priority_stops "$w/wagon" "$w/junction" "$v/hold" "$v/checked"
supply=$(run_adventure_module plague_edition --work "$v/supplies" | tail -n 1)
run_adventure_module priority_report "$v/checked" "$supply" "$v/out"
run_adventure_module priority_driver "$w/junction/clock" "$v/one" "$n"
run_adventure_module priority_driver_report "$v/one" "$w/junction/clock" "$w/wagon/hauls" "$v/hold" "$v/out"
diff -qr "$v/out" docs/work-notes/priorities-20261221
python -B -m strength.priorities_view
python -B -m unittest test_priorities test_junction test_wagon
```

Python 和压缩库版本不同可能影响压缩文件字节。核验实际表格时可用随附测试从逐场内容重建各项汇总。不要混用其他版本的声明与结果。
