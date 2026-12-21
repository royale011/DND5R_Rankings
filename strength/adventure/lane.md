# 怎样复算通路、站位和选敌

[本轮结论与未决](../../docs/work-notes/2026-12-21-lane.md) · [离线试算](../../docs/weight-preview/lane.html) · [整批核验清单](../../docs/work-notes/lane-20261221/scope.json) · [规则位置与指纹](lane_sources.json)

## 从哪里读起

- [落脚和支付](lane_rules.mjs)比较眼前可见的选择，按不同落脚点抽选。实际离开触及前，[交战程序](lane_combat.js.inc)重新检查攻击方的反应、视线和位置。每次让位都查剩余移动。中断只走到最后实际抵达的格子。[先后顺序](lane_clock.py)只把明示顺序、可见行动或本方信号交给角色。看见回合发生不等于知道先攻总值。
- [1A 重放](lane_runs.py)保留原人物、队友和资源。[逐步核验](lane_audit.py)按原骰序地址检查攻击、支付和实际移动。[汇总](lane_results.py)校验问卷、前段、程序和两种量距。旧程序与本轮的对照必须分别标注。这里的 base 只关闭新增的借机攻击，其他位置处理仍按本轮程序。不能直接当成上一版的全部结果。
- [井下接触](lane_below.py)只筛选井下队员已到最后五尺、井口上有敌人的记录。first 是首次到达者，foe 为当时的守军，spent 是当次接近花掉的攀爬移动，left 是计入起身和攀爬后剩下的移动，turns 是这场符合条件的回合数。是否有可靠支撑、空手、视线和攻击机会仍须核实。
- [山堡与巨人袭镇](lane_field.py)保留连续通道和方格地图各自的移动规则。[骑手](lane_mounts.py)接回原落马和下马程序。[临时改道](lane_obstacle.py)只重放确实卡在占用格的同一走法和另一把尺子的同场对照。最多试一步，避开刚受阻的格子，查当下可见的地点与敌人，执行前后都核实占用和借机攻击。旁路没有触发时结果必须与原记录完全相同。
- [2D 清场](lane_cove.py)从已核过的相同队伍、进场方式和资源出发。黑龙只从目击对象中选目标，吐息再按实际覆盖结算。队员亲眼看到吐息才考虑分散，回程重验位置。[独立核对](lane_dragon.py)还原行动顺序、伤害、治疗支付、稳定到苏醒的时间和实际交付。[跨题校验](lane_compare.py)要求配对的进场不变。替补没有进入清场交锋时，只能说该路径没有走通。
- [十三级行动](lane_position.py)把新规则限制在当前进程的单次重放。原程序独立保留。交锋中被迫停在占用格，只允许这两人留在实际重叠的格子，回合结束时再查是否倒地。单独比较[凝视和陷阱](lane_area.py)，不把两项相加。[队伍](lane_trios.py)每批各用一次全部三人组合。山路和税站之间继承实际状态，另一项委托单独开场。[核对](lane_trio_report.py)要求每对同场变化都遇到相应机制。
- [冰冠与工坊](lane_high.py)复用原战斗。只在符合既有威胁顺序和目标要求的候选之间处理平手。4A 另核连锁闪电的视线与组合，4D 保留原施法、环级和移动选择。[验收](lane_high_report.py)检查实际进场、支付、终点、骰序和量距。
- [合并方向](lane_directions.py)保留每项对照的本队变化、替补变化、差值变化。只合并同一条件下的两批开场。1E 和 2A 缺同一目标的替补队，2D 没有两队都进入的清场样本，都不在 112 项方向比较里。十三级没有以人数替代未定的任务次数。

## 读表

[1A 汇总](../../docs/work-notes/lane-20261221/summary.csv)里，involved、help 和 rival 是场数。freed、took 和 enemy 是次数，分别指实际让出位置、指定队友在该位置落脚、敌人先进入让出的格子。rival 只统计敌人先占井口。help 不包括经过但没有停下。只要每种情形都确实发生，同一场可以有多个记录。strikes 是队员受到的借机攻击，counter 是队员反向实际出手。当前批次后者为零，不代表职业没有这种能力。

| 标识 | 对照内容 |
| --- | --- |
| old、blind、watch | 旧式接敌排序、看不清近敌、根据近敌和离开触及的风险落脚，三组都不主动让位 |
| normal、careful、push、leave | 根据空位选择、避免新危险、接受一次冒险、可以专门花主要动作撤离 |
| base、cover、sign、turn | 关闭新增借机攻击、守井口、依已观察行动择机、依公开顺序择机 |
| grip、quick | 有限等候、直接露面 |
| early、late、second、last | 受测席跟在第二或最后。前两组不主动让位，后两组可以让位 |
| sign-early、sign-late | 受测席在第二或最后，按已见行动判断 |

