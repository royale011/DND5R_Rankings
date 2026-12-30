# 1A 复算分队与会合时间

[实测与判断](../../docs/work-notes/2026-12-21-convoy.md) · [切换分工](../../docs/weight-preview/convoy.html) · [逐批核验](../../docs/work-notes/convoy-20261221/evidence.json)

本轮接续[同一题内的两种顺序](priorities.md)。交货占 75%，希尔达活着回村占 25%。保留同一角色、种子、受测席、替补、量距和每个选择发生的先后。新动作只在外部装配的执行包中启用。

## 先做决定，再读结果

1. [取得信息](convoy_inputs.py)。从已校验的人员记录读取属性、熟练和法术准备。短休前先查当时是否还有治疗手段。此时已决定先送货，就不读未来的短休结果。得到短休后状态的队伍才能使用各人的新生命值、生命骰、剩余法术位、治愈真言支付资格和医疗包余量。向导、拖痕和口供分别记录。
2. [比较驾驶者](convoy_policy.py)。四人通过官道后才有机会分头行动。短休前已经决定送货的队伍仍然同行。未获得口供、拖痕或带路承诺时不主动分队。预留解开牛车的 120 秒、最多三秒起身、四小时路程和十分钟验收，来不及就在这一轮维持原计划。保留完整日程，允许刚好赶上关门。
3. 在第一种候选中，独自驾驶要超过 1 HP 且至少保留三分之一的生命，进洞的每人须超过半血，并有人能立即支付治愈真言。这个门槛是当前四人小队的试验条件。四个指定驾驶者都另有实跑，允许比较没有这项救急手段的后果。指定路线可能等到次日开门，主动分队不能靠预知有人保护自己过夜来决定。
4. 在合格者中依次比较留队后的条件。已知具体人质情报时先留更会交涉的人，没有向导时先留察觉和隐匿较强的人。再看三人中最低的剩余生命比例、能救急的人数、准备了魔法飞弹且还有法术位的人数、护甲等级之和、法术位、医疗包持有人、生命骰与生命值。仍然相同就看驾驶者的生命值。完全相同则不拆队。仅在这套已核对的职业和配法中试用，不能把魔法飞弹当成全职业通用标准。
5. [实际执行](convoy_edition.py)。先完成官道交锋、问话和休息。由选定队员主动[承诺并实际驾车](convoy_dispatch.js.inc)，其他人看到车已平安驶离再出发。第一分钟走 264 尺，剩余 11 英里加 5,016 尺走 14,340 秒，合计 12 英里。仍计上路前四小时行军。牛、车和货依次经过公路和村庄，核实本人仍可行动、巴森在场、营业时间以及完整移交。签收由同一会话内事先安排的事件完成，不能让驾驶者同时使用另一处的动作。
6. 进洞队保留原席位编号。只为现场人员分配先攻、占格、选目标、提供反应或治疗、检查能否继续。魔契师赶车时交涉者改由现场挑选。牧师离队要实际点火，不能继续借光亮术。游荡者离队时由在场者取刀，按其本人的敏捷结算，搬运者可以在场托住绳索。不转移医疗包。总账里仍会列出驾驶者持有的物品，使用时还须核对实际持有人和位置。分开记录经过时间、休息、剩余资源、进入 H6 与 H8、交出证物、释放和送回。
7. [路线核对](convoy_audit.py)和[批次核对](convoy_check.py)复查官道、两次请求、路口前后的付费和取骰、受伤与陷阱、战斗范围和井道行动。驾驶者单独进镇后，其生命值、生命骰和法术位不得被洞内事件改变。固定五尺出现实质量距冲突时按整批重新判定，只有交替五尺十尺通过才可切换。两者都有问题则隔离。方向变化本身不触发换尺。
8. [配对](convoy_balance.py)只在上述校验之后运行。四个岗位事先全部实跑，两队在各自已知条件下分别选。计算时只读取相应路线。额外动作没有额外票数。官道战败时完整保留原结果，不把多跑的指定路线算成新开场。常规候选和各项对照都没有修改正式榜单。

## 表格与单位

