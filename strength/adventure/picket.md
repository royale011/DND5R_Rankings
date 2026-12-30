# 1A 从岗哨打到犬舍门口

[玩家能知道什么](../../docs/work-notes/2026-12-21-picket.md) · [离线对照](../../docs/weight-preview/picket.html) · [程序和结果清单](../../docs/work-notes/picket-20261221/evidence.json) · [原文定位](picket_sources.json)

## 这批数据能回答什么

核对 H1 至 H3 的一次接触能否让先行队控制岗哨、拦下逃兵或争取处理伤员的机会。沿用[洞口首轮](approach.md)抽取的开局。先跑官道伏击与队伍分工，分队后移动到入口。各队都保留实际离开的驾驶者、在场者的伤势、准备法术、弹药、医疗包和当时可用的反应。职业席只有法师与普通替补。其他人是牧师、魔契师、游荡者中的在场者。部分开局连法师或替补本人都在赶车。

主观察停在控制 H2、退至西岸、第一只狼被解开、三人全部死亡或倒地稳定，或到达观察轮数上限。只有控制 H2 要求三名守卫全部失去战斗能力、伤员已稳定或恢复且有人实际到岗。不能把这些终点带入此前外圈已清理的整日结果。H3 后续、真正脱险和整日任务需要继续执行。

## 如何执行

1. [生成重放](picket_runs.py)从首轮已验收的程序生成独立执行包。[场地](picket_board.mjs)用原图 H1、H2、H3 区域的格心。连接处四格、靠近入口的两个荆棘格、照见犬舍的通道、固定桩的精确位置是项目裁定。对角不穿实体墙角，疾走沿用本次移动的斜步次序。普通地精持短弓时按未用盾，老大仍持盾投标枪。西岸穿过荆棘射入岗哨给目标四分之三掩护。圣火术另核豁免。没有把守卫的逃跑意图交给追击者。
2. [守卫](picket_foes.js.inc)先按当前可攻击的对象、距离与已经观察到的行为选择目标。老大可以转移符合条件的攻击。余下地精在自己回合尝试脱离、移动到固定桩旁、花动作解开一只狼。遇阻则按现场继续。使用附赠动作脱离时，不因它经过身边自动获得攻击。只有目击的队员能沿已知方向尝试追踪。
3. [三人决策](picket_policy.mjs)与[实际行动](picket_party.js.inc)分开。优先处理伤员。眼前可行动者多于可见对手，且至少两人生命超过一半，可主动控制岗哨。另有首轮或第二轮有组织的还击，正常续战还要看是否仍有三人、其中至少两人状态好、是否已有可见对手明显受伤。这些是对照用的选择条件，不是玩家行为概率。看到逃兵后先看能否就地出手。看丢时没有其他眼前敌人且同伴有余力，才能继续追到洞口或台阶。两种条件分别要求途中至少一名能接应的同伴在 15 或 30 尺内。不进入犬舍。
4. [收尾](picket_resolution.js.inc)按每个实际时点更新。初版在守卫都倒下后可能让两人同时照看一名稳定伤员。[复核分工](picket_relief.py)覆盖所有触发过这一决定的记录。复查伤者稳定、有人在 5 尺内、另一人移动到岗、相距不超过 30 尺。只在完成动作后记控制。[老大连击复核](picket_redirect.py)重放所有首击击倒后附近可能还有人的场面，核对反伤、能否再次攻击、可见性、触及、改换目标与第二刀劣势。初版同时重放，保留修改前后的结果。
5. [首轮重放](picket_opener.py)只比较已经能看见岗哨的两种涉水。共用原先的首轮选敌、命中、伤害、急救骰。先按原样防守复现 756 条记录，才允许在同一行动时点改为还击或照明。[预先备光](picket_shade.py)从洞外直接调用持有人的施法、物品与时间记录。施法被发现时直接接西岸射击，不再观察一分钟。未被发现时再遮光，在自己的移动或动作中互动一次打开火绒盒。不假定可以无声施法。
6. [逐步核验](picket_audit.py)独立检查先攻、行动支付、地形、视线、法术位、箭矢、急救、倒地与接管。[核对修正](picket_check.py)、[首轮](picket_firstcheck.py)、[提前施法](picket_shadecheck.py)各自保留输入和可重建指纹。只有更换追击方式的组，必须在第一次逃跑之前保持相同的行动序列。任何一方没有分队的记录都不补零。汇总时同时保留各自到场分母、共同到场、驾驶者相同的数量和未决。
7. [冻结到场状态](picket_distance.py)各用原来两种量距走到洞口，再单独用另一把尺子重做 H2。与实际进入时的执行逐条核对。[首个差异](picket_contrast.py)忽略只改变了读数、没有改变决定或掷骰的距离。两套量距都须通过核验。固定五尺有实质几何冲突而交替量距通过时，整批换尺。两边一起有问题则隔离重算。单段换尺只能排查原因。

## 怎么读公开文件

