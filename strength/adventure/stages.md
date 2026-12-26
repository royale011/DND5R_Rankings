# 两项任务分别验收

[民兵获救与税站交付](../../docs/work-notes/2026-12-25-stages.md) · [互动试算](../../docs/weight-preview/volunteers.html) · [工作记录目录](../../docs/work-notes/stages-20261225/evidence.json)

[后续驻军复核](../../docs/work-notes/2026-12-25-garrison.md)重放两种安排下全部到站者，逐人核对内外驻军和两队的伤亡变化。见[执行程序](post_census.py)和[结果验收](post_report.py)。

[到站后重复测量](../../docs/work-notes/2026-12-26-score-spread.md)保留所有实际起点，原有契约和候选配比不变。[后段](all_arrivals.py)核对原开局、生命、人员、库存、付款和到站时刻。[分差](score_spread.py)同时记录两项各自取绝对值的读数和先合计每题净变化再取绝对值的读数。前者看各项本身的差异，后者保留同一题内的抵消。设想改用其他分值的结果只作诊断。

## 先认结果，再合成一题

[分项计算](outcome_shares.py)接受明确的受益人、预先选定的有理数份额、每人的实际结果和交付结果。每项取 `True`、`False` 或 `None`。三人占四分之一时，已确认部分是每人 1/12，交付 9/12。人员不能重复，不能缺名。需要前项才能完成末项时设 `linked=True`，不接受缺少前置凭据的交付。给[分段重放](repeated_scoring.py)的叶子保留上下界，默认不具备正式评分资格。计分程序在行动完成后读取结果，不给角色传入份额。

[现场重放](stages_patrol.py)沿用[前版](volunteers.md)的两批独立开局。读取当时的站位、装备、手牌和每个角色的实际状态。抵达前的每个人以 Yaris、Tilda、Ezkaar 的顺序占低到高三位。到站后按原姓名重新查出战者和死者，登记撤走的驻军。会面核对 Nor、其他生还者、清场、交付者、持石人和接手者。守军继续行动时只取实际执行的等待或回访一路。重复检查、备用分支和其他开局的生还者不能补入。

- `stand` 和 `respond` 分别为接战和危急时可撤。未到站沿用[已验收记录](../../docs/work-notes/volunteer-rescue-20261225/evidence.json)，所有到站场次从同一开局重走。山路人员、行动结果和原队交付逐条核对，没有只抽成功者。
- `missed` 单独测试山路无人及时介入。按原文第二轮、第三轮的死亡时点改变遇见时的人员情况，进军时钟多记三轮。沿用接战组的队形、敌人满状态与原开战骰序。没有补写这三轮中各自的移动，不能用它估计玩家会多常迟到，也不能推断所有复活方案均不可行。
- `defend` 从接战组改为持续协防。逐条确认两组到站前记录相同、实际部署的人相同。逐人比较只有一侧确认死亡的人数，分别列交付增加和失去。只扣回已确认的后续死亡是一种敏感性检查，不代表能把所有失联者当作平安。

## 表中各项

[证据](../../docs/work-notes/stages-20261225/evidence.json)登记原文、代码、旧记录与压缩数据的校验值。读取表时每次选一种量距、路线、行动方案和批次。合批与分批不能再次相加。下列各表都在[本次目录](../../docs/work-notes/stages-20261225/evidence.json)中。

