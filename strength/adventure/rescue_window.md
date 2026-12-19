# 法师还有下一次机会吗

[结论与逐场例子](../../docs/work-notes/2026-12-15-rescue-window.md) · [之前的固定分工](frontier.md) · [量距回退](grid.md) · [原题分项](../../docs/work-notes/tier-adventure-days/cards.md)

**先让角色依据眼前的情况决定，再从决定发生前的同一状态核查另一种做法。** 一项能力可以在最危急的时候派上用场，也可以让同伴不用承担一项永久损失。这里不按选择数、施法次数或冒险程度加减分。生还、实际交付和每个人的消耗分别报告。结果仍是局部观察，不能写入正式榜单。

## 4A 的判断依据

从冰冠第四章 F2 开始，固定十九级法师、第二席、魔契师、游荡者。第二席分别用牧师和普通替补。两种情况都没有把第一室的胜利、休息、敌情、战利品或追兵带进来。原作的[章节目录](https://www.dndbeyond.com/sources/dnd/icc)中，后面还有第五章。观察程序结束不等于玩家知道自己即将结团。

- 入场就能听见巨龙求救。她一开始已负伤。晶体的后续用途要等到解缚并清场后才由她说明。不能提前用这段说明决定是否冒险。源文锁定在[规则摘要](rescue_sources.json)及[读取程序](rescue_edition.py)，查 `adventure-icc.json` 的 F1、F2、F4，`bestiary-xmm.json` 的巫妖与 `bestiary-wow.json` 的绿龙。
- 两只巫妖共用先攻，各有自己的回合和反应。相同的整数秒内也必须分清谁先行动。常规试验公开[先攻顺序](https://www.dndbeyond.com/sources/dnd/br-2024/playing-the-game#Initiative)，把可见的负伤状态作为桌上信号。法师听过开战前的承诺，能看见同伴是否仍能行动、是否够得着、约好的治疗有没有尝试。看不到对方的剩余法术位、敌方私下指令、下一颗骰子、巨龙精确 HP 或题卡分值。
- [决定](rescue_choice.mjs)只接收严格列出的个人观察。[执行器](rescue_engine.mjs)核实本人确有准备、能使用九环位、仍有主动作，且巨龙还活着、受缚、可见。本地范围沿用原先的 60 尺观察条件。这里不声称祈愿术本身射程是 60 尺。
- 先看已承诺的人是否赶得上。能在下一个可见威胁行动前施治，就让他出手，包括被打断后还来得及再试的情况。若赶不上，常规做法看到受伤的巨龙再次遭到伤害、已收到可信的紧急警告，或另有两名队员倒地时，允许动用即刻治疗。敌人已清除就保留手段。若只知道发出了求救，先保住九环位，仍可用其它资源行动。
- 这些条件是预先登记、可以检验的项目假设。保守组要求至少两次目击受击或两名同伴倒下。进取组在无人能及时接手时仅凭求救也会尝试。先攻不公开的对照，未见约好的治疗失败、且少于两名同伴倒下时，先让同伴尝试。另列知道明确追杀命令的条件，不能推定每支队都亲历了 F1 的警报。
- 常规沿用[职业权限与实际扣款](frontier_wish.mjs)。成功施放即刻治疗会承受[祈愿术压力](https://www.dndbeyond.com/spells/2619213-wish)。本组法师在这场战斗中选择不再施法，包含不再反制。规则允许继续施法并承担伤害，这条选择尚未测完。力量下降期在账上保留，本场没有新增依赖该法师力量的行动。两次压力的长期影响没有折成总分。

### 哪些变化能归到这一刻

[试验登记](rescue_trials.py)给出两批各 64 个开场。每一档都保留两种队伍、两种量距和全部开场。每个敌方条件分别有 5,632 条路线。以下方案的差异仅用来解释结果。

| 名称 | 哪一步有变化 |
| --- | --- |
| `regular` | 看接手次序和实际危险。常规参照。 |
| `ordinary`、`keep` | 两者都不用即刻治疗。前者可以把九环位花在其他法术上，后者在等待救援时保留。 |
| `immediate`、`once` | 一有机会就施放，或按上一版约定先给治疗者一次机会。 |
| `earlier`、`later` | 第一次本会等时改为接手，或第一次本会接手时改为等。只干预一次，之后回到同一判断。没有发生分歧时，全程记录必须一致。 |
| `cautious`、`bold` | 改变愿意承担永久代价的时机。 |
| `private`、`warning` | 分别改变是否公开行动次序和是否已经听到可信的紧急警告。 |

[独立复核](rescue_audit.py)沿先攻逐回合检查先前伤势、可见威胁、治疗承诺、是否仍能行动、出手和付款。决定前的校验值覆盖行动记录、随机事件、双方状态、位置和余量。法术反制的豁免、不同施法效果、每名伤者的医药检定独立取骰。同一范围效果继续共享伤害。不把旧批次的数字当作新骰序下的基线。

[报告](rescue_report.py)的 `branches.csv` 只列实际发生分歧的开场。`unbound` 表示轮到法师再次行动前已经解缚，`dead` 记这段时间内巨龙死亡，`wizard-down` 记到下一次行动前法师已倒下，`next` 表示后来确有另一次决定。其余留待核实。先观察这一轮，再另列最终交付。法师倒下不自动等于无法救援，巨龙死亡也不直接排除复生。没有把没走的路线兑换成 4A 的分数。

敌方 `guard` 沿用原先局部策略。各自先用一次连锁闪电，随后优先攻击入侵者。原作要求尽量把巨龙也纳入范围伤害，本地图不保证总有合适的次要目标。`sentence` 是压力对照。巫妖亲眼见到巨龙受到伤害，在连锁闪电后若还有机会，会对仍被束缚的巨龙尝试每日一次的律令死亡。只有效果结算时才查 100 HP 这条线。玩家不知道这个安排。没有把这两套脚本当成全部巫妖的行动。

## 战前投入同样要付费

以下均为额外条件。假定出发地安全、能完成一次长休，之前有一个动作的空档。这些试验不代表每支队一定能拿到可靠情报或在 F2 门口休息。各自用实际角色付款，先检查当前施法资格，再按同一 Session 时钟推进。

1. [事前准备](rescue_camp.mjs)把普通等待、未核实传闻、明确不愿承担代价分别重放。没有实际干预时，同一开场的三份记录必须一致。另给确认的具体威胁、重大任务、同意承担代价及足够时间，才允许施法。
2. 法师用祈愿术给原队四人永久力场抗性。另试闪电抗性。目标只包括当时在场的人。法师支付九环位，记录 2d4 天与 33% 的损失检定。施放后四人都实际长休八小时。九环位恢复，失去的施法资格不恢复。本地不提供第二个战前施法日。
3. 牧师的防死结界在休息完成后施放。占一个动作和一个四环位，要够得着法师。第一次致命伤只留下 1 HP，之后不能再挡一次。替补没有这一法术。另列结界与抗性并用。
4. [同距目标复查](rescue_focus.py)换两批各 32 个开场。只在等距目标之间反转先后顺序，并另给双方同样的六秒准备时间。法师可用原施法服务实际花一环位施放[法师护甲](https://www.dndbeyond.com/sources/dnd/br-2024/spell-descriptions#MageArmor)。检查战前 AC、受击时 AC、攻击距离、命中、结界和最终支出。复查只覆盖这里的敌方选择和四人的固定初始位置。

## 死亡和交接分两段查

[回到战斗](rescue_recall.py)时，分别从常规、保留九环位和晚一次的同一开场重跑。角色见到巨龙死亡才允许靠近。接触遗体前按实际移动付款，仍在战斗中就保留后续攻击、反制和范围效果。当前通过中央区域的路线没有离开敌方近身触及范围的情况，若改变地图会触发新中断，程序拒绝直接沿用。

- 牧师使用[神圣干预](https://www.dndbeyond.com/sources/dnd/br-2024/character-classes#Level10DivineIntervention)施放回生术。要求接触、距死亡未满一分钟。无需消耗钻石或三环位。若被成功反制，原特性仍已使用。成功返回时只有 1 HP。
- 法师用九环位复制七环复生术。照实际路线触及目标。被成功反制就不扣原法术位。成功且愿意归来时恢复满生命，后续 D20 检定受 −4 减值。仅复制法术不触发祈愿术压力。这里按恢复满生命时触发解缚的条件运行，限死者仍可返回、遗体可接触且未被转化的情形。
- [死者可以拒绝](https://www.dndbeyond.com/sources/dnd/br-2024/rules-glossary#Dead)。接受和拒绝的两条路线在答复前须一致。拒绝不会退费。两人同时靠近和事先分配一人靠近都要跑。回来之后有可能再次死亡。最终以实际解除束缚、清除威胁、存活和四枚晶体的去向为准。

[另两批各 64 个开场](rescue_repeat.py)与先前样本分开。守卫组仍按原来的目标优先顺序行动。保留反应组让东侧巫妖在巫妖的回合内暂不介入反制，保留反应用于后续。分歧前的行动必须一致。处决组对照指定法师、指定牧师、两人都靠近、法师被拒绝。另存两人同时受到扰乱生命影响的证据。这个分工比较取决于两边的实际位置和施法者是否能继续支援，并未穷举所有可走格子。

### 清场了，交接却还没完成

[续算](rescue_watch.py)只选守卫条件新旧两批的常规路线和上一轮普通做法中，至少一套量距、一个队伍出现“清场、解缚、尚未交付”的开场。为每个开场同时重放两套量距与两队。先核对旧战斗的完整日志摘要、各个检查点、付款、骰点和现场位置。没有满足触发条件的队伍保持原状。入选病例不能推算新的整体发生率。

在明确无外部打扰的对照中，[同一时钟](rescue_epilogue.mjs)从各人实际稳定时刻算起，分别在 1d4 小时后恢复 1 HP。没有赠送长休或法术位。记录收件时刻、是否超过十分钟、一小时和四小时。这些是观察时点，不是原作时限。

- `wait` 只等指定执行者能接收。`accept` 与 `refuse` 保留原人，尝试用神圣干预施放死者复活或用祈愿术复制复生术。实际核对资格、接触、付款、意愿、恢复量和 −4 后果。无法执行就不补发。
- `delegate` 在原执行者已经死亡时，另授权一名活着且能接收的队员。仍要有另一位持有人发生真实交接。只是宣布某人负责、手里早已有物品，都不能凭空新增一次转交。
- 现场无威胁后按原作的高等精灵外观，把赠送者放在原来占格中心的一格。原来把倒下的亡者当作不能经过的格子，另按[困难地形](https://www.dndbeyond.com/sources/dnd/br-2024/rules-glossary#DifficultTerrain)计双倍路费作对照。后者是项目裁定。仍不允许停在其他人的格子里。

[整批量距](grid.md)始终先跑斜格固定 5 尺，再跑交替 5、10 尺。独立重算每一步、每段剩余移动、接触距离以及跨过占用格的代价。固定组出现严重错误就隔离，改用核验通过的整批交替结果。两套都有问题先修复，再双跑。结局不同本身不触发回退。

## 4D 的画像与转告

[本次试验](inscription.py)锁定 `adventure-wdmm.json` 的三处。第 9 层 30 室挂毯 `51b` 和第 23 层 29 室画像 `b72` 都标了名字。DC 20 历史检定确认的是“七学徒”这一层背景。第 23 层 11c 的 `b3c` 另规定见过相应图像的人能认出本人。两处都必须实际看过才给当事人相应记忆。只听过名字不能代替图像。

试验沿用已到达暗门及工坊、知道要阻止的对象且预先约定只对确认目标行动的委托。前面是否能到达、是否认识法柱用途、是否知道灵体与本体的关系均另待核实。没有把后面的展室当成必经地点，也没有凭识别出相貌推断附身机制。

[个人识别](inscription.mjs)只在能看见本人的 11c 发生。用原来的观察、发言、听见和收件服务做同室转告。发言占用当事人的现场发言机会，不能传过两室、撤离后补传或借另一条路线的消息。逆序转告时同伴可以先等一次。未听清、没有开口、只有名字也各跑一遍。沿用 4D 五轮时限、42.5／42.5／15 分项和同一已付行动后的撤离核验。两室所在的直线通道不含斜格。

## 从头复算

使用锁定的资源和项目角色输入，临时目录置于同步区外。并发数不超过可用物理核心数。下列命令用八个。每个报告也能不带 `--generate` 参数读回公开记录，分组程序保留场景名称参数。

```bash
set -eu
w=$(mktemp -d)
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=1 DND5R_SOURCE_ONLY_ROSTER=1 NODE_OPTIONS=--v8-pool-size=1
day () { python -B -m "strength.adventure.$1" "${@:2}"; }
check_run () {
    diff -qr "$w/$1" "docs/work-notes/adventure-policy-evidence/$1-20261215"
}
for scene in guard sentence camp
do
    day rescue_trials "$w/original-$scene" "$scene" --workers 8
    day rescue_report "$scene" --generate "$w/original-$scene" "$w/rescue-$scene"
    check_run "rescue-$scene"
done
for scene in guard sentence
do
    day rescue_recall "$w/return-$scene" "$scene" --workers 8
    day rescue_recall_report "$scene" --generate "$w/return-$scene" "$w/recall-$scene"
    check_run "recall-$scene"
done
for scene in guard reserve peril
do
    day rescue_repeat "$w/repeat-$scene" "$scene" --workers 8
    day rescue_repeat_report "$scene" --generate "$w/repeat-$scene" "$w/rescue-repeat-$scene"
    check_run "rescue-repeat-$scene"
done
day rescue_watch "$w/watch" --workers 8
day rescue_watch_report --generate "$w/watch" "$w/rescue-watch"
check_run rescue-watch
day rescue_focus "$w/armor" --workers 8
day rescue_focus_report --generate "$w/armor" "$w/rescue-focus"
check_run rescue-focus
day inscription "$w/room" --workers 8
day inscription_report --generate "$w/room" "$w/inscription"
check_run inscription
python -B -m unittest discover -s tests -p 'test_adventure_rescue*.py'
python -B -m unittest discover -s tests -p test_adventure_inscription.py
node --test-reporter=tap tests/adventure-rescue.test.mjs
```
