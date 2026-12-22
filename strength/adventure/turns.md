# 抢在伤员回合前施救的复算

[实测与取舍](../../docs/work-notes/2026-12-22-turns.md) · [切换队伍和时机](../../docs/weight-preview/turns.html) · [整组结果](../../docs/work-notes/turn-party-20261222/net.csv) · [回合记录](../../docs/work-notes/turns-20261222/evidence.json) · [井道重试](../../docs/work-notes/ascent-20261222/evidence.json)

这轮有三个问题。轮到伤员时，他能不能行动？如果晚救一次，他会不会失去这次机会？放回所有开局，谁因此完成了原本做不到的事？最后一问按既有任务目标和配比结算。三个问题各自保留证据。

## 个人回合

使用 2024《玩家手册》的[降至零生命值](https://www.dndbeyond.com/sources/dnd/br-2024/playing-the-game#Droppingto0HitPoints)、[昏迷](https://www.dndbeyond.com/sources/dnd/br-2024/rules-glossary#UnconsciousCondition)和[治疗真言](https://www.dndbeyond.com/sources/dnd/br-2024/spell-descriptions#HealingWord)。本地规则位置和内容指纹见[清单](../../docs/work-notes/turns-20261222/evidence.json)。显式的模组结局和实际角色状态优先。此处追踪普通生命降至零的队员。官道上按特殊处理留在 1 点生命的俘虏另有苏醒时钟。

[记录程序](turn_tape.mjs)保留每一次行动的顺序、开始前、死亡豁免后和结束时的实际状态，并记录受伤和施法。只在确实轮到当事人时记一回合。先攻表上本来排到、却已经结束战斗的空位不算。敌人有多次行动、同一秒有多名角色行动时，按场次、轮次和表内顺序核实。不能按时间戳相减来判定先后。

[逐人核查](turn_ledger.py)每次倒地只跟到紧接着的一次正常回合。昏迷数轮仍只记一次首次错过。接着另查是否获救。恢复后再倒下重新开始一条记录。

| 记录 | 核对方法 |
| --- | --- |
| `before` | 先获得治疗，轮到本人时仍有生命值 |
| `natural` | 回合开始时还是零，自己掷出天然 20 恢复。单列，不归给治疗者 |
| `miss` | 本人回合已到，结算后还不能行动，包括稳定后等待、该次豁免后死亡。后续若有治疗另记 `late` |
| `died` | 当场或本回合之前已死亡 |
| `closed` | 本次交锋没有再轮到此人 |
| `redrop` | 治疗已支付，但伤员在轮到自己前又倒下 |
| `pause` | 跨过停战等待，抵达已安排的自然苏醒时间 |

[成对比较](turn_pair.py)只跳过指定地点第一次确实可付、原本就会用、且在伤员下回合前的治疗真言。保留开局、接触史、施法者、伤员、触发前的状态和现有骰子安排。见到不同结果后照常行动。错过施救机会的一方可能改救其他人、保留法术位、改用别的手段，也可能永远失去治疗机会。菌洞对照只暂停牧师这个行动时点的治疗真言选项，城镇另有可以立即改救平民的行动程序。没有让牧师延后先攻。

`timely` 仅说明治疗组在该回合开始时有正生命值。`saved` 还要求同一轮次、同一先后位置确实轮到同一个人，两条路线分别得到 `before` 与 `miss`。`eventual` 是其中对照组在同一场交锋里后来也实际获治的部分，不能据此预知他将获救。所有带「获治」筛选的子组只用于解释。攻击表示实际出手或施放进攻法术，不承诺命中。一回合只列一种主要动作。没有消费记录仍可能发生移动。实际伤亡、站起所用移动和施法位由原交锋执行器结算。

## 为什么有两个 1A 表

[同一批完整开局](turn_population.py)从[先前的侦察结果](scout.md)取一级、二级的常规侦察，保留被劫后不额外补购物资的条件。沿用当时的用槽方式。两队各自分工，先救人时送货可能还没有完成。只固定发生于选择前的签收。后来的签收必须有实物交接记录，不能沿用另一条路线的收据。交车占 75 分，希尔达活着回村占 25 分，观察到 72 小时。未完成的支线既不赠分，也不推断人质死亡。

[重建](turn_population_report.py)先按原始指纹定位已经纠正射界的分支。检查 H6 是否有牧师治疗或上攀中止的可能，才重新执行。新观察记录必须可还原原路线。按各队自己的救援机会重放，复核各自的生命骰和装备。未触发的路线保留。四列做法只改两个决定。

| 标记 | H6 治疗 | 第三次上攀失手后 |
| --- | --- | --- |
| first | 原决定 | 原退出条件 |
| wait | 错过一次 | 原退出条件 |
| more | 原决定 | 有条件时全队可多试一次 |
| both | 错过一次 | 有条件时全队可多试一次 |

每次原始出发算一次。真有调查者到来时按完整四面等分。比较始终先在每人、每队、每个开局内计算，再求两队均分之差。基准组逐开局比对已核实的成绩。额外重放不能增加样本量。分批及不同量距只作核查。标记 `first-wait` 即前者减后者，`more-first` 同理。净增的变化为本队变化减普通替补队变化，均分和净增相反的情形按[此前的做法](margin_review.py)累积，不同类型不能合在一起算发生率。

[逐一剔除](turn_impact.py)以一对完整开局为单位。若 512 对的净增变化之和为 S，第 i 对为 dᵢ，去掉这一对后的均值为 (S − dᵢ) / 511。对这 512 个均值列最小值与最大值。这里检查单个开局的影响，没有估计总体区间。井道表中已签收指进入人质室前已有交车收据，此后才送到的仍按各自结果核实。

[二级侦察小组](turn_road_review.py)另从[跨遭遇保留法术位](slots.md)承接。原车已经签收，三人侦察后等赶车人到齐。固定五尺 273 个开局，交替量距 267 个，两个集合不完全相同。这批法师选择有合法替代的攻击时从剩两次就开始留。没有把这批人和另一个筛选出来的替补队相减。

- `two` 维持原队形，`support` 在牧师能行动、准备了治疗真言且仍有一环位时，把下一名侦察者换到前面。不同队形的受击机会和护甲也改变，不能把差异全归于治疗。岗哨、碎石、人质室和首领洞分别与原队形比较，蛇咬与调换队形后比较。
- [预判](turn_plan.py)只从法师本来要对威胁负伤前排的蛇用戏法时开始。允许额外动用一次预留。四种办法依次是立即出手、牧师眼下没有条件救时出手、赶不上伤员回合就出手、再要求其他队员也没有抢先攻击的机会。使用已公开的双方顺序、实际站位、是否在同侧、牧师能否行动、准备、资源和已有的伤员。不能读取下一击会不会命中。[预判表](../../docs/work-notes/turns-20261222/1A-forecast.csv)单独看第一次机会之后蛇紧接着的回合。表内 `standing` 只表示那次没有被蛇咬倒，包括危险已解除。后续再次遇险仍由原班人马判断。到达 H6 时的生命和法术位只在实际抵达时登记，合计要同时看抵达次数。
- [伤员多于一人](turn_priority.py)时的另一种办法只改第一次有多名可救队员的目标，从牧师的当前先攻位置往后找最早轮到的队员。保留原有人质优先的决定，不读取秘密死亡豁免。
- [多试一次](ascent_retry.py)只改进场前的上攀。原有两次重试用完，第三次确实失手后，有超过 3 点生命、还剩超过 360 秒照明，且已在上方的人能等，才多试一次。生命与时间条件是项目试算。用各自第四次的骰子，继续支付动作与用时，慢攀需要十分钟。照明、坠落、施救、先前的声音、听见后的反应时间和交战继续结算。多出的尝试全队至多一次，不改下攀。仍留在村外失能的队员不会因为到了自然苏醒时点就算脱险。[逐人对照](ascent_report.py)区分原本已死亡、后来新增死亡和安危未决。井下还没有进入交锋时，额外上攀和正式战斗中的治疗是不同选择。

## 另外两题

- [1B](turn_cave.py)沿用两种排烟口距离、两种先做的事、两种法师准备、是否预先用法师护甲与普通替补。治疗决策由各队的牧师执行。抵达、排烟、收到赠礼各占 35、32.5、32.5 分。交给 Tarak 另记。使用连续距离。
- [2A](turn_town.py)只用巨人在挖掘处实际够得着目标的修正版本。低环优先与尽量升环两次分别核对。替补换掉牧师，不能借用治疗真言。居民到达安全区和最后确认生还分开记录。保物、情报与伤亡各自列出，不折算为完整城镇任务分。
- 两题都使用原有开局。[核验](turn_checks.py)先逐一核对原来的执行结果，再核对真正改变后的动作和支出。[汇总](turn_tables.py)包含所有未触发的开局。只看有机会的条件和完整开局，两者的绝对差额必须相等。

## 从头复算

先按[侦察](scout.md#复算)和[预留法术位](slots.md#从头复算)的说明保留 `$u`、`$v`。另在非同步目录准备空的 `$w`。每个物理核心最多取一个逻辑线程，`$n` 不超过 16，以下命令顺次执行。同一环境两份导出可直接比较整个目录。更换 Python 或压缩库后，下面的比较程序会检查两套存档各自的校验值、来源、行数和完整 CSV 内容，允许 gzip 编码本身不同。中间运行包不写进仓库。已校验的旧表用于核实来源，更新父表时先确认旧版本仍能逐项复现。

```bash
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD:$PWD/tests" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
turn_module() { python -B -m "strength.adventure.$1" "${@:2}"; }
mkdir -p "$w"
turn_module turn_capture "$v" "$w/run" "$n" 0
turn_module turn_delay "$w" "$n" 0
turn_module turn_plan "$v" "$w" "$n"
turn_module turn_priority "$w" "$n"
turn_module turn_cave "$v" "$w" "$n" 0
turn_module turn_town "$v" "$w" "$n"
turn_module turn_report "$u" "$v" "$w" "$w/report"
turn_module replay_csv docs/work-notes/turns-20261222 "$w/report"
turn_module ascent_retry "$w" "$n"
turn_module ascent_report "$w" "$w/ladder"
turn_module replay_csv docs/work-notes/ascent-20261222 "$w/ladder"
turn_module turn_population "$u" "$w/population" "$n"
turn_module turn_population_report "$u" "$w/population" "$w/full"
turn_module replay_csv docs/work-notes/turn-party-20261222 "$w/full"
turn_module turn_impact "$w/influence"
turn_module replay_csv docs/work-notes/turn-impact-20261222 "$w/influence"
python -B -m strength.turn_view
python -B -m unittest test_turn_evidence
node tests/adventure-turn-recovery.test.mjs
```

所有格图保留固定五尺和五尺、十尺交替。只有固定五尺出现可复现的移动、触及或范围内部矛盾，且完整交替组核验通过，才整组切换。两边都存在矛盾，隔离结果。缺资料或结论反向单独处理，不能据此换尺。
