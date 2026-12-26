# 复算 1A 的送货、折返和守军反应

[读结论](../../docs/work-notes/2026-12-21-wagon.md) · [切换对照](../../docs/weight-preview/wagon.html) · [输入与核验](../../docs/work-notes/wagon-20261221/proof.json)

这些步骤复现该阶段的数据。比较当前的休整和行动顺序，继续运行[路口决策](junction.md)，不要把不同阶段的生命骰口径混合。

## 当前用途

[执行包生成程序](wagon_edition.py)从[官道生擒](captive.md)中同类共用先攻、逃兵去向可变的一版开始。单独绑定一辆货车、两头牛、原装货物与巴森的接收记录。新题在本次试测中替换货物目标。正式发行和其他冒险日依赖的签名题库仍保留此前题卡。选择一车不等于承诺一定先交货。

货物部分须有同一笔保管权移交，货物在这辆车上且完好，巴森与车货同在凡达林。停在门口不成立。人质部分沿用活着抵达村庄。货物与人质可以由先后不同的行动完成。双方的行动预算、伤势、补给和实际位置独立。

## 条件和界限

- [原始出处](wagon_sources.json)锁定伏击、赶车、两头牛、停放、回访、巴森接货和商店营业时间。[镇内条件](wagon_town.json)另锁定抵达时间、住宿、街头冲突和四名打手的数据。
- 伏击前已经走了四小时。设刚出发时结束上次长休，伏击在当地下午一点。用早六点至晚七点作日照条件。按[车辆与赶路规则](https://www.dndbeyond.com/sources/dnd/br-2024/playing-the-game#TravelPace)和题目沿用的普通步速，每小时三英里。路口至镇十二英里，至洞五英里。落在地图上的战斗移动仍每组用同一把尺子。前五区实际警戒还没有接到这里，另查 [H2 侦察](../../docs/work-notes/captive-20261221/sentries.csv)。
- 按《多元宇宙的怪物》公牛力量 18、大型、载重视为巨型，两头牛的牵引上限合计 10,800 磅。车身 400 磅。原书只给车货内容和价值，未给货物总重。试算取 2,000 磅，不拆卖、不消耗这批补给。普通交接占十分钟，另向巴森询问占一分钟，系牛、重新套车各两分钟，均为项目假设。
- [超时行军](https://www.dndbeyond.com/sources/dnd/br-2024/dms-toolbox#ExtendedTravel)有额外代价。本轮不用强行军，累计下一段会超过八小时则在可确认安全的地点休息。上次长休结束至少十六小时后才开始下次长休。四人各值夜两小时，至少睡六小时。需要时由同行的担架搬运者接班。只剩三人可值夜时错开休息，留足十小时。镇内按可实际住宿处理。住宿和原有雇员持续服务属于此题的保障条件，未演算重新招聘、补签费用或旅店争抢。没有靠长休补回箭矢或医疗包。按原有角色恢复程序执行，未按下一场考题更换法术。
- 观察到伏击后七十二小时。它是复核上限，不是原作处决时限。伤员已稳定也须等待实际苏醒或救治。进洞前止步与人质死亡分开。退回仅限在没有越过烟囱口时中断攀爬，按各自剩余高度、实际支点和受伤处境回到底部。离开已清理侧路暂用 120 尺和 36 秒，包含集结与检查。出洞后仍要走完五英里再取车。
- 逃兵要先走完五英里。至首领处和返回外围各取 300 尺、60 秒，报告另用一轮。这是与既有程序相同的局部距离假设。正常情况下只有确认收到报告才按原作设伏。失联对照在下一次日出以后才允许提高警觉，不能提前影响官道、H6 或玩家的情报。原书没有给出巡逻班次，未指定任何固定概率。
- 镇内冲突特意放在签收之后。四名红标帮打手用原章数据，单次短剑攻击，剩一人时尝试脱离。街道用与官道同宽的平坦格图，先攻、伤害、移动和落点按街道独立取骰。守住街道后，出发前可以拿回公用弯刀。牧师已死时另用有火把、火绒盒的队员点火，到达入口后放下火把。两名搬运者能帮忙托住绳子，不能代替死者施法。独自被吊起的人没有已验证的安全下放动作时保留未决。
- 只在新增选择真能触发时重放，其他开场按相同输入复用。减员后重新出发的试测继续使用本人状态和原有装备，尸体留在镇里。取用随队公用工具时须核对保管权转移。未选用的分支、压力对照、不同量距不能合成额外得分。

## 读表

[两队合计](../../docs/work-notes/wagon-20261221/teams.csv)中 `full` 表示法师队，`ref` 是普通替补队。`c`、`d` 分别指两批 128 个开场。`all` 是同一条件的 256 场。仅计确认成果时，货物占三个单位，护送占一个。将 `total` 除以场数再乘 25 得到百分数。`uncertain` 另存未决上限。`earlyRescue` 记录首次长休前救出，`escort` 则要求活着送到。安全、死亡、未决均以人次为单位。

| 代号 | 实际改变 |
| --- | --- |
| two | 原两车通过路口，沿用原逃兵增援 H6 与观察时间。不能将全部差额归给车辆数量 |
| pursue、unled | 系好牛、当天追踪。后一组自行搜索，不接受带路 |
| camp、deliver | 在路口过夜或先交货后在镇内过夜。两组都在次日自行探路 |
| missing、alert、quiet | 在先交货的基础上，改为失联提高警觉、失联就设伏或逃兵不报信 |
| evening、morning | 交货当晚或次晨遭遇街头冲突，减员后允许幸存者重新分工 |
| evening4、morning4 | 队伍缺员时停止接续，作为覆盖对照，未决不按失败计 |
| news、signs | 只按已知口供或同时接受拖痕来决定是否当天追踪。只选择一条完整路线 |

[同场差值](../../docs/work-notes/wagon-20261221/paired.csv)保留两队分别确认和仍未确认的部分。`low` 与 `high` 也以四分之一任务为单位。[决策拆分](../../docs/work-notes/wagon-20261221/choices.csv)把全部 256 场分成未能双双赢下官道、两队都先追、两队都先交货、仅法师队先追与仅替补队先追。后四项只解释差异，不另改分母。[逐条清单](../../docs/work-notes/wagon-20261221/entries.csv.gz)中的 `source` 是实际执行的选择，`arm` 是被比较的条件。同一行中的 `atShop`、`release`、`atHome` 均是相对伏击时钟的秒数。

## 重建证据

按[前置步骤](captive.md)执行至同类先攻和报信阶段，沿用同步目录外的工作路径、函数和物理核心限制。以下命令在空的复算子目录运行。并行时只给每个物理核心一个硬件线程。旧缓存不得覆盖新结果。

```bash
mkdir -p "$w/wagon-base" "$w/wagon"
cp -R "$w/groups" "$w/wagon-base/grouped"
cp -R "$w/messages" "$w/wagon-base/grunners"
run_adventure_module wagon_runs "$w/wagon-base/grunners" "$w/wagon/hauls" "$n"
run_adventure_module wagon_return "$w/wagon/hauls" "$w/wagon/return3" "$n"
run_adventure_module wagon_camp "$w/wagon/return3" "$w/wagon/camp" "$n"
run_adventure_module wagon_street "$w/wagon/return3" "$w/wagon/hauls" "$w/wagon/gang" "$n"
run_adventure_module wagon_survivors "$w/wagon/gang" "$w/wagon/survivors" "$n"
run_adventure_module wagon_report "$w/wagon-base" "$w/wagon" "$w/wagon-results"
diff -qr "$w/wagon-results" docs/work-notes/wagon-20261221
```

仅需核验公开结果时在项目根目录运行以下命令。

```bash
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD:$PWD/tests"
python -B -m unittest test_wagon test_captive test_well test_lane test_shaft test_crag test_bell
node --v8-pool-size=1 tests/adventure-wagon.test.mjs
python -B -m strength.wagon_view
python -B tools/build_review_skill_bundles.py --check
```
