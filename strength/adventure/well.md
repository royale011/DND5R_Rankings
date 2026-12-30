# 复算 1A 的井道、坠落与返程

[结果与裁定](../../docs/work-notes/2026-12-21-well.md) · [切换两队](../../docs/weight-preview/well.html) · [返程清单](../../docs/work-notes/well-20261221/home.json) · [前段核验](../../docs/work-notes/well-20261221/clearance.json) · [施法对照](../../docs/work-notes/well-20261221/reserve.json)

本页保留逐只先攻的对照。现行执行包通过地点、施救者、伤员及同一检定的尝试序号确定医药骰，改变绝对时间会影响时限和资源，不能改变同一动作的掷骰。

## 哪些结果能用

只读当前条件试测时，按下表取数。所有清单的 `rankEligible` 为 false。没有生成职业、子职或具名构筑的正式分数。时钟上限是项目的 24 小时观察窗。未决不会自动变成失败。两种量距下分别计算，不挑每个角色较好的结果。

| 文件 | 适用范围 |
| --- | --- |
| [current.csv](../../docs/work-notes/well-20261221/current.csv) | 修复前段、完成井道和返程结算的两队实测。试算页默认值 |
| [paired-current.csv](../../docs/work-notes/well-20261221/paired-current.csv) | 同开场差值，只有一队完成的人质交付场数及未决上下界 |
| [routes.csv.gz](../../docs/work-notes/well-20261221/routes.csv.gz) | 每条条件下的任务、死亡、确认回村和安危未决，附原始结果指纹 |
| [effects-current.csv](../../docs/work-notes/well-20261221/effects-current.csv) | 同一队改变选择前后多完成和少完成的场数。与[历次变化](../../docs/work-notes/well-20261221/history-current.csv)配合读取 |
| [falls.csv](../../docs/work-notes/well-20261221/falls.csv) | 上层交锋期间的坠落。每个身体一次，含从井壁掉下去和回头急救时下降失手。后续返程另见 [home.csv.gz](../../docs/work-notes/well-20261221/home.csv.gz) |
| [space.csv](../../docs/work-notes/well-20261221/space.csv) | 旧前段的重叠及新程序的移动、攻击、可选择击昏的近战终结。没有预记口供 |
| [slots.csv](../../docs/work-notes/well-20261221/slots.csv) | 受测法师的最后一环位对照。逐场见 [cost.csv.gz](../../docs/work-notes/well-20261221/cost.csv.gz) |

`summary.csv`、`delivery.csv`、`active.csv.gz` 和 `comparison.csv` 已修复前段，仍保留少数返程受伤时提前停止的结果。对照中 `exit` 为当轮出井，`open` 为允许出手但等下轮出井，`hands` 限制井下攻击，`bump` 增加途中撞落，`sides` 让井底的人可以避开，`noAid` 取消专程下井救援，`reserve` 关闭井中交锋的羽落术，`cover` 赋予井沿半身掩护。`reserve` 与 `slots.csv` 中是否保留最后一格是两项不同的测试。

**旧前段的全部结果仅用于追查问题。** 从 `audit.json`、`dice.json`、`repeat-dice.json` 到 `scope.json`、`final.json` 和 `care.json` 的清单保留了发现问题的经过。两把尺子在这些记录里共用了有占位错误的前段。即使井道部分的核验通过，这些清单也不能推翻后续的整批隔离决定。请从 `clearance.json` 核对修复版本，再以 `home.json` 为准。

## 执行边界

1. 先运行[已有队伍](lane.md)，锁定六份程序及顺序对照。沿用原队获得的装备、药水、法术与实际准备。不向裁判以外的角色提供敌人的隐藏状态。[井道规则](well_rules.mjs)的深度从上往下记，井口为 0，井底为 30。井中未交付的临时坐标不能用作上层目标。井下最后五尺只与正上方的占位者相通。
2. [井内交战](well_chamber.js.inc)核实双方回合与反应。昏迷失去抓握，清醒倒地另查支撑。先处理攻击，再看是否坠落。核验攻击时用坠落前的位置。[当轮出井](well_exit.js.inc)只在清出空位并且剩余移动足够时执行。[重放核对](well_audit.py)独立复核攻击骰、行动、失手、豁免、分伤、死亡豁免失败与交付凭据。途中撞落只在附加压力条件中启用。
3. [骰子](well_dice.mjs)按实际事件分别取值。[取骰对照](well_streams.py)中的 observe 先证实记录行为本身没有改变旧开场，fixedInit 保留官道初次先攻，event 按事件分别取骰。原有的井内独立骰序保留。每次调用继续记录旧骰位置以便查证，不能挑选更有利的结果。次数按相同事件分别推进。这里只覆盖本题已接通的动作，不能推断其他冒险日都已消除共用骰序。
4. [旧位置调查](well_road.py)用同一批两套量距的完整前段检查重叠。计入近战机会还要在官道获胜，实际由细剑或匕首造成足够终结的近战伤害。本批通过两车的实际交付回执核对官道结果，另以 H6 进场核对本条件下的覆盖。不能使用记录 H6 战败的 lost 字段代替官道胜负。实际选择击昏后的分支见[官道生擒](captive.md)。
5. [新站位](well_floor.mjs)保留原角色和接敌位置，叶米克挪到人质旁。沿用项目的简化场地，官道前后坐标 −10 至 60 尺，横向 −15 至 15 尺。H6 下层到 20 尺处，陡梯中点在 (25, 0, 5)，上层边沿在 30 尺处、高 10 尺。陡梯每步另付五尺，困难地形不叠加。无撤离时不采用会引发未绑定借机攻击的前段绕行。这里没有声称重建原图的全部墙体、掩护和通行宽度。
6. [返程](well_home.py)逐人结算首次尝试、下降、受伤与可用的施救者。上层无敌人、没有待处理的追击或死亡豁免、时间与照明足够时，可以等已开始的十分钟慢爬。已在井底的人才可救援落地者。经队内许可可以拿伤员携带的队伍药水，核对持有人、时钟与扣除。任务物持有人阵亡时，需实际抵达、重获照明、满足携行余量并花一分钟取回整包。未处理无人看守的遗体之后如何运回。无证据的转移仍停下。
7. [保留法术位](well_reserve.py)从官道另走一遍。只改剩一个法术位时是否用魔法飞弹，继续允许护盾术和此前的防坠开支。priorFall 计井内交锋之外按原有管线支付的自身羽落术，wellFall 计本次井口交锋中的支付。seenWithoutSlot 统计出现可见坠落且进场已无一环位的场数，不等于整日遇到的坠落人次。

