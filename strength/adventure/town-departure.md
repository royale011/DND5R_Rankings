# 街上安静下来之后，谁能走出去

[查看结果](../../docs/work-notes/2026-12-23-town-departure.md) · [切换两队和风况](../../docs/weight-preview/triboar.html) · [原战斗与交付](triboar-duty.md) · [战后记录清单](../../docs/work-notes/town-departure-20261223/evidence.json) · [另外三处先攻核验](../../docs/work-notes/formation-20261223/evidence.json)

## 2A 的终点

保留[《风暴之王的雷霆》第二章](https://www.dndbeyond.com/sources/dnd/skt)的敌方目标。两边采用相同观察规则。居民抵达、报告来路和保住遗物仍按题卡结算。及时脱险、最终生还、恢复行动的时刻、死亡、安危未决、平民和守军另列。

- **什么时候可以等。** 先看袭击者是否确实离开或死亡。仍有攻击者留场，重放不能证明可以安稳等候。已经稳定也不能顶替这一步。任何人身上的火、仍在场的危险、撤离路线上有人占位都要查。常规环境不添加一场在原文中没有确定发生的后续大火。守军名单只记交战结束时的现场情况，不让他们自动为全镇提供护理。
- **什么时候可以动。** 按[2024 版稳定与恢复](https://www.dndbeyond.com/sources/dnd/br-2024/playing-the-game#StabilizingaCharacter)，从最后一次有效的稳定开始，按那一次的 1d4 小时恢复 1 点生命。沿用同一个人的同一次掷骰，扣掉已经过去的时间。只有在没有获得治疗或再受伤时才能用这个时间。已经被人搬出去的伤者醒来后可以行动，生还只记一次。
- **什么时候算到。** 留在街区的人要真的站起来、走完路程。核实当前装备的重量和负重上限。倒地者站起扣半速。沿前段的五尺格走横竖相邻的空地，每轮结算可用移动力。身体完全到达南侧才记撤出，不能用算出的最早可行时刻代替实走。角色到达外围后留在所占的位置。这里让醒来的人依次通行，等前一人走完再走，移动耗时包含排队。这是一条已证实可走的路径，未验证同时移动的最快方案。
- **谁还不能下结论。** 本段只处理原有的稳定伤员。未见撤离证据、仍有人追击或另有状态缺口时保留未决。没有登记任何免费休息、补位、物品或额外施救。稳定后还在等候的人可以明显影响下一个时限，不能沿用他们醒来之前的动作。

原始战斗的状态取自[前段重放](../../docs/work-notes/raid-orders-20261223/evidence.json)。[补读](town_watch.py)逐一比对程序、开局、动作序列和末段记录。[核对交接](town_handoff.py)按各角色逐笔扣实际使用的法术位。19 种条件各保留 48 对开局、两种量距。先前提前停下的 `previous` 只留在旧表。需要追踪苏醒的 2,190 条记录对应 1,221 个不同情形，其中 235 个已有现场记录，986 个从开局补跑。连同不需要等候的情况，[交接表](../../docs/work-notes/town-departure-20261223/endings.csv.gz)共保留 2,132 份可重建记录。重复引用同一场不会增加样本权重。

### 两种风况的用途

[火势对照](town_heat.py)沿用交战结束时仍在燃烧、有剩余生命值的帐篷。另设可燃地带，每侧宽 60 尺，向南延伸，中央留空。每顶着火的帐篷附近加三块十尺火区，连同原处共四块。按[《城主指南》2024 第 76 页的燎原烈火](https://roll20.net/compendium/dnd5e/Rules%3AInferno?expansion=33359)试算强风下每分钟连片扩展 1d4 块。分别补给 10 或 30 分钟燃料，用尽后 1d10 分钟熄灭。添置燃料、燃烧起点、顺序、风向、时长和无人组织灭火救人都是这两组的额外条件。不能倒推镇上必然会有这种天气。

只追踪仍躺在原处等待的人。沿用本人的回合位置，从火到达后第一个相应回合开始处理 4d10 火焰伤害、持续燃烧、失去稳定、大量伤害与死亡豁免。没有用一次接触直接判死。[时钟](town_clock.py)核对火势是否会持续到有人起步。这里所有火场都在原苏醒时刻之前结束。若日后出现要在火中移动的人，须另做现场重放。两种风况只比较等待的代价，不能外推为整座城的火灾结局。

[汇总](town_result.py)先分两队、批次、量距、行动条件和天气，再按同一开局做差。守军数据留在原表。主评用斜格固定五尺。只有同一规则内的距离测量出现可重现的矛盾，且五尺、十尺交替一侧的整批复核通过，才撤下固定五尺的全部结果并回退。程序拒绝在替代量距自身出错时出数。两套量距给出不同成败不触发回退。

## 另三处怎么复核

[分组](formation.mjs)以实际岗位和怪物类别确定。用场景、开局、交战阶段、行动回合和原席位定位随机数。同组沿用首位成员的先攻骰，保留每人的原位置、修正、行动、反应和费用。个人先攻作对照。人物表的先攻修正、每次使用的骰面、顺序和付费动作另由[核验程序](formation_metrics.py)复算。这里用的是原来三个场景各自的距离与通路，没有替它们加用城镇格图。

1. [1E](mountain_entry.md)只跑三级正门路线。保留旧的西厅命令作对照，主观察按整个人进入守备区，并让能动的队友继续给出口让位。按岗位分成八组。[拐角等待](formation_bend.py)限于治疗真言已真正生效、队友还在后方可见范围、牧师还能施法、没有负担搬运而且本回合原本会离开视线的情形。在 25 尺处停步。再触发需要另一次有效治疗，没有凭空补动作、延长可见范围或预读下轮伤害。480 秒是观察截止。不能把还在交战的人照搬到城镇的安全等候里。
2. [3A](steading.md)用十一级四人队。两支出征队、各岗位、狼群和接应者共八组。先分别核实出征许可、真正通过门口、越过末截线和交图。先前末段只到第 4,530 秒的记录要对齐人物、先攻和完整前段，再接到实际结局或第 14,430 秒。后者是本次观察上限。原作有据点定位图，不等同于[D33 的霜巨人裂谷地图](../../docs/work-notes/2026-12-09-adventure-task-review.md#3a-定位线索的有限修订2026-12-11)。
3. [3A 道路对照](formation_map.py)在两种敌方出口下都沿用同一份分工，敌人选路不进简报。两条路线在两次出征前都存在。调岗要本人确认第一队被截停、自己能动且身边没有可见的活动威胁，转场通过既有道路付费。另核[接触](formation_contact.py)与[失去目标](formation_march.py)。看不清对方时按实际体型差、通行和困难地形规则结算。缓一步的对照在能够站定的空地停下，不得免费发现目标。遇到未验证的通行情况仍会中止。当前表只证明击败或已越线，没有把推测的退兵、断桥当成已经验证的路径。
4. [3E](ritual_escape.md)用十四级队，押送者一组，神殿的九名红袍法师一组，另两名具名敌人各自行动。[结算](formation_cases.py)在 Rath 移交主持后核对九人的本轮行动机会。十个有效轮成功，每轮至少五人实际支付，连续两轮不足清零。按场上还能接手的人数判断能否重启。到达以十名囚犯由向导送抵接应点为准。另列严格早于召唤和同一整数秒内先送达两种读数。分配给先攻位置的秒数只用于本地程序的行动排序。

## 从证据复算

在仓库根目录运行。只核对已收录的记录时，不需要两台机器或私有资源。

```bash
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD:$PWD/tests"
export DND5R_SOURCE_ONLY_ROSTER=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B -m strength.adventure.town_departure
python -B -m strength.adventure.formation_report
python -B -m unittest -v test_town_departure test_formation_report test_triboar_duty
python -B -m strength.triboar_choices
```

从战斗开始时，先按[沿途攻击的步骤](triboar-duty.md#复算)准备包含 `s0` 到 `s5` 的目录，以该目录为 `raid`。在同步目录外操作。下列命令中的 `n` 可按物理核心数增加，这一组命令共同支持的上限为 10。

```bash
work=$(mktemp -d /tmp/5r-departure-XXXXXXXX)
export TMPDIR="$work"
n=1
python -B -m strength.adventure.town_handoff "$raid" "$work/openings.gz"
python -B -m strength.adventure.town_watch "$raid" "$work/watch" "$n"
python -B -m strength.adventure.town_departure "$raid" "$work" "$work/town"
python -B -m strength.adventure.replay_csv docs/work-notes/town-departure-20261223 "$work/town"

r="$work/native"
python -B -m strength.adventure.formation_trials "$r" "$n"
for site in 1E 3A; do
  python -B -m strength.adventure.formation_continue "$r" "$site" "$n"
done
for case in hall bend extra; do
  python -B -m strength.adventure.formation_bend "$r" "$n" "$case"
done
for site in 3A 3E; do
  python -B -m strength.adventure.formation_secondary "$r" "$site" "$n"
done
python -B -m strength.adventure.formation_map "$r" "$n"
python -B -m strength.adventure.formation_contact "$r" "$n"
python -B -m strength.adventure.formation_march "$r" "$n"
python -B -m strength.adventure.formation_report "$r" "$work/readings"
python -B -m strength.adventure.replay_csv docs/work-notes/formation-20261223 "$work/readings"
```

NERO-FLOW 同步目录外的 `20261223-departure` 缓存保留 `departure.tar.zst` 与 `march.tar.zst`，分别附 `SHA256SUMS` 和 `MARCH-SHA256SUMS`。在缓存内校验后，解压到空的 `$work`。配合前次 `20261223-triboar` 的 `trials.tar.zst`，可从两处报告命令继续。重读同一批原始记录只用于查一致性。