- `archive` 和 `repeat` 分别是上一轮原开局和新开局。每组的 `first` 和 `second` 各 128 个开场，合看记作 `all`。本轮没有另取一部新模组。一级是本章条件，二级为同阶对照。`full` 是法师队，`ref` 是普通替补队。内部的 `wizard` 代表被替换的第一席，在替补队中没有法师的法术。
- `profiles.csv`、`decisions.csv.gz` 给出职业、当时能读取的状态和每种约定下所选的行动。前面已决定交货的队伍没有使用短休后的读数。`observations.csv.gz` 保存四名驾驶者分别离队后的记录和执行指纹。`original.csv.gz` 列出四人当天追踪时的个人去向，按受测席、牧师、魔契师、游荡者排列，S、D、U 依次为确认脱险、死亡、安危未决。
- `teams.csv` 统计场次和人次。`paired.csv` 为同组法师队减去替补队，差额以百分点表示。已确认部分、外界限、两队在相同目标上假定相同后续完成比例的敏感性分析，均沿用[上一轮公式](priorities.md)。脱险与死亡各除以相应人数，确认死亡增加为正。`own` 和 `others` 分开看受测席和另三名队友。未给生还额外配分。
- `roles.csv` 只看双方都分队的开局。两队都按法师队的岗位安排，再都按替补队的安排，分别记作 `fullPlan` 与 `refPlan`。`seat2` 为两者之和，`decision2` 为实际差额两倍扣除前者。两项均以两倍的任务单位记录，交货三个单位，护送一个。`portions.csv` 将 256 对开局分成四个互斥组，每组对整题差额变化的贡献为 `swing × 25 ÷ 256`，相加还原整题。
- `transitions.csv` 是从原自主选择切换至另一种选择时，同队同场实际改为分队的结果。分开列原本当天追踪与原本过夜的开局。`branches.csv` 则让所有选择分队的开局都改跑四人当天追踪。`othersSafe` 和 `threeSafe` 分别指两张表里[扣除驾驶者后同三个人](convoy_follow.py)脱险人次的变化。两张表分母可能不同。
- `assignments.csv` 列出第一种候选的实际岗位。`endpoints.csv` 只统计已经分开的进洞队。停止行动时无人有正生命值、后来恢复、最终脱险分别核验。`windows.csv.gz` 检查司机能否到场。[最早抵达](convoy_changes.py)假定签收后不再耽搁，已经知道路，走完所需路程。司机当天行军用尽，按本题规则先休息。另一列 `noRestApproach` 假设签收后省略全部休息，直接按普通步速回到洞口，仅用于排查时间冲突，没有给出强行军成功、即时获知消息或解围的结果。
- `changes.csv` 与 `history.csv` 记录各队绝对分和净增的方向，完全相同的执行相抵。`spell-check.csv` 与 `spell-use.csv.gz` 核查魔契师送货时法师的用槽时机，另列法师送货时魔契师的表现。[专项程序](convoy_reserve.py)只改变 H6 有一格余量时是否主动用魔法飞弹，不触碰官道、护盾术和进入 H8 后的选择。

## 复算

先完成[委托顺序验证](priorities.md)，沿用同样的外部目录、运行函数、环境变量、每个物理核仅用一个硬件线程的限制和已声明的 `n`。在同步目录外重新装配和运行。下列步骤用新目录，已有批次只有输入相符才可复用。

```bash
d="$w/convoy"
mkdir -p "$d"
for src in repeat archive
do
  for level in 1 2
  do
    run_adventure_module convoy_runs "$w/junction/clock" "$d/routes" "$n" "$src" "$level" 0
  done
done
run_adventure_module convoy_check "$d/routes" "$d/checked" "$w/junction" "$w/priorities"
run_adventure_module convoy_follow "$w/junction" "$w/wagon" "$w/priorities" "$d/people"
run_adventure_module convoy_control "$w/junction/clock" "$w/priorities/hold" "$d/routes" "$d/without" "$n"
run_adventure_module convoy_report "$d/routes" "$d/checked" "$w/junction" "$w/priorities" "$d/without" "$d/people" "$d/out"
run_adventure_module convoy_reserve "$d/routes" "$d/keep" "$n"
run_adventure_module convoy_slots "$d/routes" "$d/keep" "$w/junction" "$w/priorities" "$d/out"
diff -qr "$d/out" docs/work-notes/convoy-20261221
python -B -m strength.convoy_view
python -B -m unittest test_convoy
```

不同运行环境的压缩文件字节可能有差异。随附测试会从发布的逐场记录重建汇总再核对。完整原始轨迹和程序缓存在同步目录外。