[十三级](../../docs/work-notes/lane-20261221/teams.csv)中，old 是两题原程序。debit 核实移动与被迫停点。巨像的 assist 只把集群战术移到坐标前。neutral 在威胁和距离相同的候选间消除坐标偏向。space 增加同等代价的落脚选择。gaze、snare、area 在 space 上分别增加凝视、陷阱、两者同时处理。后三组互为对照。Ties 结尾的列记录选择时遇到平手的次数，同一回合可能查询多次，同一问题仍取同一结果。space 列为给同伴留出唯一相邻近战落点的选择次数，changedPosition 为改变路线的场数。

[2A 明细](../../docs/work-notes/lane-20261221/mounted.csv.gz)四个字符依次表示保住碎片、居民全部安全、队伍全部安全、取得方向情报。[4A 和 4D](../../docs/work-notes/lane-20261221/peers.csv.gz)每题各三项，依次是巨龙存活且自由、清场、交付，以及法柱、撤离、金属法师。Y 为确认成功，减号为确认没有达成，问号为未决。

## 核验随项目保存的产物

在锁定子模块的独立工作树根目录运行。只校验已生成的结果无需重跑冒险日。

```bash
export PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1 PYTHONPATH="$PWD:$PWD/tests"
python -B -m unittest test_lane test_shaft test_crag test_adventure_grid test_review_skill_bundles
node --v8-pool-size=1 tests/adventure-lane.test.mjs
python -B -m strength.lane_view
python -B -m strength.shaft_view
python -B tools/build_review_skill_bundles.py --check
```

## 从源文复算

全程使用同步目录外的新目录。下例用一个工作进程，可提高到可用物理核心数与 16 中的较小值。同一数据包不能重复写入。续跑先验证已完成的清单，再在新目录重建受影响的一组。保留旧版输入，不直接改旧版的执行程序或清单。

先按[黑龙巢穴战斗](split.md#如何复算)准备带 release、extra、reference 三个子目录的 2D 输入，设其父目录为 COVE_BASE。按[冰冠重放](aftermath.md)的 4A 步骤准备含 4A/plan.json 和 bases 的目录，设为 ICE_BASE。两个输入均按原清单核对指纹。十三级人物卡的原有生成顺序见[民团与税站](relay_trials.md)。

```bash
set -eu
export PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1 PYTHONPATH="$PWD:$PWD/tests"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
mkdir -p "$HOME/.cache/dnd5r-adventure"
w=$(mktemp -d "$HOME/.cache/dnd5r-adventure/lane.XXXXXXXX")
n=1
python -B -m strength.adventure.lane_parents "$w/basis" "$n"
python -B -m strength.adventure.lane_runs "$w/basis" "$w/live" "$n"
python -B -m strength.adventure.lane_clock "$w/live" "$n"
python -B -m strength.adventure.lane_results "$w/live" "$w/basis" "$w/first"
python -B -m strength.adventure.lane_below "$w/live" "$w/first" "$w/below"

python -B -m strength.adventure.field_window "$w/sites" "$n" 1A 1E 2A
python -B -m strength.adventure.den_check "$w/sites" "$n"
python -B -m strength.adventure.lane_field "$w/field" "$w/sites" "$n"
python -B -m strength.adventure.lane_mounts "$w/rider" "$w/sites" "$n"
python -B -m strength.adventure.lane_obstacle "$w/rider" "$w/detour" "$n"
python -B -m strength.adventure.lane_obstacle "$w/rider" "$w/detour" report "$w/room"
python -B -m strength.adventure.lane_cove "$w/cove" "$COVE_BASE" "$n" 128
python -B -m strength.adventure.lane_compare "$w/field" "$w/sites" "$w/cove" "$COVE_BASE" "$w/rider" "$w/cross"

mkdir "$w/start"
python -B -m strength.adventure.daystart_trials build "$w/start/fresh"
python -B -m strength.adventure.daystart_trials "$w/start/fresh/bases/workshop_exit" "$w/start/main" "$n" march
python -B -m strength.adventure.lane_high "$w/high" "$w/start" "$ICE_BASE" "$n"
python -B -m strength.adventure.lane_high_report "$w/high" "$w/start" "$ICE_BASE" "$w/highreport"

r="$w/roles"
mkdir "$r"
python -B -m strength.adventure.social_roster "$r/hands" "$n"
for module in inquiry_cards:body tier_three_cards:casts chapter_hands:party militia_hands:prices trail_cards:stock station_cards:controls fort_cards:arms relay_hands:health
do
    python -B -m "strength.adventure.${module%:*}" "$r/hands" "$r/${module#*:}" "$n"
done
python -B -m strength.adventure.lane_trios "$r" "$w/trios" "$n"
python -B -m strength.adventure.lane_trio_report "$w/trios" "$w/level13"
mkdir "$w/result"
for part in first below cross room highreport level13
do
    cp "$w/$part"/* "$w/result/"
done
python -B -m strength.adventure.lane_directions "$w/result"
diff -qr "$w/result" docs/work-notes/lane-20261221
```

主量距固定每格 5 尺。核对另一把尺子下同一开场的真实路线、攻击距离与已花移动。出现严重的内部矛盾时，隔离受影响批次，核实交替 5／10 尺后整批切换。另一把也有问题时停止并核查。战果不同、角色看不清、行动没做完和输入破损都不能成为挑选量距的理由。
