# 复算最后的治疗机会与工坊追击

[试算页](../../docs/weight-preview/cordon.html) · [判断与限制](../../docs/work-notes/2026-12-20-cordon.md) · [输入清单](cordon_sources.json) · [验收清单](../../docs/work-notes/cordon-20261220/audit.json)

## 从已收录的表格开始

在仓库根目录使用项目固定的子模块。终点核对会读取新旧程序、规则对象、配对条件、付款账与结果表。保留现行公开评测和原版执行包。

```bash
export PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1 PYTHONPATH="$PWD:$PWD/tests"
python -B -m unittest test_cordon test_afterguard test_sortie test_relief test_adventure_grid test_review_skill_bundles
node --v8-pool-size=1 tests/adventure-cordon.test.mjs
python -B -m strength.cordon_view
python -B -m strength.afterguard_view
python -B tools/build_review_skill_bundles.py --check
```

## 从人物与开场重放

按[上轮复算](afterguard.md#从已签收的开场重跑)准备九个输入路径组成的 `args` 数组、工坊运行包目录 `base` 和保存了 `bounded`、`scene`、`early`、`oneRound` 的外部目录 `o`。以临时目录保留可重建的派生程序和分片。每机的工作进程数不超过空闲物理核心数及 16，单个进程用一颗物理核心。

```bash
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
w=$(mktemp -d /tmp/5r-cordon.XXXXXXXX)
h=$(mktemp -d /tmp/5r-cordon-parents.XXXXXXXX)
ln -s "$o/scene" "$h/react"
for item in bounded early oneRound; do ln -s "$o/$item" "$h/$item"; done
python -B -m strength.adventure.cordon_care "${args[@]}" "$h/bounded" "$w/care" "$workers"
python -B -m strength.adventure.cordon_clock "${args[@]}" "$h/bounded" "$w/clock" "$workers"
python -B -m strength.adventure.cordon_trials "$base" "$h" "$w/march" "$workers" search guard rays darts
python -B -m strength.adventure.cordon_return "$base" "$h" "$w/retreat" "$workers" call last
python -B -m strength.adventure.cordon_reserve "$base" "$h" "$w/reserve" "$workers" call save last plain
python -B -m strength.adventure.cordon_mend "$base" "$h" "$w/defer" "$workers"
python -B -m strength.adventure.cordon_resources "$base" "$h" "$w/recovery1" "$workers" rite pray bare wave
python -B -m strength.adventure.cordon_resources "$base" "$h" "$w/combined" "$workers" funded signal
python -B -m strength.adventure.cordon_report "$h" "$w" "$w/results"
diff -qr "$w/results" docs/work-notes/cordon-20261220
```

40 份工坊记录、税站的原骰和展开结果都要核对内容指纹。由旧运行包生成的工坊子版本保留同级依赖，仍在原来的队员对象上结算。工坊初态取 [4D 前序](recontact_trials.py)，早期行动、位置、伤亡、反应和法术位按实际经过核对。600 轮为一小时，工坊一轮六秒。固定五尺与交替五、十尺各自验收。有可复现的内部量距冲突时整批隔离，交替量距通过方能接替。两套有共同问题时停止出数。

## 税站的数据

[治疗决策](cordon_care.py)只读当前时刻、危险、是否稳定、已知时限和当下人手。引擎单独保存苏醒骰。若场上仍有敌人、伤员还在濒死或安全条件不满足，仍走实时救援。已安全清场且 Nor 稳定，先核实送件人能不能提前走到她身边。保留物品原主人与实际接手者。治疗者另找能站的格子。

`standard` 在安全且无明确时限时保留资源。有明确时限时，按已知的移动轮数加腾手、治疗和交付各一轮倒推，再留一轮余量。若只剩最后一次能赶上的机会，立即行动。`tight` 不加余量，`early` 一有能赶上的方案就治疗，`wait` 只等自然苏醒。途中有新的苏醒事件就重看，病人已经醒来不再付款。这里采用上轮已核实的走近治疗方式，不把已知风险为零的税站外推到仍在交战的地点。

- `time.csv` 按全部 547 条路线合看，已排除替补。每项合计 312,884 场。`station.csv.gz` 按含普通替补在内的 548 个身份分别看，各有 572 场。后者的交付、治疗、槽数及其净增用整数保存，除以 1,024 才是次数。该分母来自至多五个 d4。`changed` 直接按记录计数。
- `treatment.csv.gz` 留下实际能提前送件的 153 条记录及各自分支，轮次从原税站时钟起算。`declare` 是治疗者开始动身，`cast` 是真正付费，`finish` 是交付。负值表示未发生。圣疗和职业资源计治疗，不算花法术位。
- `recovery.csv.gz` 展开 Nor 和四名队员中实际稳定者的苏醒骰。先在每个开场内部求平均，再对开场等份汇总。保留上轮 163 条 Nor 稳定的留场记录，其他开场沿用原已结算的结果。守军不能替玩家送件，未把其苏醒顺序当成可选择的收益。长休回访继续看[独立记录](../../docs/work-notes/afterguard-20261220/following.csv)。

## 工坊的数据

每种量距下，各队各计划有两批 64 场。对照只在能分叉的时点开始改变行动。恢复或留槽从进门前开始，包含未进入工坊者。接战后才改变的处理沿用未触发者。程序验证同一角色、队伍、骰点和已经支付的代价。不同计划可以让后面的行动与消耗改变。

| 计划 | 实际含义 |
| --- | --- |
| `plain`、`save` | 原两人接应分工，后者在尝试解除前保留最后一格五环契约位。 |
| `prompt`、`delayed` | 没有预留，屏障失效后尽快改派，或等看到停柱、已到第四轮再改派。 |
| `call`、`last` | 分别按上述两种信号处理，事先预留最后一格。 |
| `rite`、`funded`、`signal` | 明确秘法回流尚可用。分别沿用原分工、加留一格、再加尽快改派。 |
| `defer`、`wave` | 只让牧师推迟首波后的群体医疗术，或只让替补队的法师复制群体治疗伤势。未改的一边沿用 `plain`。 |
| `pray`、`bare` | 牧师用神圣干预，替补队法师用祈愿术复制治疗祷言。`pray` 逐颗花生命骰，`bare` 不花。按原法术环阶。 |
| `guard`、`search`、`rays`、`darts` | 守在可观察出口、向北查探、查探时改用射线、查探时飞弹逐枚结算。仅在屏障失效后改动。 |

### 怎样看证据

- `cases.csv.gz` 用队伍、开场、量距、入场方案和计划定位。三位标记按停柱、退路、压制法师排列。`Y` 表示有证据，`-` 表示这条路线未达成，`?` 表示未定。原来没有进入决战的记录保留三个问号，不能据此声称没有伤亡。队伍进入工坊后，`dead` 只记五轮截止时的死亡，`standing` 只查正生命值。持有正生命值并不保证可以行动。
- `before.csv.gz` 保留上轮第一次可能再接触的边界。`loss.csv` 仅查真正失去屏障的开场。该表和 `engagement.csv.gz` 用于解释争夺，不能作职业评分的分母。既有未触发分支没有新跑第六轮，不能用其零值推断第六轮的去向。
- `engagement.csv.gz` 记录敌群每轮移动、可见对象、生命和两边的反应。队员顺序为法师、第二席、魔契师、游荡者。`spending.csv.gz`、`countered.csv` 分别查接应付款和替补队保住最后一格的经过。`resources.csv.gz` 记录分队前的仪式和法术。普通替补在本题沿用卡上 17d8 的生命骰，另有不花生命骰对照。
- `teams.csv` 和 `paired.csv` 按两批与量距分别列出，`low`、`high` 用半分作单位。每批均分除以 128，两批合计除以 256。未决目标取零到满额的范围，不取中点。`interactions.csv` 对齐同一开场的两种做法，两边都判清、一定得分更多或更少、伤亡与停柱同时减少分别记录。
- `direction.csv` 比较每个指标的变化与扣除替补后的变化，`both` 指两批方向都与合并后的标签相同。死亡减少才是改善。任务分只在完整范围同向时作判断。按原有分类，若本队方向或净增方向尚未确定，整项仍可标为未决。`history.csv` 在上次累计结果后分三类追加，本轮已确认的单项次数与整题分开。
- `matched.csv` 额外假设实际路径指纹完全相同的两条记录共享未决结局，才在该次差值中抵消。保留了底层日志和行动，只略去计划标签与决策诊断。`bridge.csv.gz` 独立核对 610 条跨执行器记录，保留两个原始日志指纹，另用实际行动、支付、伤亡、位置等字段逐项核对。不能仅因分数或状态掩码相同就抵消未知。

时间、动作和临场条件见[实测记录](../../docs/work-notes/2026-12-20-cordon.md)。重建页面用 `python -B -m strength.cordon_view --output docs/weight-preview/cordon.html`，生成过程读取审定后的表格。
