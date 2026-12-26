# 从分工到实际交付

[试算页](../../docs/weight-preview/volunteers.html) · [本轮结论](../../docs/work-notes/2026-12-25-volunteers.md) · [目标与分母](review-scope.md) · [原开局](../../docs/work-notes/volunteers-20261225/evidence.json) · [复查开局](../../docs/work-notes/volunteer-confirm-20261225/evidence.json)

## 怎样复核

下列命令在带公开数据和对应子模块的仓库根目录运行。读取现有证据即可，不要求生成原生运行包，也不改任何分数。

```sh
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1
python -B -m strength.adventure.volunteer_report
python -B -m strength.adventure.volunteer_balance
python -B -m strength.adventure.volunteer_outcomes
python -B -m strength.adventure.volunteer_rescue_check
python -B -m strength.volunteer_choices
python -B -m strength.adventure.review_scope
python -B -m unittest discover -s tests -p 'test_adventure_volunteers*.py'
node tests/adventure-review-goals.test.mjs
```

需要重放战斗时，先按[十三级人物卡的生成步骤](relay_trials.md#复算)准备 `$w` 下的 hands、body、casts、party、prices、stock、controls、arms、health 九个目录。保留手稿见证。下例在同步目录之外运行。根据物理核心数设定工作进程，上限 16，同一个物理核只用一个工作线程。所有输出目录都应是新的。

```bash
set -eu
x=$(mktemp -d /tmp/5r-volunteers-XXXXXXXX)
export TMPDIR="$x" PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
export PYTHONPATH="$PWD" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
n=8
python -B -m strength.adventure.volunteer_trios "$w" "$x/charged" "$n"
python -B -m strength.adventure.volunteer_run post "$w" "$x/charged" "$x/p3" "$n"
python -B -m strength.adventure.volunteer_run routes "$w" "$x/charged" "$x/careers" "$n"
python -B -m strength.adventure.volunteer_report --collect "$w" "$x" "$x/master"
python -B -m strength.adventure.volunteer_report --write "$w" "$x/master" "$x/first"
python -B -m strength.adventure.volunteer_report "$x/first"

python -B -m strength.adventure.volunteer_range "$w" "$x/range" "$n"
python -B -m strength.adventure.volunteer_confirm "$w" "$x/confirmation" "$n"
python -B -m strength.adventure.volunteer_balance --collect "$w" "$x" "$x/first" "$x/recheck"
python -B -m strength.adventure.volunteer_balance --write "$x/first" "$x/recheck" "$x/second"
python -B -m strength.adventure.volunteer_balance "$x/first" "$x/second"

python -B -m strength.adventure.volunteer_exit "$w" "$x/reassign" "$n" focus
python -B -m strength.adventure.volunteer_exit "$w" "$x/broader" "$n" panel
python -B -m strength.adventure.volunteer_outcomes --write "$x" "$x/second" "$x/exits"
python -B -m strength.adventure.volunteer_outcomes "$x/second" "$x/exits"

python -B -m strength.adventure.volunteer_rescue "$w" "$x/road" "$n" respond
python -B -m strength.adventure.volunteer_rescue "$w" "$x/stand" "$n" stand
python -B -m strength.adventure.volunteer_recovery "$w" "$x" "$x/earlycheck" "$n"
python -B -m strength.adventure.volunteer_rescue_check "$x/road" "$x/stand" "$x/earlycheck" "$x/safety"
python -B -m strength.adventure.volunteer_rescue_check "$x/safety"
```

最后一项与项目内的第二批证据和历次反向记录逐项比对。重放时先核实角色表和执行版本。中途调试的短跑、没有通过物资核对的旧条件、任何目录缺失的开局都不能混入新结果。只要原程序、同队名单、先攻或当时装备不相同，就不能用一个人的结局接到另一条路线上。

## 证据对应什么

- [七级矿洞](volunteer_mine.py)用原有 6,671 份七级、十三级开场资料中的七级部分，核对 565 条参评路线和普通替补。原队与固定诗人队各自计算，同组配法的权重合计为一。并列先看可用的移动和附赠动作，观察者已站在转盘上才比较敏捷豁免。四种人选都经过同一纸条掉落、可达、查证和听证条件。原顺序与[已发表的矿洞表](../../docs/work-notes/inquiry-20261218/mine.csv)逐行核对，另枚举敏捷和察觉骰面。只比较同一任务条件，不把两种听证方法相加。
- [本职轮换](volunteer_trios.py)的出发点是税站山路与兰德罗下层入口。取相同队友、槽位和手牌，核对[以前测过的法师和替补组合](../../docs/work-notes/lane-20261221/trios.csv.gz)。`extra` 延续旧的加带整套物资，`stock` 逐件核对储备，`paid` 另给术士支付法师护甲。16 组无法按旧办法出发的只在相应的物资对照留空。所有主观察都保留全分母。
- [携带](volunteer_packs.py)以各自的属性成长和真实背包计重。四人已知要准备两天的八份口粮、十六袋水和两根绳，先从原有装备里出，多余口粮留在出发点，不折现。给现有碎片计重，再给每位可能取得碎片的人预留空间。德鲁伊沿用原卡 AC 18 时，明确采用 Warden 并购买胸甲，没有再领取 Magician 的收益。奇械师未注明重量的造物列在 `unknown`，仍有负重余量只说明多大的附加重量可以不影响这次出发。没有把缺重资料判为零磅。
- [具名构筑](volunteer_named.py)核对签收卡的力量、实际职业等级、武器、当前防护、工具与原稿明确的装备。未指定的轻装方案在出发前锁定。按现有十三级普通购买额度设上限，不出售留存物，魔法属性不能用普通物价购买。[专项行动](volunteer_crew.py)从已有 17 个子职和部分兼职的代码选择，关闭某组已实现的动作时保留同一张人物卡。关闭的对照不等于改为纯职。手弩连射逐发生成弹药，携盾者不能同时发射双手轻弩。勇气学院用一次攻击换动作戏法后，先查本人状态、可见目标和弹药，再用同一攻击动作中的另一次攻击。没有因此获得额外动作。
- [常规射程](volunteer_range.py)只对手枪和手弩改变主动接近敌人的停点。不能借用救援移动、扩大射程、从被挡住的格子攻击或保证始终远离敌人。原开局发现这个问题后，用[另一批轮换](volunteer_confirm.py)重新验证，每组搭档在每批出现一次。两套量距独立运行，固定五尺优先，不因成绩不同切换。遇到范围或几何矛盾时隔离整批，复核备选量距后再重放。两套都失效就不出数。
- [税站](volunteer_post.py)从相同人物、费用和现场接手，保留未完的先攻。常规折返遵守委托人的落点。直接回站另列，当前视线不足时只能使用确曾看到的地标。[交付核对](volunteer_witness.py)将实际拿到传讯石的人和决议绑在一起，重放成功会面并核对其他活着的民兵。较早的两次轮换是定位问题的旧条件，不要拼到随后增加的山路交涉、豁免和安全守候里。
- [山路两种决策](volunteer_rescue.py)采用同一版山路视线和行动。允许撤离时，通用语能交流的同伴可以在有机会时转达，但代答不算本人同意。只认施法者确实看到的答复。未被带走的人继续使用自己的身份和状态。[税站再核](volunteer_recovery.py)只在确实抵达的开局重放。补齐零生命值时律令震慑的体质豁免，死亡豁免继续另算。自然苏醒的成功会面另查战场、在场人员、时钟以及能否在醒来前照顾伤员。[对照程序](volunteer_rescue_check.py)按实际交战、撤离和交接分别统计，核对原角色的资源支付。
- [巨像复核](volunteer_exit.py)从同一个上层状态重放。仍允许伤员自然苏醒和幸存者重新分配装备。四人能在发动机关前重新聚齐时，另试由移动较快的人保管原碎片，或还让他先接触新碎片。人不齐时维持实际幸存者的办法。每次真实交换占时间。接手旧碎片的试验另假设原队已约定如何取回，只在同层五尺内、原保管人已稳定或死亡且两人都在场时尝试。已经拾起掉落物再取另一件需支付动作。运动能力的三项关闭试验依次去掉沿壁跑、附赠动作疾走、武僧速度加值，只发生在取件后。
- [成长时点](volunteer_exit.py)只测固定生命值增加和多一轮的条件。生命值增加不补回已经花掉的资源，不使死者回到队伍，也不把掉落的碎片塞回手里。没有替整支队伍即时装上十四级特性，这些数不能代表完整的十四级表现。

## 怎样读数

每份表的 `index` 都对应[路线编号](../../docs/work-notes/volunteers-20261225/parties.csv)。编号 0 是普通替补。`first` 在山路是三人中确认获救的人次，在巨像表中是取件次数乘三。`finish` 是确认完成交付的次数，`residual` 仅留下未同时取得交付的前段单位。按每次开局计，若已交付就取 1，否则按试验比例乘前段完成份额。同一人和同一件事不能重复得分。

[初次试算](../../docs/work-notes/volunteers-20261225/outcomes.csv)的 `without` 关闭专项行动，`separate` 只关闭戏法后的补充武器攻击。之后的[两次轮换](../../docs/work-notes/volunteer-confirm-20261225/validation.csv)区分 `range` 原开局、`confirmation` 新开局和 `close` 主动靠近。原开局的十位数随机编号完整保留。为核对分段接口，使用与全部原编号一一对应的开局序号，绝不截断后用于重新掷骰。

[撤离分工](../../docs/work-notes/volunteer-exit-20261225/steps.csv.gz)的 `focus` 包括两轮的替补、狂热者和散打武者。`panel` 包括复查开局的全部 41 条路线。同一开局重叠处要求结果完全一致。累计方向只记一次。[山路的人员变化](../../docs/work-notes/volunteer-rescue-20261225/transitions.csv)中 `index=-1` 汇总 40 条参评路线，`lift` 带走民兵，`leave` 只撤原队，`ask` 试过请求但没有撤，`other` 是其余情况。按实际选择分组只解释现象，不作各类玩家的选择率。

[目标](review-scope.md)和[未决区间](branches.md)分开核验。以上次数都是在各自条件下已经确认的事实。未完成不作永久失败，也不作为扩大样本的理由。输出没有正式排名资格。

## 哪些量可以相加

十三级新开局各跑同一份阵容，`stand` 和 `respond` 都用 [interpret_fight](interpret_fight.py) 的视线、应答和传话办法，避免把前一次只改变站位的对照拿作同版本基准。原开局沿用初次分工。页面对两组山路试验使用不同选项。早期程序读取一处合并的守军射击总数时，无法按人重建清场后的守候。本轮记录各人实际消耗，同一枪只扣一次。重放回合只比较同一入场的两种后续，不当作新开局。

[对照](../../docs/work-notes/volunteer-rescue-20261225/comparison.csv)把旧程序记在 `archive`，同版接战记在 `from`，危急时允许撤离记在 `to`。原队伤亡是本人加其他三人，山路三名巡逻队员另查。安危未决与确认死亡互斥。新一轮的[守候表](../../docs/work-notes/volunteer-rescue-20261225/garrison.csv)只按到场的开局计一次，不对重放时反复出现的同一个豁免计数。若两次结束记录不同，保存修正后的实际支出和现场，不能把旧轨迹的高交付和另一条的高生还合起来。

[方向汇总](../../docs/work-notes/volunteer-rescue-20261225/history.csv)承接[缚魂试验](../../docs/work-notes/soul-20261224/history.csv)。`opposite-up` 表示原数上升，换人差额反而下降。`opposite-down` 表示原数下降，换人差额上升。方向按实际记录的量定义，例如死亡人次上升并非有利变化。各条记录的条件、任务和人数不同，汇总行数不代表出现率。另有[单题权重检查](../../docs/work-notes/volunteer-exit-20261225/weight.csv)与[新山路条件](../../docs/work-notes/volunteer-rescue-20261225/sensitivity.csv)，不能把两版的互换次数相加。
