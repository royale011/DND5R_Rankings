# 税站等待与工坊接触的复算

[评测记录](../../docs/work-notes/2026-12-20-afterguard.md) · [切换队伍、时限与进门安排](../../docs/weight-preview/afterguard.html) · [输入](afterguard_sources.json) · [验收](../../docs/work-notes/afterguard-20261220/audit.json)

## 先核已有结果

在仓库根目录运行，使用项目固定的资料子模块。验收会核对原文对象、前序程序、全部表格和页面。只有核准的观察结果可以进入这张试算页。

```bash
export PYTHONPATH="$PWD:$PWD/tests" PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
python -B -m unittest test_afterguard test_sortie test_relief test_adventure_grid test_review_skill_bundles
python -B -m strength.afterguard_view
python -B -m strength.sortie_view
python -B tools/build_review_skill_bundles.py --check
```

## 从已签收的开场重跑

先按[上一次税站重放](sortie.md#从上轮原始开场重放)准备九个输入路径组成的 Bash 数组 `args`，以及 `earlier/fort` 和 `a/verified`。按[工坊接应复算](relief.md#输入和运行)准备 `base`，保留工坊程序的同级依赖包。所有运行目录留在仓库和同步目录外。并发数取实际空闲的物理核心数量，上限为 16。项目调度器每个物理核心只用一个线程。

```bash
set -eu
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
o=$(mktemp -d /tmp/5r-afterguard.XXXXXXXX)
fort="$earlier/fort"
resumed="$a/verified"
python -B -m strength.adventure.afterguard_cases "${args[@]}" "$fort" "$resumed" "$o/selection"
python -B -m strength.adventure.afterguard_trials "${args[@]}" "$o/selection" "$o/prefix" "$workers"
for group in base other; do
  python -B -m strength.adventure.afterguard_combat select "$group" "${args[@]}" "$fort" "$o/selection-$group"
  python -B -m strength.adventure.afterguard_combat "${args[@]}" "$o/selection-$group" "$o/$group" "$workers"
done
python -B -m strength.adventure.afterguard_join "${args[@]}" "$fort" "$resumed" "$o/prefix" "$o" "$o/merged"
python -B -m strength.adventure.afterguard_trials "${args[@]}" "$o/merged" "$o/follow" "$workers"
mkdir "$o/bounded"
python -B -m strength.adventure.afterguard_care "${args[@]}" "$o/merged" "$o/bounded" "$workers"
python -B -m strength.adventure.afterguard_stage "${args[@]}" "$o/bounded" "$workers"
python -B -m strength.adventure.afterguard_distinct "${args[@]}" "$fort" "$o/merged" "$o" "$workers"
python -B -m strength.adventure.recontact_trials "$base" "$o/scene" "$workers"
python -B -m strength.adventure.recontact_early "$base" "$o/early" "$workers" now
python -B -m strength.adventure.recontact_early "$base" "$o/oneRound" "$workers" one
python -B -m strength.adventure.afterguard_report "${args[@]}" "$o/prefix" "$o/follow" "$o/merged" "$o/scene" "$o/results"
diff -qr "$o/results" docs/work-notes/afterguard-20261220
```

`base` 包含本职、具名构筑和替补，`other` 包含子职。可按不同开场分机计算，完整保留每个开场的身份与量距。合并前检查原记录的三元组「开场、名册下标、量距」不重不漏，按整行排序写回 `sums.json`。本次只使用 NERO-FLOW。汇总要在 `merged` 同级找到 `distinct` 和 `bounded/care`，在 `scene` 同级找到 `early` 与 `oneRound`。

## 每项数据能回答什么

| 文件 | 对照内容 |
| --- | --- |
| `roster.csv.gz` 和 `batches.csv.gz` | 每条路线分别保留 572 场和两批各 286 场。`team` 是四人确认脱险总人次，`personal` 是待测席，`others` 是其余三席。`open` 表示安危未决。`joined` 是实际结盟。后缀 `Net` 表示同条件下减去替补。 |
| `events.csv.gz` | 仅已清场的记录。时间是六秒一轮。`clear` 清场，`ready` 结清急救，`action` 开始送件，`finish` 实际交付。负时刻表示未发生。`timeline` 逐人列出席位、最后稳定轮、d4 点数、应醒轮、是否沿用旧骰。`care` 是逐个往返、各看护一轮的用时上界。 |
| `rest.csv.gz` 和 `following.csv` | 前者只核对等待时的整小时空档，后者另列长休后有条件回访的 103 条记录。均不改当日资源。`possible` 是有空档的席位掩码，`availableRounds` 按席位给空档轮数。 |
| `care.csv.gz` | 仅列 Nor 需要自然苏醒的留场对照。`hours` 为零是一开始能治就治的可行性对照。已有时限时，`lead` 为零、10 或 20 是有把握就开始、还剩一分钟或还剩两分钟才开始。按当下已经清醒的人验算接近、治疗、交接和送达，确认赶得上才能为时限花资源。未施法也未用其他资源时 `cast` 为负。若 `handed` 为负，保留同场 `without` 的结局。资源和两个时点都随各自分支保留。 |
| `stage.csv.gz` | 在有机会提前拿到石头的开场，先把它移到 Nor 身边，再按同样时限决定是否治疗。人和物件共用一次移动，交付仍要等 Nor 醒来。每行保留先送后自然苏醒的时间和另行治疗的时间。 |
| `changes.csv.gz`、`outcomes.csv`、`openings.csv` | 原队四人的位掩码从座位 0 开始。查变化记录、去向转移及共同开场贡献。后两表排除替补。`only` 指某条路线两批唯一的交付恰好在这一场。 |
| `history.csv` | 沿用前序累计表。最后两行比较本队变化与相对替补的变化。税站没有新增反向条目。工坊有未决项，另查 `confirmations.csv` 中已确认次数的变化，不并入确定分数。 |
| `contact.csv.gz` 和 `workshop.csv` | 屏障压力组。每次只读同一条路线在对应观察时点前发生的事。`same` 对进场组核对两版开门后的时间、人员、行动、支付、法术、目标和终态。未进场者比较首波施法、受伤和停止原因。 |
| `entry.csv.gz`、`paired.csv.gz` 和 `schedules.csv` | 法师先入时，按首轮、第二轮、第三轮分别试。查原记录、同一队伍三种约定是否能同时判清、各批次总数。 |

### 交付和计时

`prior` 保留[旧表](../../docs/work-notes/sortie-20261220/roster.csv.gz)的 `wait`。这一行未追踪的时限和看护细项不能从零值推断。`handoff` 冻结原交战过程，补查后续豁免、等待和实体交接。`actual` 还从进站起补全零生命值时的律令震慑豁免。先分别重放每次原清场。新的交战一旦出现补做的豁免，或原队离场而守军清场，就从修正后的现场重新查。其余清场须和旧记录在生命、伤亡、撤回、实际交付与时点上都能对齐。

- `limit1` 到 `limit4` 沿用该次苏醒骰，分别以清场后 600、1,200、1,800、2,400 轮为截止，压线交付允许。原作没有加这道时限。
- `exact1` 到 `exact4` 和 `miss1` 到 `miss4` 用整数保存，除以 1,024 才是期望交付、开始送件却赶不上的期望次数。分母来自四名角色和指挥官至多五个独立 d4。每个事件只给实际已经醒来的人行动机会。其余守军的骰不改变他们所占的格子，也不能替冒险者交付。若将来他们能介入，须重新展开。
- `keepTick` 只对照让稳定的携带者自己醒来。原携带者已死亡时仍需接手。`rest` 一表的整小时只从急救结束或本人苏醒两者较晚者起算，到当前队伍开始送件为止，未扣除任何额外劳动，不能据此发还资源。
- `slots` 的变化只到原交战终点。守军接战后的急救另按真实消耗推进，两个阶段不能当作两套资源。新回访只复用[上轮已验证的特殊处理](pyarados_followup.py)，核对原来的卷轴已用、当日没有第二次付款路径，并逐字段同旧回访比对。若条件变化，停止套用。

### 工坊能确认到哪里

`old` 取屏障首次中断时的结果。`turn` 最多继续到释放后敌群下一次可以行动之前，若已进入 11a 或正在越过接触点则更早截断。`door` 另假定它们守在出口，到队伍重逢前截止。未中断的路线沿用原条件。后续模拟记录只用于定位第一次可能分歧，不能越过这个位置认领收益。

三个字符依次为工坊失去施法魔像、确认退路、法师无法自由行动。`Y` 已确认，`-` 本走法未达，`?` 尚缺结果。`low` 和 `high` 以半分为单位累计。换成百分制均分时除以两倍场数。保留两把尺子，若有可复现的内部几何矛盾，隔离受影响的整批，只有核准后的交替量距可以接替。正常战果差异不会触发回退。
