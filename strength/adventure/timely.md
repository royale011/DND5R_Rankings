# 复算救援时机与撤离选择

[结果和判断](../../docs/work-notes/2026-12-19-timely.md) · [评审条件](../../.codex/skills/official-dnd-ranking-review/references/module-reviews.md#队友来得及出手吗) · [输入校验](timely_sources.json) · [输出目录](../../docs/work-notes/timely-20261219)

## 复算

在仓库根目录使用已有子模块和公开资料。先按[输入步骤](relay_trials.md#复算)建立 shell 变量 `w`、`workers`、数组 `run` 和 `$w/health`。下面所有计算目录都在同步区外。每个运行目录首次执行前应不存在。并行数以本机可用物理核心和 16 中较小者为上限。

```bash
set -eu
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 NODE_OPTIONS=--v8-pool-size=1
x=$(mktemp -d /tmp/5r-timely.XXXXXXXX)
args=( "${run[@]}" "$w/health" )
python -B -m strength.adventure.secure_hold "${args[@]}" "$x/replication" "$workers"
for pair in "whole all" "check unshared" "old replay" "new fresh"
do
  read -r sample dest <<< "$pair"
  python -B -m strength.adventure.timely_trials "$sample" "${args[@]}" "$x/$dest" "$workers"
done
python -B -m strength.adventure.timely_gate "${args[@]}" "$x/giant" "$workers"
python -B -m strength.adventure.timely_cost "${args[@]}" "$x/invest" "$workers"
python -B -m strength.adventure.timely_follow "${args[@]}" "$x/invest" "$x/follow" "$workers"
python -B -m strength.adventure.timely_estimate "${args[@]}" "$x/invest" "$x/estimate" "$workers"
python -B -m strength.adventure.timely_joint "${args[@]}" "$x/joint" "$workers"
python -B -m strength.adventure.timely_prepared "${args[@]}" "$x/prepared" "$workers"
python -B -m strength.adventure.timely_return "${args[@]}" "$x/returning" "$workers"
python -B -m strength.adventure.timely_report "${args[@]}" "$x/replication" "$x" "$x/report"
diff -qr "$x/report" docs/work-notes/timely-20261219
PYTHONPATH="$PWD:$PWD/tests" python -B -m unittest test_timely test_secure test_roles test_relay test_watch test_fort test_adventure_grid
python -B tools/build_review_skill_bundles.py --check
```

可使用[上轮](secure.md)已有的 `replication` 目录。把汇总命令中的相应参数指向该目录，跳过第一条计算。汇总会验证源文对象、前序脚本、所有批次的输入和结果。核验后的样本才能重用。发布包没有读取这些诊断表。

## 怎样核对税站

- [观察顺序](timely_order.py)为每个观察者单独保存。两次本人正常回合之间，先看到甲再看到乙，才确认下一次甲先于乙。既有的相对顺序在同一场稳定先攻下保留。只看到其中一人不补全另一人。多击只记一回合，回合外反应只能证明已经展示的距离。先攻重排或另起交锋要重置。额外回合不直接套用这个推断。
- [威胁与选择](timely_station.py)只考虑看得见、能行动的敌人。观察范围为 120 尺以内。按当前近战触及和目击过的出手距离，检查能否威胁伤员或接应者。这是有依据的危险提示。敌方仍然按其实际回合、位置、目标选择和可支付动作执行。没有提前给角色读敌人的未来移动、下一次攻击或反应余量。
- [接应路线](timely_aid.py)在可见地面内找能站住的位置。先比较能否避开可见敌人的借机攻击，再比费用。保留交替量距的斜行进度，计入起身、受阻、困难地形、触及和施法距离。实际走完重查。未能到场和被反制分开记录。只估算能恢复生命值的手段，稳定本身不算救醒。处在多人倒下、指挥官亦需救援的场面，仍可能有其他人先受治疗。另一个人抢在前面接手也算真实结果。
- [常规组](timely_trials.py)沿用命流武者每次疾风连击可替换一击的方案，按[上轮](secure.md)的山路、物资、增援、施法资格和消耗继续。返程卷轴要提前取得，持有人按原始四人分配。假定出发前有明确同意、可靠的关联物件和安全落点。这些是给定条件。传送术仍要付费、及时聚拢、能看到乘客并处理反制。战斗胜负、结盟、死亡豁免和到达后的急救照实结算。
- 全名册运行只对旧表中实际到达税站的记录引入新选择。未到达的行逐条与原有记录核对。相同输入可合用重放，最早触发的策略在整个交锋中都没有选择机会时，后两种沿用同一结果。另取六个指定开场，从山路逐条启动，不用输入合并或旧结局。逐个验证全部席位和三种策略。小组试验也保留逐条重放的开场。
- [量距核查](grid_policy.py)分别检查山路、税站、井道和出口。规则内部出现可复现的重大距离、射程或范围矛盾，才会整批隔离有问题的固定五尺并改用独立核验通过的交替五／十尺。后者也有问题就停下检查。不能因两套规则结果不同择优，也不能把来源、漏项或重复计费问题当成量距冲突。

### 结果字段

`openings.csv.gz` 提供开场号、待评席、站位及搭档。四个位置编号 0–3。`seats` 字符串的 0 为待评人，1–3 对应三名搭档。`seats.csv.gz` 每行按同一批的 0–285 号开场排列。将十六进制 `data` 还原成字节，按开场、`audit.json` 的 `plans` 和 `fields` 依次读取。确认脱险及死亡用低四位标记原队四人，其余为未决。没有把替补的命运移植到参评组。

`routes.csv.gz` 为每种身份、条件和尺子的两批合计，`batches.csv.gz` 按批次分开。待评队与替补队的差记在 `Net` 列。本人除以 572，另三人除以 1,716，原队除以 2,288，全员脱险按 572 场，百分比差的单位为百分点。上下限按两边未决者可能的结局计算，不能当作统计置信区间。`overlap.csv.gz` 核对同一开场两种打法交换了什么。沿用[历次方向检查](secure_checks.py)，`history.csv` 登记比较数，`opposite.csv.gz` 中的 `both` 表示同一反向变化在两批都出现。

| 样本或策略 | 含义 |
| --- | --- |
| whole | 两批合计 572 个开场，十三级 547 条路线和替补 |
| old、new | 原两批与新两批，每组十三本职、命流武者和替补 |
| first、standard、last | 保守、常规、激进三种紧急撤离时机 |
| stay、both | 不紧急传送、至少两人倒下才尝试 |
| oldMedical、static、position | 上轮原程序、本轮仍只看现场治疗、加入走近和支付但不看先后 |
| wait、public、shared | 顺序未明时愿意等、只对看得见的人公布先后、多人急救时优先本轮还未行动的队友 |
| save、nearby、protect | 还考虑伤员下次死亡豁免、将可疑威胁外扩三十尺、在已知赶不上伤员行动时也考虑撤离 |

`windows.csv` 按第一次能选等或走的机会分组。用 `decisions.json.gz` 逐条查看，`both` 保留选择先等时的实际事件。只看到敌人行动不代表伤员中招。`raised` 在伤员回合前后都可能发生。`nextReady` 看进入该回合时能否行动。当下已死亡、无治疗、未见威胁、先于威胁、落后与不明分别为 dead、none、clear、before、late、unknown。

[治疗投入](timely_cost.py)与[目击损失](timely_estimate.py)对应 `cost-old`、`cost-new`。`costs.csv` 的 first 至 sixth 只统计触发该额外投入规则并实际支出的治疗法术位。高环策略最多用到六环，保留原有的七环用途。`slots` 才是这条记录全程实际支出次数。pool 只增加圣疗，third 最多三环或 25 点，sixth 最多六环或 65 点。exposed 放宽先后要求，estimate 只按已知威胁和看见的实际损失投入。上限与实际消耗要分开看。

[同一伤员](timely_follow.py)的凭据在 `patients.json.gz`。每项保存身份、量距、方案、决定前状态、原轨迹和新轨迹。active 是到下个本人回合开始时可行动，unavailable 是轮到了但不能行动，left 是先离开，closed 表示观察已经结束。四者互斥。[交叉检查](timely_joint.py)对应 `cross-old`、`cross-new` 与 `combined.csv.gz`。每处实际到站的队伍都重放六种组合。没有调整正式得分。

## 巨像、传送和升级时的选择

[哨兵交锋](timely_colossus.py)从已经到了 L28、半血、原法术储备、能提前安排站位的条件开始。只在确有能传送的施法者时继续这个局部试验。未触发、未取得或没有合适施法者的开场仍保留在分母。四名中型哨兵一组先攻，先攻相同按哨兵先走。哨兵依位置在触及范围内选取能攻击的目标。角色站起、接手、捡取或尝试施法，等待队友时有动作才闪避。不推算此处未给出的全程追击。

`giant.csv` 中 forced 强制敌方先动，initiative 按实际先攻只看第一轮，recover 最多两轮且只尝试一次，again 最多尝试两次并各自付费，unwarned 在后者基础上另测角色突袭劣势，agreed 另测已事先对相应人选及目的地表示同意。全部以实际取件、十尺站位和付款为前提。stage 表示还能集体自行行动且有碎片，remaining 是这些队伍按九轮对照余下的轮次之和。没有把留在引擎室的人算作逃离。

[升级选择](timely_prepared.py)核对冷启动输入、普通法术名额和前后两级的选择。original 沿用原卡，ownBard 只改待评诗人，peers 只改队友中的诗人，allBards 两者都改。suppressOwn 只关闭待评法师或术士的个人传送途径，不假设得到其他能力。它只用于定位贡献。已选传送术仍须在现场有法术位并且能施放。税站另有读卷途径。`prepared.csv.gz` 的 giant 行不使用税站的 safe、dead、joined、scroll、slots 列，这些位置为占位零，不代表没有伤亡或没有全程消耗。giant 的 paid 只记实际传送用槽。

[出口复算](timely_return.py)与前述哨兵先攻试验独立。沿用[旧压力条件](roles_flight.py)，对照 formed 步行、formedPortal 室内先试、formedOutside 室外再试。均按准备情况提前安排站位，因此改了配法即使选择走路也可能改变谁站在哪。`return.csv.gz` 的 arrived、own、ally 和 arrivedNet 来自同一份先攻试验，在三种出口下重复列出，不可相加。portal、allOut、readyWithin8 等列才是按相应出口实际取得的结果。`paired.csv` 单列实际先攻下诗人与法师相同、不同的抵达情况，不把两种交锋程序首尾拼接。
