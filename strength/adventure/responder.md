# 1A 调查者如何走到现场

[判断与结果](../../docs/work-notes/2026-12-22-responder.md) · [离线对照](../../docs/weight-preview/responder.html) · [公开明细](../../docs/work-notes/responder-20261222/) · [前段复算](kennel.md)

## 重放到哪里

- 从[前段](kennel_runs.py)的 `ordinary` 条件出发。官道、分工、准备、陷阱、过河、追击、放狼和交战保留原先的取法。两队独立选驾驶者。法师席在替补程序中仍叫 `wizard`，实际用同级普通替补。地精与狼认识，没有自动保护某一个人的关系。既有的饲养者压力条件在[上一轮](kennel.md)。
- [调度](responder_paths.mjs)只接收岗位、可调人员、警报、需求和量距。H6 五人，H7 三人，H8 两人，H8 留下一人。起点和通道由地图 1.2 划定，具体格心、值守顺序和何处算抵达由本题选定。桥上、桥下分层。水池室走溪道，西路穿过岩架，护卫爬烟囱。队员不能从对手的排班推断谁已离开现场。
- [接敌](responder_wave.js.inc)从狼与角色真正交战起算，按原先攻位置等两轮。同组守军另掷一次先攻，原来九人保留先后顺序和时间。每轮最多走 30 尺，多走付疾走。穿过同伴后要有落点。烟囱按攀爬 30 尺收取 60 尺移动，力量（运动）低于 6 则坠落，6 至 9 耽搁十分钟，至少 10 正常到达。蛇攻击每轮第一个惊扰它的人。另付地形、失衡、掩埋和起身代价。守军离岗即登记转移，迟到者继续赶路，最多核对五个行动机会。爬烟囱需要十分钟的记录没有进入会合后续。
- `local` 保留实际到场人数。`fill` 从下层溪道弯角四个事先给定的位置补足缺额，补位者只在第二次机会、原守军先走完时出发。按移动预算真正走到目的地。这个强制保证人数的对照额外假定有待命者且能及时得知缺口。它没有改变原守军的决定，不能推断现场必有这种通讯条件。原守军迟到仍会继续到场。
- `join` 看见还有行动能力的目标再出手。`report` 让有条件的第一人尝试[回报](responder_news.js.inc)。要实际走到水池室、交给仍能行动的接收人，才能次轮松动支撑、再下一轮[放水](responder_flood.js.inc)。已发出的信号在全员失去行动能力时仍要[继续结算](responder_finish.py)。只在水道和入口受冲击的角色会被卷走。第二次放水需要新信号，当前没有模拟。
- [队员能确认的敌人](responder_defense.js.inc)包括直接看见的调查者和刚才攻击过自己一方的守卫。看不到人时可复查近一轮的射击方向，不能反复追索旧消息。开战结果和驾驶者交货独立观察。三人控制现场或能照看稳定伤员时，接续既有的[撤到路口、两地休整、会合和返回](approach.md)。没有让驾驶者提前知道伤势。
- 会合后再次进洞，按本题保留第一趟造成的伤亡、调动和水池状态。走 [H4 西路](responder_west.js.inc)。桥哨发现迹象后需要实际移动才能报信。原守军已不在水池时不能替他们拆支撑。前排按被动察觉和防护决定，先处理有威胁的敌人，受伤后检查[邻近急救](responder_aid.js.inc)及现有法术。进入 H6 时核对仍在此处的人员。按既有谈判、休整、烟囱、H8 战斗、证物、赎金和返程程序结算。以实际交付记录为准，不能用启动谈判之前的停止原因替代后来发生的结果。
- [安全等待](responder_carry.js.inc)单列。需要无人先过岩架、只有一人倒地且稳定、能接触并搬运、无当前追击或洪水威胁。额外假定退回的 120 尺和停留处都安全。去程半速，付搬运动作，按实际苏醒时间和回程重新耗时，不恢复法术位或物资。只试一次再进场。该条件只影响没有触发调查的记录。
- 护卫出发后值守如何交接、过夜后洞内重新布防、四人同行时如何接触、撤开与未决战斗的继续处理仍需分别验证。H4 首次过路最多观察 12 轮，犬舍接敌上限 36 轮。截止时的死亡、尚未确认脱险以及人质结果未决要区分。全员倒地不自动等于全灭。整段仍是有边界的路线重放。

## 怎么看数据

[核验](responder_verify.py)与[地图复查](responder_physical.py)分别验算两轮时点、行军、攀爬与受伤、交接、实际救人和送达。每轮原先攻顺序保留。调查者抵达前，交锋记录必须复现上一版，人数对照只许改变调查骰面。同行原守军和补人组在抵达前的伤势、站位、离岗人选和来路一致。没有补人时整段结果必须相同。

| 选项 | 调派顺序或分歧 |
| --- | --- |
| `reserve` | 水池两人、克拉格的一名护卫、最后一名管水池的地精。 |
| `avoid` | 先派水池三人，最后派护卫。两者都避开有蛇的岩架。 |
| `call` | 依次从水池、克拉格的护卫、人质洞和水池调人。 |
| `listen` | 同一顺序，房内至少一名候选地精感知（察觉）过 DC 15 才响应。 |
| `pools`、`barracks` | 水池三人后接人质洞，或先派人质洞。 |
| `delay` | 分派，但原岗每个人先用一轮确认声源。 |