- `runs.csv.gz` 按开局、场合、量距、队伍、策略逐条记录。`control` 占岗、`rally` 西岸、`wolf` 首次解链、`lost` 无人能继续且死亡豁免已结清、`open` 到时未决五类互斥。`advantage` 是发出控制决定，`out` 是有逃兵，`saw` 是有人目击，`window` 是期间轮到过队员，`choice` 表示有队员进入自主决定，`follow` 与 `shot` 另看实际追赶和出手。`kill` 统计是否击倒过逃兵，`killed` 才是人数，`stillReleased` 表示打倒过逃兵却仍有守卫解链。`paidSpells` 按交战期间实际消耗的有环法术次数统计，`slots` 是在场者剩余法术位合计。`dead` 和 `zero` 分记已死与零生命仍活着的人数。`trace` 追溯该次执行，`untilRun` 用于核对分歧之前的行动。
- `summary.csv` 分列两队全部到场记录、两队合计及共同分队子集。`paired.csv` 同场分项按次数统计，`Delta` 为法师队减替补队。`changes.csv` 记录相同条件下从一条策略改到另一条，法师队、替补队和二者差值如何变化。只对观察期内有没有控制岗哨分类。`level=0` 是该对照汇总。`history.csv` 追加两行，按各批次和等级统计方向，汇总行不重复计数。
- `first.csv.gz` 记涉水首轮的照明、敌方远射和我方还击。`intercept.csv.gz` 单列已对齐骰序的 `answer` 与 `covered` 两种策略对逃兵的每次攻击。`before` 是这条记录的量距。普通替补使用相同的比较席编号，实际出手者单列为 `replacement`。`distance.csv.gz` 则按 `before` 所示的来路比较两种岗哨量距。
- `assign.csv.gz`、`second.csv.gz` 分别保留照料分工与连击修正前后的状态。后一步可以改变前一步的条件，不能把两个增量直接相加。原始条件、复核、最终采用的执行由 `evidence.json` 和查询内容绑定。

| 标识 | 条件 |
| --- | --- |
| `scout`、`wade`、`camp` | 谨慎涉水、普通涉水、西岸引起注意。三种重复同一批起点。 |
| `routine`、`none`、`stand`、`press` | 保留上次首轮救急与闪避。依次为追到洞口、不追、原地拦截、允许追到台阶。 |
| `chief`、`chiefNone`、`chiefStand`、`chiefPress` | 以上四种办法改为同样受伤程度时优先打看得出是头领的对手。 |
| `withdraw`、`commit`、`brief`、`long` | 尽早撤开、坚持交战、观察 8 轮或 20 轮。其他组上限 12 轮。 |
| `shield`、`deep`、`brush`、`clear` | 另看持弓仍用盾的旧防御值、固定桩更深、两个路口格没有荆棘、犬舍有光。 |
| `straight` | 首批允许从首轮还击的探查。首轮射击用了后续回合的骰序，不据此判断还击增益。 |
| `anchor`、`defendLight` | 改用同一首轮骰序复现防守，或让有空的牧师用光亮术替换闪避。 |
| `answer`、`stairs`、`letGo`、`standFast` | 同一首轮骰序允许还击，再比较洞口、台阶、放走、原地拦截。 |
| `answerLight`、`stairsLight` | 首轮牧师有空就照明，其他队员可还击。分别追到洞口和台阶。 |
| `covered`、`coveredSteps`、`alarm` | 战前备光后追到洞口或台阶。最后一种是西岸施法已被发现，尚未遮光即应战。 |

## 重建

沿用[首轮复算环境](approach.md)和上一轮运行的 `j`、`w`、`n`。在同步目录以外用新工作目录。每个物理核心只分配一个硬件线程。保留 `$j/round` 作为不可改的首轮依据。前几步可以复用指纹和输入都相同的完整批次。重新生成检查记录请使用新目录。

```bash
e="$w/picket"
mkdir -p "$e"
run_adventure_module picket_runs "$j/round" "$e/field" "$n" 16
run_adventure_module picket_relief "$e/field" "$e/care" "$n"
run_adventure_module picket_redirect "$e/field" "$e/care" "$e/second" "$n"
run_adventure_module picket_check "$j/round" "$e/field" "$e/care" "$e/second" "$e/checked"
run_adventure_module picket_opener "$e/second" "$e/open" "$n"
run_adventure_module picket_firstcheck "$j/round" "$e/second" "$e/open" "$e/checked" "$e/revised"
run_adventure_module picket_shade "$e/open" "$e/shade" "$n"
run_adventure_module picket_shadecheck "$j/round" "$e/open" "$e/shade" "$e/screened"
run_adventure_module picket_distance "$e" "$e/onlyH2" "$n"
run_adventure_module picket_report "$j/round" "$e" "$e/public"
diff -qr "$e/public" docs/work-notes/picket-20261221
python -B -m strength.picket_view
python -B -m unittest test_picket
node --v8-pool-size=1 tests/adventure-picket.test.mjs
```

跨压缩库时另按解压后的内容复核。不同日期的修正记录不覆盖旧发行。
