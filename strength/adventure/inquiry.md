# 复算矿区核实和旧城出口

[评测笔记](../../docs/work-notes/2026-12-18-inquiry.md) · [原作定位](inquiry_sources.json) · [实测清单](../../docs/work-notes/inquiry-20261218/audit.json)

## 复算

从有对应公开资源和子模块的工作树执行。中间卡片、规则库和工作包都放在同步目录外。并发数按实际物理核心数选，最多 16。

```bash
set -eu
d=$(mktemp -d /tmp/5r-inquiry.XXXXXXXX)
workers=8
export DND5R_SOURCE_ONLY_ROSTER=1
python -B -m strength.adventure.social_roster "$d/hands" "$workers"
python -B -m strength.adventure.inquiry_cards "$d/hands" "$d/physical" "$workers"
python -B -m strength.adventure.inquiry_report "$d/hands" "$d/physical" "$d/results"
diff -qr docs/work-notes/inquiry-20261218 "$d/results"
PYTHONPATH="$PWD:$PWD/tests" python -B -m unittest test_inquiry test_social_evidence test_adventure_grid
```

[先前的技能核对](adventure_followups.md#复算王子和学者的交谈)仍然生效。程序用每张卡的摘要配对速度、豁免、额外施法选择和法术位，核对聚合后还原旧卡分布。参考材料包括 93 处书文、规则与法表位置和 8 处 UA 或合作方资源。卷轴资格另外核对资源快照中的 199 条许可记录，筛出对应等级实际参评者。普通卡用原书目下的开场份额，署名构筑用实际职业等级。两队按自己的手牌分工。

## 怎么读表

`anchor` 为第四位队员，`Ref` 表示普通同伴，`Bard` 表示固定诗人。护卫和向导仍按各自属性与明示熟练。两张分项表的 `Net` 列为同条件换人的差。概率列单位为百分数，差为百分点。时间、动作和轮数保留原单位。遇到代价增加或条件不同，先看两队原值。各列有共同前提，不串乘成通关率。

### 七级

- [证言核实](goldwarren_inquiry.py)与 [timelines.csv](../../docs/work-notes/inquiry-20261218/timelines.csv)按出洞后分钟数列出例子。第 0 分钟开始报告。截止时刻可以交付，实际离场时刻已经不能再拘押。先分别看请求、证人就绪、问完、回报和处置。私下给过提示的矿工后来无法出面时，保留早先的线索。主管或受信任且获得授权的手下要确实听到能印证的内容。即便报告送达，仍须处理当事人的辩解。
- [纸条](goldwarren_floor.py)和[条件组合](goldwarren_routes.py)生成 [mine.csv](../../docs/work-notes/inquiry-20261218/mine.csv)。固定有人操作转盘，指定观察者在盘外，距可拾取格十尺，能赶在 Kirina 前正常移动并有空手。操作本身花掉操作者一个动作。观察者按已知察觉能力选，不因日后会掉纸改变行动。亮光条件不额外假定全员有黑暗视觉。指定观察者若在盘上，另过自己的豁免。
- `drop / spotted / heldCopy` 逐步记录掉落、抢先发现和持有。`paper` 仅书证路线，`paperOpen` 为这条路尚未解决的部分。`supported / self` 比较授权代查与亲查。`noDrop` 去掉掉纸事件。`awaited` 真的采用回报，`closed32` 为第 32 分钟止的限制下错过的部分。`open` 仍缺依据，只有打印路线到达率，不能当作全部解法已失败。
- `wait / noDropWait / bothWait` 按所有开场计算因采用有效回报额外花掉的分钟，分为有纸条机会、无纸条、还可取祭司笔记。`heldWait` 只在成功拘押的开场中计算。本组获得支持后无需额外反驳，计入的等待都通往成功拘押。天数或分钟上限不能从此例外推。
- `noReport / untrusted` 分别丢失回报、派未获信任的人。`kirinaFirst / separateRecovery` 比较被抢先收回、另有目击收回并能接触偷取的机会。`opportunity` 明确给掉纸事件。`dim / dark` 为微光、没有可用视觉。`observerFalls / reach / spentBonus / dashBonus / dash / rubble` 依次检查观察者也要过豁免、较远的移动、已用附赠动作、实际使用附赠疾走、主动作也可疾走、途经碎石。均只查纸面路线。
- `bothSources / pageOnly / dismissed` 另准取祭司笔记，区分两处来源都开放、只有祭司笔记、当场被送客。取页前须认出研究且有理由，假设拿到的纸页能实际比对。`noMiner / noAttack` 分别缺失矿工和亲眼目击，`noAttackOpen` 保留缺少目击时未定的部分。`doubt / plainDoubt / left` 仅知王子缺乏信心，分别看友好、普通态度和友好条件下辩解被采信的部分。`friendly / hostile` 只改变摊牌时 Kirina 的态度。

### 十三级

- [联络](dynasty_contact.py)生成 [contact.csv](../../docs/work-notes/inquiry-20261218/contact.csv)。`active` 表示开场法术中含短讯术的份额。`personal` 是已确认的个人卷轴路径，空白表示待查。`stricter` 单列兼职三环资格的较严解释。`viaScroll` 只计本组已落实的卷轴成功机会。`unmapped` 为这条路仍无已确认读者的情形。未找到资格的开场仍有未决联络，不作为失败计分。`spentNoMessage` 是读卷失败并失去卷轴。未用卷轴与原文明写此前已用卷轴的联络不同。
- `openWithoutRelay` 无其他手段时待补。`liveRelay` 另给委托人有意联系、传感器仍在、看得到收件人且距离合适的条件。`newCast / familiar` 假设能重新施法一次，分别按见过和熟悉计算学者的豁免。三种都不保证队伍随后通过传送门。
- [离开旧城](dynasty_exit.py)生成 [exit.csv](../../docs/work-notes/inquiry-20261218/exit.csv)。每条只统计待评者能独立支付的起手配置份额。没有给小队预知塌方后的专项准备。`oneWave / waves / oneFewer` 依次为一次通过、允许分批、先花掉一个最高环位后允许分批。按少施法优先，同次数先尝试较低环位。每次只处理还没通过的人，上一批确认抵达后才开下一次专注。气化时无法交谈或操作物品，确认条件必须另有依据，例如出口直接可见且有人能观察。看不到、没约定其他办法时只保留一次通过。`casts / turns` 是这组开场支付次数与轮数，未能执行记零次支付，不能由此推断更快。`shape / withoutIntervention / passage / singleObject` 针对不同石材和尺寸，各自查塑石术、有无可用神圣干预、穿墙术和可单独解离的物件。没有普通缝隙时不把风行术当作气化形体。
- [旧城局部结果](dynasty_evidence.py)生成 [palace.csv](../../docs/work-notes/inquiry-20261218/palace.csv)。`detected / pain` 看能否辨认柜子陷阱，以及决定打开但未解除时，事先选定的高体质豁免者会否失能。两列各自独立。`sensorCandidates` 只查队伍是否带了识别隐形及解除魔法的候选法术，未核定材料、时间与能否施放。`oneWay` 看出传送门单向。
- `motifs / found / touch / bonus / relay` 在亮光对照中依次查察觉不同图案、定位正确雕像、本人本回合触及、实际使用附赠动作疾走、可请后手同伴接力时开门。接力额外要求能指示目标、同伴有空手、移动和交互机会。`twoTurns / twoDim` 改给两个本人回合，后者采用房间原有的微光且不补强视觉。没得知正确位置时不能提前直奔正确雕像。这里没有把魔像攻击和伤亡算成零，遇敌前后未测部分需另接续。
- `freedWithTools` 限定有实际工具且能接触。拿到法师钥匙的分支无需开锁。游荡者使用工具时须核查熟练与可靠才能，不能重复加熟练。`grateOnce / grateThree / actions` 受限于一次或三次推格栅机会，第一次成功即停，最后一列是三次上限下的平均动作。三次只是压力条件。`noScale / kept / allSpent / lostPapers / alchemist` 依次为只有药、药和鳞片都有、药已用完、未保住卷宗、另有实际供述，保留之前关于觐见的条件。金龙提供情报不代替炼金师的供述。

### 量距、复核与比较

[局部格路](inquiry_paths.mjs)统一使用格心坐标，单位为尺。原点是观察者当前位置，横轴向东、纵轴向南，终点是交互格旁的一格。没有用官模可点击区域的中心推断实际站位、墙角或战斗中一定能穿越的路线。固定无阻挡及指定碎石，传入尚未付费的新回合。两种量法走相同的路，交互单独测到物件。对照用相同的已知信息，先通过[独立复核](inquiry_paths.py)再用[整批回退](grid_policy.py)。不使用位置的章节事件沿用原文时间。

[量距差异](../../docs/work-notes/inquiry-20261218/differences.csv)按两队任一方是否变化列出。[条件汇总](../../docs/work-notes/inquiry-20261218/directions.csv)和[反向明细](../../docs/work-notes/inquiry-20261218/opposite.csv)使用未舍入数字。[历次记录](../../docs/work-notes/inquiry-20261218/history.csv)按来源和队伍分列，不合并为独立样本。
