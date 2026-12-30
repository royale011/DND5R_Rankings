# 冰冠两室怎样连续结算

[实测结果](../../docs/work-notes/2026-12-15-joined.md) · [4A 题卡](../../docs/work-notes/tier-adventure-days/cards.md) · [此前的交接和进门检查](receipt.md)

## 适用范围

十九级法师、牧师、魔契师、游荡者各一。仅将第二席换为普通替补。两种量距各自使用相同的开场、队友、法术来源和场地。常规路线用 `follow`。这是一个四人组合的两室比较，仍然缺原作五人、两种基准队、不同职业与构筑的完整复算。程序保留 `rankEligible=false`。

[《冰冠堡垒》](https://www.dndbeyond.com/sources/dnd/icc)原文定位在 `5etools-src/data/adventure/adventure-icc.json`，中文对读用 `5etools-cn` 的同路径。序章 `00b`、`00c` 分别处理下层安全地点与全员死亡。第四章 `0b8` 提供休整后的简报，`0bb`、`0c2` 是前室和囚室。当前中译本的女武神席瓦娜即旧记录中的斯瓦娜（`Svalna`）。开场没有读出后面晶体的用途。出发时法术选择与准备沿用已核准的人物输入，不凭后来知道有巫妖就另换一次准备。

[前室代码](corridor_trials.py)的西廊只允许从 `y=-12` 到 `-8` 的五排格。早期选火球和神圣涌动的落点多查了两排。两套量距涉及同一个问题，旧批次暂停使用。[统一范围](hall_bounds.py)后从头重跑全部 3,840 条。[复查](hall_recheck.py)核对原始回合、付款、影响对象、位置与结局，56 条火球落点改变，其余实际行动与成果不变。[更正记录](../../docs/work-notes/adventure-policy-evidence/hall-bounds-20261215)以原批次为底，保留每条记录的射程统计差和实际新落点。

## 角色知道什么，何时能动

[两室衔接](joined_hall.mjs)沿用同一个 Session、十个先攻位置和原始角色。第一人入门时保存整队位置、生命、死亡标记与每环余量，检查他本回合还剩什么。门外队员在自己的回合走到门后才可参与室内交锋。没有暂停全队等待进入，没有返还已经使用的疾走。交替斜步的余数跨越门槛保留。门槛是同一直线，普通队员走 5 尺，大型女武神整身通过需 10 尺。

- 进入 F2 时以原书规定的活龙和 111 HP 为起点。既有同一段交锋的先攻保留，前面经过的秒数也保留。警报只传给当时能接收消息的队员，法师依据承诺、当前看得到的威胁和实际听到的警报决定是否承担祈愿术代价。不会读取另一队的做法、角色得分或敌方下一个骰点。
- 可穿过友军，不能自愿停在占用格。行走前检查剩余移动能否到达空格。席瓦娜能看见对手且有反应时，在对手真正离开她的 10 尺触及之前结算一次[借机攻击](https://www.dndbeyond.com/sources/dnd/br-2024/rules-glossary#OpportunityAttacks)。被打倒则保留在最后一个实际到达的格子里。两条交替量距路线中出现了被迫同格。按照[玩家手册第 25 页](https://www.dndbeyond.com/sources/dnd/br-2024/playing-the-game#MovingaroundOtherCreatures)核对正在结束自己回合的人。记录 `71606323` 中，牧师倒地时同格的法师还站着。初版检查程序错误地要求两人同时倒地。修正后重新核对两套记录，任何清醒队员主动同格结束回合仍会被拒绝。
- 从前室追到囚室时，采用可走的西廊与南侧连接段、可见的同室目标及低空悬停。只模拟席瓦娜对队员的这一类借机攻击。墙外施法、上空绕过守军、强制位移和其他反应组合仍需单独核对。离开者不要凭空获得附近消息。
- 席瓦娜的怪物资料允许随时施展[唤起死灵](https://www.dndbeyond.com/sources/dnd/br-2024/spell-descriptions#CreateUndead)，不需要材料。试验条件假定队员是符合遗体要求的中型类人生物。先走到 10 尺以内，检查反制，每回合实际使用魔法动作，受伤时验专注。达到完整一分钟并实际需要生成食尸鬼时留作缺口。这几组没有走到那一步。普通做法符合撤退条件就离开，另列坚持完成施法的情况。
- 巨龙保持满血触发解除束缚的原条件。获释后按[绿龙军团巨龙](../../5etools-src/data/bestiary/bestiary-wow.json)的三格乘三格占地、40 尺步行、15 尺触及结算。[移动](joined_dragon.mjs)先寻空地。猛扑只在半速内能接着攻击时移动，单次 20 尺。同一回合的三次撕裂共用步行额度。她可以在原队全倒下时继续行动。转成高等精灵后从最后的实际占格中心交付。尚未试飞行、放逐等全部能力。

## 分工和支出

[固定的可选构筑](joined_loadout.py)沿用已有的魔契师戏法与祈唤取得记录，补足十九级前的选择，核对法表、等级、职业名额与法术授权。魔能爆的苦痛魔爆加值需要明确的祈唤选择。四束分别检定，施法可被反制，同一目标已倒下便停止攻击。未自动使用击退，也没有默认完成护佑之赐等需要另行操作的登记。这个构筑不代表社区选取频率。[赶路选择](joined_support.mjs)只在听到警报、已准备迷踪步且有附赠动作和对应法术位时可用，限同一直廊可见的空地，至多 30 尺。瞬移与走动分别计费。

| 对照 | 具体变化 |
| --- | --- |
| `follow` | 保留法师九环位，经西廊避让队员，正常紧追。原方案优先给能及时施治的队员机会。 |
| `early`、`retreat` | 席瓦娜越线后巫妖也启动，或只让她一人先动。旧表相应名称是 `threshold`、`arrival`。 |
| `wait` | 听到命令，尚未进门的队员在商定整队的回合停下，用掉动作。囚室按当前时钟继续。 |
| `stride`、`fixed-dragon` | 允许迷踪步赶路，或禁用绿龙的接敌移动。都与原先 `follow` 比较。 |
| `no-reaction`、`dash`、`spend`、`no-bonus` | 分别让席瓦娜放过借机攻击，沿用每次都疾走，允许前室动用九环位，或不使用游荡者的附赠疾走。 |
| `refused`、`persist`、`defend` | 分别测试拒绝复生、继续唤起死灵，以及让魔契师保留旧防御做法。 |
| `focus`、`focus-step` | 目击神圣涌动的人才改为优先对付席瓦娜，后者还允许迷踪步。攻击前逐人看当时实际视野。[改动点](joined_priority.py) |
| `plain`、`coat`、`aid`、`greater`、`ward` | 同给 18 秒出发时间。空等、只用法师护甲、二环或五环援助术、只给牧师自己上防死结界。[出发窗口](joined_prep.py) |
| `layered`、`swift` | 法师护甲、五环援助术、防死结界合用，后者再允许迷踪步。替补队仍可用法师护甲和本队能施展的法术。 |

战前施法按第 0、6、12 秒的各自回合预留。第一轮试跑未把第二次施法放到新的牧师回合，支付服务拒绝了防死结界。改用原有行动登记后，逐一核对时间和法术位。法师的 AC 从 13 提至 16，援助术按每升一环多 5 HP 计入当前与上限，防死结界只能挡一次。各项时长覆盖实测段落。空等组扣掉这 18 秒的表观偏移后，战斗事件、掷骰、人员初态与终态须与原路线相同。

`previous`、`fresh` 各有 64 个开场。先前 64 个用于复核机制，后一批是另外两段随机开场。六项在两批共用，七项只在前一批做，合计 4,864 条。改换目标另跑 1,024 条，战前准备另跑 3,584 条。每批每个对照都有原队和替补、两种量距。[全部 9,472 条](../../docs/work-notes/adventure-policy-evidence/joined-20261215)不能当成同样数量的独立冒险。后续新增对照没有另换未见的题目。

## 复核清单

[原始观察](joined_play.mjs)在同一时间线上留存回合与资源，按[逐条核验](joined_audit.py)独立还原实际移动、站位、计费、受伤、死亡豁免、反应、复生、绿龙生命与晶体保管。生成时重算实际距离，复查时按整批射程统计和各步的占格证据重新核对。[归档](joined_archive.py)把重复内容按首次出现的顺序收录一次。读取时仍会还原每次出现的独立记录。两套量距按[同一回退规则](grid.md)验收，保留斜格固定 5 尺为主，交替 5、10 尺不混算。

[结果](joined_report.py)中，`unbound` 是曾经解缚，`stillFree` 是停表时仍活着且自由，`cleared` 是守敌全败。三者不互相代替。仍按清场 45%、活着解缚 45%、交付 10% 结算。单列原队实际生还上下界，`secure` 指在已经清场的两室内确认脱险的人，`alive` 仅表示尚未确认死亡。`late` 只列明确给出无干扰时间后的额外交付。每场耗时和施法位分别保留，不能把它们再换成一次潜在得分。

在全批中筛出清场后仍有队员存活、没有交付且原室内等待程序未覆盖的记录。按开场和方案取并集，保留两队和两种量距，每组各看一小时安静、四小时加一分钟且愿意回归、同样时长但拒绝三种情况。共重跑 60 次，逐一检查行动、生命、先攻、库存、位置与掷骰完全重现。只有 21 次符合进一步执行条件。[后续动作](joined_tail.mjs)按实际稳定时刻独立掷骰，起身、步行、过门、接触遗体、使用神圣干预、物品换手都要发生。按[职业能力](https://www.dndbeyond.com/sources/dnd/br-2024/character-classes#Level10DivineIntervention)在同一魔法动作施放死者复活，限遗体完整、未转化、确有施法权限的情形，回复 1 HP 并保留 −4 后果。拒绝时仍扣特性。[续算表](../../docs/work-notes/adventure-policy-evidence/joined-return-20261215)不增加原样本数。

[截止对照](joined_limits.py)还要排除程序中断、未处理的死亡豁免、分队仍可接应、已获救的独立盟友仍能执行任务、清场后已有安全等待依据等情况。只针对当前已经接入的方案。未检查的法术、物品、盟友或先前安排仍需额外核实。例如未支付施法和取得专用塑像，不能据角色已准备触发术就认定另有一次行动。没有选定新的正式计分口径。

- `contrasts.csv` 的 `current` 是已做成的成果差。`lower`、`upper` 保留未决后续。`attemptLow`、`attemptHigh` 仅在上述指定的停止条件下锁定已做成的任务部分。`conditionalNet` 另带入已确认足够时间和愿意回归的结果。它们都是差值之和，平均时除以各自的 `n`，不能把两套量距相加。
- `remaining.csv` 只检查受困的稳定队员有没有保留指定资源。单有法术位不能证实能再次施法。2D 的 `outside.csv` 与 `coast.csv` 用[新版事件骰](../../docs/work-notes/adventure-policy-evidence/cove-draws-20261215)下原有的 128 个开场，逐人检查洞外状态及可能保留的一人撤离资源。没有把旧版的折返结果带进来。

## 从原始输入重跑

使用已锁定的子模块与项目人物资料，全部中间文件写在同步区外。下列命令每次只运行一组，使用八个物理核心。从头重放后与已提交的公开记录逐字比对。直接检查公开材料可以只运行最后两条测试。

```bash
set -eu
lab=$(mktemp -d)
export PYTHONHASHSEED=1 PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
day () { python -B -m "strength.adventure.$1" "${@:2}"; }
day hall_bounds "$lab/bounds" --workers 8
day hall_recheck --generate "$lab/bounds" "$lab/hall-bounds"
day joined_trials "$lab/follow" --workers 8
day joined_priority "$lab/focus" --workers 8
day joined_prep "$lab/prep" --workers 8
day joined_report --generate "$lab/follow" "$lab/focus" "$lab/prep" "$lab/joined"
day joined_tail "$lab/after" "$lab/focus" "$lab/prep" --workers 8
day joined_tail_report --generate "$lab/after" "$lab/joined" "$lab/joined-return"
for name in hall-bounds joined joined-return
do
    diff -qr "$lab/$name" "docs/work-notes/adventure-policy-evidence/$name-20261215"
done
day joined_limits --generate "$lab/joined-limits"
diff -qr "$lab/joined-limits" docs/work-notes/adventure-policy-evidence/joined-limits-20261215
python -B -m unittest discover -s tests -p test_adventure_joined.py
node --test-reporter=tap tests/adventure-joined.test.mjs
```