- `groups.csv` 的 `n` 为全体开局，`first` 为山路获救人次，`losses`、`unresolved` 为山路确认死亡与未决。到站出战、后来死亡和交付场次中的后来死亡依次看 `exposed`、`laterLoss`、`laterDead`。冒险者 `saved`、`dead`、`open` 互斥。每列后缀 300 的量除以 `3 × n` 得百分数或百分点。`score` 计已核实的中途成果与交付，`prior` 指旧对照只要交付就满分，`keep` 指扣回后来遇难者。`delta` 为本队已确认部分减同场替补已确认部分。它不保证是最终净增的下界。保守的 `low` 和 `high` 取双方相反端点。没有观察到的交付一律放宽上界，不保证尚能执行。替补与自身的差额恒为零。
- `witness.csv` 每次交付一行，`rescued`、`roadDead`、`deployed`、`presentOrSafe`、`confirmedDead`、`fellLater` 按上述三位记录。最后一列只含后段新增死亡。`received` 是完成交付的冒险者席位，接收人始终是 Nor。`clock` 是山路阶段累计轮次。
- `trade.csv` 按相同入场比较持续协防与掩护。按人、按场、按原队分别列示。`earned`、`retained` 用 1/12 为单位，后缀 `Net` 再减替补的同项变化，换算成百分点要乘 100 再除以 `12 × 全部开局数`。`checkpoint.csv` 的 `order` 数两条路线交换先后的对数，`defenseVsCover` 数同一席改用持续协防后净增方向翻转的条数。后者在同一批、同一量距与份额下重复展示，不能按四行相加。`everyBatch` 要求两批两尺均同向。
- `sensitivity.csv` 以相同的 780 对参评路线比较等号之外的先后变化，是否出现平手另列。`paired.csv` 两项委托等份，巨像沿用[此前的两种取件分工](../../docs/work-notes/volunteer-exit-20261225/steps.csv.gz)。`delta编号` 除以 `6 × n` 是两题平均已确认净增的百分点。题位和正式发行所需的输入另见[重评范围](review-scope.md)。
- `motions.csv.gz` 分别将来迟及持续协防与接战组比较。`history.csv` 延续[同一套方向定义](volunteers.md)。`opposite-up` 是原数增加、替补增加更多，净差下降。死亡增加不代表表现变好。

## 四个反例与量距

完整下楼后，若 S4 出口被占，程序先登记相邻的楼梯落脚处。此前开启 S3 会从旧地板重建地图，擦掉 S4 的这个位置。现在只保留实际登记过的落脚格，核对门开前后都仅能一步五尺走到原出口。三个反例是开局 `3620410035` 的 24 号固定五尺、`3620410276` 的 23 号与 `3620410193` 的 18 号交替量距。另一次 `3620570021` 的 32 号交替量距有被迫停在同格的队员。保留原有停步记录、身体和占位，另找能实际往返的照护者。复核了耗时和首次苏醒前的余量。

两套量距全部重跑。固定斜格五尺若发生重大距离、范围或几何矛盾，隔离受影响整批，交替五尺、十尺通过同样检查后才回退。两套都错则停用结果、修复后重放。不以交付数量选择量距。这里的地图状态和占用问题已修复，两尺通过。

## 重建

在带有相应公开子模块的项目根目录运行。只验收已存的证据可执行第一段。

```bash
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1
python -B -m strength.adventure.stages_report
python -B -m strength.volunteer_choices
python -B -m unittest discover -s tests -p 'test_adventure_stages.py'
```

原生重放先按[人物卡准备说明](volunteers.md)准备 `$roles`，输出放在同步目录外的新目录中。按实际物理核心数设置工人数，每核最多一个工作线程。

```bash
w=$(mktemp -d /tmp/5r-stages-XXXXXXXX)
export TMPDIR="$w" PYTHONPATH="$PWD"
n=1
mkdir "$w/replays"
python -B -m strength.adventure.stages_patrol --extract "$w/input"
for arm in prior missed defend; do
  python -B -m strength.adventure.stages_patrol "$roles" "$w/replays/$arm" "$n" "$arm" "$w/input"
done
python -B -m strength.adventure.stages_report "$w/replays" "$w/tables"
python -B -m strength.adventure.stages_report "$w/tables"
```

NERO-FLOW 的 `20261225-stages` 缓存保留原生重放归档、版本及校验值，可从最后两条命令恢复。项目内留复核所需的压缩记录。验收包括 146 项 Python 测试、3 项目标测试、四份展开版和现行权重预览。离线页面在 320、390 和 1200 像素宽度各执行 4,428 组切换。
