# 复算撤离后的税站与队伍准备

[试算页](../../docs/weight-preview/sortie.html) · [结果与适用条件](../../docs/work-notes/2026-12-20-sortie.md) · [来源](sortie_sources.json) · [验收](../../docs/work-notes/sortie-20261220/audit.json)

## 核对已发布的证据

在仓库根目录使用已锁定的资料子模块。以下步骤检查来源、每张表、角色与资源账、配对分母、几何回退及离线页。不会改正式成绩。

```bash
export PYTHONPATH="$PWD:$PWD/tests" PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
python -B -m unittest test_sortie test_interpret test_lifeline test_adventure_grid test_review_skill_bundles
python -B -m strength.sortie_view
python -B -m strength.interpreter_view
python -B tools/build_review_skill_bundles.py --check
```

## 从上轮原始开场重放

按[巡逻队复算步骤](interpret.md#重放)先准备 `args`、`workers` 和上轮外部目录 `$o`。需要其中的 `fort`、`look-data`、`language` 和 `fresh`。用独立目录开始。每个工作进程绑定一颗物理核心，最多用 16 颗。下列命令只读取已签收的前序记录和这轮对应的输入版本。

```bash
set -eu
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NODE_OPTIONS=--v8-pool-size=1 UV_THREADPOOL_SIZE=1
a=$(mktemp -d /tmp/5r-after.XXXXXXXX)
earlier=$(mktemp -d /tmp/5r-before.XXXXXXXX)
for name in fresh language fort; do ln -s "$o/$name" "$earlier/$name"; done
ln -s "$o/look-data" "$earlier/peek2"
python -B -m strength.adventure.sortie_trials missing "${args[@]}" "$earlier/peek2" "$a/checks" "$workers"
python -B -m strength.adventure.sortie_trials all "${args[@]}" "$earlier/fort" "$a/verified" "$workers"
python -B -m strength.adventure.sortie_repeat "${args[@]}" "$a/repeat" "$workers"
python -B -m strength.adventure.sortie_report "${args[@]}" "$earlier" "$a" "$a/summary"
ref=docs/work-notes/sortie-20261220
diff -qr -x contact "$a/summary" "$ref"
python -B -m strength.adventure.pyarados_followup "${args[@]}" "$a/follow" "$workers"
python -B -m strength.adventure.pyarados_followup report "$a/follow" "$a/contact"
diff -qr "$a/contact" "$ref/contact"
```

先核准主表再单独核对回访。页面需要重建时使用 `python -B -m strength.sortie_view --output docs/weight-preview/sortie.html`。程序只从原有试算首页取名字，不读排名作为策略依据。

## 各组怎样衔接

1. [现场记录](sortie_snapshot.py)核对山路出发时的传讯石持有人、交接和实际进站者，另查卷轴分配、施法者和真正离场的乘员。先保存支付之后、传送落地前的现场，再独立完成落地救治。从原时刻继续，不能把后来的生命值倒填到税站。
2. [战场时钟](sortie_clock.py)只运行本轮未行动的部分。原先攻内的指挥官与四名守军保留同一时点，后续新回合才恢复相应反应。原队失能、现场无人作战的记录从原来已完成的轮末续算。每次重放只要发生过实际援助，原作无人援助的十分钟结局就不重新起算。常规观察最多再记 60 轮，力场墙延续对照最多 145 轮以覆盖原施法剩余时长。用完观察轮数仍未解决的场面列未决。
3. [门洞与房间](sortie_board.py)用上一轮校准的地图 4.2、31 个室内格和门槛，把主厅与 S3 放在同一套坐标上继续受影响的战斗。沿用主厅中的实际站位。室内原记录只保留五人的退位状态，故在续战起点根据该状态放置，另保留整体变动 Nor 坐标的对照。此前的战斗经过仍按上一轮核定条件。核对关门后的隔断、穿门射线、五人各种退位组合、中型和大型占格、墙角和斜移累计。固定五尺若有可重现的重大内部矛盾，隔离整批，改用核验通过的交替五、十尺。后者也出错时停止出表。两尺之间结果不同不触发回退。
4. [守军](sortie_guard.py)接续原生命、濒死、反应、门的耐久和伤势。优先处理能触及的濒死者，按实际可见和武器距离选择攻击。沿用原作怪物动作，另核武将的反击、长弓限速和近战妨害，未穷举全部战术选项。怪物所需弹药用足量的有限计数器登记，在本次观察长度内不耗尽。另设各自二十发并扣掉前段射击的对照。保留敌人先处理能行动威胁的条件。没有把仍在原地的稳定伤员当作已安全。
5. [折返](sortie_return.py)限定一次。按落地救治后可行动者、原先攻、已准备法术、剩余法术位及未用的同一张卷轴选择付款人。试算条件为仍清醒的同伴愿意再次同行。等待下一次正常行动，不能直接复用逃生动作。若[先治疗一轮](sortie_care.py)，按各自能力扣费，保留七环位。施法后按目的地熟悉程度分别验证连续传送意外、错位、落入相似区域及实际到达。指定岔路之后按正常步速每小时三英里走约五英里。偏离目的地后没核实的路程及遭遇不补记成功。能否在守军完全丧失行动后重建另一场攻坚未在此假定。
6. [实体交付](sortie_access.py)在威胁解除后才可尝试。核对原持有人、遗留物位置、接手者、移动、门与会谈。按实际名单判定另一名民兵存活。若已清场且没有接续的危险，稳定伤者按各自的时间恢复，等待本身不给法术位或休息收益。多名伤员的恢复可同时进行。此处用确认安全后再等完整 1d4 小时的保守界限。
7. [回访](pyarados_followup.py)只从已核实原队撤走、守军另行清场的记录取样。单列传讯术、神圣干预、相应移动法术和传送资源。另假设回家后再等十六小时、完成八小时安全长休，原已备传送术不变，支付恢复的七环位。此分支不假定临时学会新法术，未重掷敌人或赠送物品。两点之间的时间按战斗轮数记录。仅表示这些条件都满足时的可行性，不预先保证剧情会等待。
8. [开团提示](sortie_choices.py)只使用建卡阶段已知的队伍与地区信息，从已核准的十六种语言分配中精确加权。新开场保持 938347、938359 两批。工具试题用真实技能和基础装备，另查缺工具时每组最多购买一套的条件。按实际熟练分别处理巧手、盗贼工具、可靠才能和优势。没有用这道独立题的高成功率替换本日结果。

## 数据表

| 文件 | 复查方法 |
| --- | --- |
| `roster.csv.gz`、`pilot.csv.gz` | 全名册沿用门洞对照；小组另用主动查看。按身份、构筑版本、量距和计划定位。原始两批 762713、762721 各 286 个开场。每种安排都保留全部 572 场。 |
| `events.csv.gz`、`defence.csv` | 前者保留实际撤回，以及留场后清场、未决和结局变化的记录。标记原先攻、付款人、卷轴、携带者、交付人和移动。后者比较守军站位、弹药及继续专注。生命去向按原队座位 0 至 3 的位掩码记录。 |
| `batches.csv.gz` | 分批对照。旧表只补入原队、结盟和进站数据。旧计划中未追踪的续战字段不能用零推论能力。 |
| `repeat.csv`、`replication.csv` | 947213、947227 为另两批检验，7627130056 为指定个案。生命领域特性的额外复查只改变折返前的一轮治疗。 |
| `briefing.csv`、`lock.csv` | 依次查看语言提示和一、三、十次开锁机会。小数是期望总数，`Net` 是同条件减同场替补。 |
| `history.csv`、`opposite.csv.gz`、`comparisons.csv` | 逐项检查均值和净增的方向，保留两批、有理数原值和是否都复现。 |
| `contact/contact.csv` | `stoneAtHome` 石头是否随队回来，`afterRestSlot` 原本准备传送术且恢复后有位的人数，`handed` 跨日条件下的实际交付，`clearRoute` 另假定准确到达的对照。 |

`old` 原终点，`wait` 留场者续战且不安排折返，`fork` 有资源时按委托落点尝试，`gate` 直接传到见过一次的室外位置，`clearGate` 额外假设准确落地，`treat` 和 `treatClear` 各多花一轮救治，`concentration` 在不折返时另查力场墙剩余时长。`capable` 仅表示有再次付款条件，`on` 表示传到目标地点，`arrived` 才表示重新进入税站现场。模型没有为持续旅行或其他未核实的后果计入脱险。