原两批分别从 111734001、113074001 起，每批 48 个种子。新两批分别从 116221001、119221001 起，每批 128 个。每个种子各跑一、二级。修正后的同一程序在触发相关条件前行为相同。任一队、任一量距触发井口交锋，才为该开场补跑其他走法，同时保留两队和两把尺子。返程只重放确实发生下降失手的不同输入，相同输入复用一次。未触发的对照用已验过的完整路径。22,528 条条件记录不能当成 22,528 个独立开场。

## 核验项目内的结果

使用仓库锁定的子模块，在独立工作树根目录运行。

```bash
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD:$PWD/tests" DND5R_SOURCE_ONLY_ROSTER=1
python -B -m unittest test_well test_lane test_shaft test_crag test_adventure_grid test_review_skill_bundles
node --v8-pool-size=1 tests/adventure-well.test.mjs
python -B -m strength.well_view
python -B -m strength.lane_view
python -B tools/build_review_skill_bundles.py --check
```

## 从执行包重算

把所有中间文件放在同步目录外。下例用一个工作进程。并发数不超过本机实际物理核心数与 16 中较小的一个。同组输入和落盘输出不覆盖。先按[上一批步骤](lane.md#从源文复算)得到包含 stage、clock、programs.gz 和 clock.gz 等文件的 live 目录，设为 LANE_LIVE。只需重建 1A。

```bash
set -eu
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD:$PWD/tests" DND5R_SOURCE_ONLY_ROSTER=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
mkdir -p "$HOME/.cache/dnd5r-adventure"
w=$(mktemp -d "$HOME/.cache/dnd5r-adventure/well.XXXXXXXX")
n=1
run_adventure_module() { python -B -m "strength.adventure.$1" "${@:2}"; }
run_adventure_module well_runs "$LANE_LIVE" "$w/replay" "$n"
run_adventure_module well_follow "$w/replay" "$w/advance" "$n"
run_adventure_module well_repeat "$w/replay" "$w/advance" "$w/more" "$n"
run_adventure_module well_results "$LANE_LIVE" "$w/replay" "$w/advance" "$w/more" "$w/result"
run_adventure_module well_address "$w/advance" "$w/dice" "$n"
run_adventure_module well_address "$w/advance" "$w/diceMore" "$n" --repeat
run_adventure_module well_streams "$w/replay" "$w/advance" "$w/dice" "$w/first"
run_adventure_module well_streams "$w/more" "$w/advance" "$w/diceMore" "$w/second" --repeat
cp "$w/first"/* "$w/second"/* "$w/result/"
run_adventure_module well_paired "$w/dice" "$w/diceMore" "$w/matched" "$n"
run_adventure_module well_paired report "$w/dice" "$w/diceMore" "$w/matched" "$w/result"
run_adventure_module well_wait "$w/dice" "$w/diceMore" "$w/matched" "$w/delay" "$n"
run_adventure_module well_wait report "$w/dice" "$w/diceMore" "$w/matched" "$w/delay" "$w/result"
run_adventure_module well_care "$w/dice" "$w/diceMore" "$w/matched" "$w/delay" "$w/result" "$w/care" "$n"
run_adventure_module well_care report "$w/dice" "$w/diceMore" "$w/matched" "$w/delay" "$w/result" "$w/care"
run_adventure_module well_road "$w/dice" "$w/diceMore" "$w/patrol" "$n"
run_adventure_module well_grid "$w/care" "$w/grid" "$n"
run_adventure_module well_geometry "$w/dice" "$w/diceMore" "$w/patrol" "$w/care" "$w/grid" "$w/result"
run_adventure_module well_home "$w/grid" "$w/home" "$n"
run_adventure_module well_home report "$w/grid" "$w/home" "$w/result"
run_adventure_module well_reserve "$w/home" "$w/held" "$n"
run_adventure_module well_reserve report "$w/grid" "$w/home" "$w/held" "$w/result"
diff -qr "$w/result" docs/work-notes/well-20261221
```