按 H3 的专门时点直接响应是项目解释。隔室察觉是条件对照。只有 `reserve`、`call`、`listen` 另测优先报信，其余只测直接接敌。没有把这些做法混成一个发生概率。

[八张表](../../docs/work-notes/responder-20261222/)中，`full` 指法师队，`ref` 指替补队。`square` 固定五尺，`alternating` 交替五尺十尺。等级 0 表示合看两级。每个开局的 `roll` 使用原骰，`mean` 使用原骰和另外三个[补跑骰面](responder_exact.py)各四分之一，另列指定人数 1 至 4 的结果。

1. `executions.csv.gz` 每次实际执行一行。未触发调查的共同路径只存一次。记录调离名单、准时和迟到、巡逻者见敌与攻击、调查者与桥哨各自的报信结果、剩余资源、死亡、到达和交付。时间从官道时钟起按秒计。`cut` 是停止观察现场的时刻。此后只继续核对独立货车签收，不能因为等到第 72 小时就把未解决的救援当成确定失败。
2. `arrival.csv` 只看触发调查的开局，按实际到场统计。分母包括各队实际走到此处的记录，两种涉水重复同批种子。`noPool` 是三名水池地精全部调走的场数，回报者稍后可能回来。`patrolSight` 统计发现仍能行动者的巡逻者人数，`patrolShots` 统计出手次数。
3. `paired.csv` 按双方都会分队的开局求已确认交付。两队均签收，净增为 25 乘以送回率之差。`delta` 是补足后减只调原守军的净增变化。`gapMin/Max` 允许各队全部未决救援向两端发展，`deltaMin/Max` 只对实际补人的分支放宽，其他相同后续相减抵消。`omitMin/Max` 每次去掉一对开局查单例影响。这些区间不表示抽样置信度。
4. 同表 `source=all` 的 `roadDelta` 固定[原进场取样](approach_post.py)的四段各 16 个种子。以每级全部 64 个开局为分母，给双方各自选了分队的记录算交付变化。只改变三人先行的增援规则，其他路线保持不变，因而只估计改裁定的影响，不估计未运行的绝对成绩。两种涉水不互相加权。
5. `shared.csv` 以两把尺两支队伍都分队的开局检查交付与死亡。任何一方有过调查为 `alert`，四种都没有调查为 `quiet`。死亡分本人及全队，`cleared` 要实际送回且四人未死，不把未确认死亡当成已脱险。
6. `chamber.csv.gz` 只用 `quiet` 中实际进入 H8 的开局。[交换房内量距](responder_chamber.py)用于解释差异。原量距那一次移除观测记录后须与主试验逐项相同，另一种量距进入 H8 前要有相同的队伍、装备、时刻和先攻。逐段复核墙角、斜步、攀爬与移动。一条混用两种量距的诊断永不进入主评。只在主量距有实质几何冲突且另一套完整核验通过时整批回退。两套都出错时先隔离。
7. `checks.csv` 只看原骰，分别复核加入 H4、急救和安全撤回之前与之后的交付。最后追加的留守调度直接用完整程序，不倒造缺少前段的记录。`changes.csv` 定位每次交付改变的开局。`history.csv` 继承以往核查，仅把本次四面等权、分批分级的记录各计一次。

## 重建

沿用[犬舍试验](kennel.md)的环境和已验证的 `$z/road`、`$k/watch`、`$k/life`。把工作目录放在同步目录外。每个物理核心只用一个硬件线程。选一个新目录或复用程序指纹一致的断点。

```bash
r="$w/responders"
mkdir -p "$r"
run_adventure_module responder_runs "$k/watch" "$r/source" "$n" join
run_adventure_module responder_runs "$k/watch" "$r/source" "$n" report call listen
run_adventure_module responder_common "$k/watch" "$z/road" "$r/source" "$n"
run_adventure_module responder_passage "$r/source" "$r/passage" "$n"
run_adventure_module responder_aid "$r/passage" "$r/aid" "$n"
run_adventure_module responder_shelter "$r/aid" "$r/cover" "$n"
run_adventure_module responder_exact "$r" "$r/faces" "$n"
run_adventure_module responder_reserve "$r" "$n"
run_adventure_module responder_finish "$r" "$n"
run_adventure_module responder_chamber "$r" "$n"
run_adventure_module responder_report "$k" "$z" "$r" "$r/results"
diff -qr "$r/results" docs/work-notes/responder-20261222
python -B -m strength.responder_view
python -B -m unittest test_responder
node --v8-pool-size=1 tests/adventure-responder.test.mjs
```

[清单](../../docs/work-notes/responder-20261222/evidence.json)核查来源、程序、上轮清单、分批结果及公开文件的指纹。不同压缩库可另查解压后的内容。此处不发布职业分数或生还权重。
