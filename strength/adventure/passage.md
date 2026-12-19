# 没走的退路怎样计分

[条件和结论](../../docs/work-notes/2026-12-15-passage.md) · [原来八种计划](exit.md) · [分开掷骰后的换人结果](../../docs/work-notes/adventure-policy-evidence/passage-20261215/net.csv) · [按时机比较](../../docs/work-notes/adventure-policy-evidence/timing-20261215/groups.csv) · [先定计划再换人](../../docs/work-notes/adventure-policy-evidence/choices-20261215/plans.csv)

## 哪些分可以用重放证明

[原题](../../docs/work-notes/tier-adventure-days/cards.md)要求 4D 在五轮内清出全队可通行的退路。这个目标占 42.5%。本次把“当时能撤”与“后来实际撤了”分开。四人实际通过就按原分值计一次。若有人留下，只能用同一时刻、同一支队伍的完整重放证明通行能力。另 42.5% 仍须实际使工坊失去施法魔像，15% 仍须实际阻止法师自由行动。所有条件均在原窗口核对。

[计分程序](passage_score.py)读的是两条各自走完的记录。它只能返回分数、依据与记录摘要，不能改变队员、位置、生命、资源或时钟。

1. 沿原计划，取第一根柱子停响且当次施法结算完毕的时刻。先后两次尝试时，以真实成功的那一次为准。若没停壳，另查计划预定的最后一轮首次实际尝试后的退路。反制时按规则保留动作和支出记录。没等到那一轮，不能事后往回挑一次失手充当最后一次。
2. 两条路都从入场重建。对齐当事人的观察、轮次、行动序号、报价、付款、反应和检定，比较动作前后各自的现场摘要。成功当轮离开可用剩余移动，不能再使用已经花掉的主动作。第一根柱子停响后，13 室其他人也按自己能观察到的情况收手。11c 的分工照旧。没人因为裁判知道另一室成功便获得消息。
3. [撤离决定](passage_orders.mjs)先查当轮就走。原来已有同一状态下留到下一次行动再走的完整记录时也查这一条。尝试失手的对照只查预定末轮出手后就走。逐人核对两段各 20 尺的移动、失能、接应、携带、借机攻击和付款。四名原成员都须在第 30 秒以前实际过线，伤员可被带过去。不能以三名幸存者过线代替四人，也不能把不同路线各自送到的人加起来。
4. 证明退路的那条路线也要保住原来准备合计的其他得分成果。不能借另一条路的停壳或本体结果。实际留下救治、伤亡或继续施法，仍按原来的选择结算。要用撤出后的位置、节约的法术位或存活队员做下一件事，必须改走那条路线并重放所有受影响的后续行动。
5. 原来没过线且证据不足时，列作 `unproved`，计入已证明的分数仅含其他已得项。未查到可行路线不表示穷尽了人物能力。封路组只封 13 室末段，不能推断其他退路也不存在。两条通道只走直线，本次没有斜步。[整批量距与回退](grid.md)的条件保持原样。

[适用清单](passage_targets.json)逐项对应 [20 张题卡的结算条件](card_contracts.mjs)。4E 逐级列出，共 55 项。只有 4D 的退路允许采信重放。1B 还要证实一个人能在安全时段到达，2B 已有居民分批出发的实际时刻。两项标为 `review`，仍看实到。其余项目沿用原来的事实判定。1E、3D 的撤回、2E 的通路交接和 4C 的撤离数量均不能据通行能力提前兑现。

## 为什么要重做两室对照

本次仍从十七级队伍已经分处两室开始。把行动改成两室分别有自己的骰序，是为了核对同一件事。13 室仍面对相同的法柱和魔像时，11c 的游荡者少做一次动作，不应因此让另一室改掷一个点数。

- `plain` 复用[原始八计划](../../docs/work-notes/adventure-policy-evidence/exit-20261215/)的 1,568 组开场。新增按现场重放退路。`vessel` 对应组只补 11c 游荡者的偷袭，主骰仍共用。两组用于定位旧程序的问题。
- `without` 和 `with` 使用同一套[分回合掷骰程序](passage_windows.mjs)，仅开关偷袭。骰序取决于开场种子、回合和先攻位置，使用原来的骰子实现。反应属于正在结算的窗口。窗口内行动不同仍可能改变后续用骰顺序，不能保证所有同名动作都拿到相同点数。每次核对 13 室到首次停壳为止的检定经过。两组各有原确认组 512 条、新组 256 条和另列的封路组 32 条。每组条件都走八种计划。
- 同一开场种子在不同站位、救助顺序和角色下重复使用。不同计划之间也共享开场。所有分母是场次或成对路线数，不能当成同样多的独立玩家。不同开场名单不直接比较总数。

[原书第 23 层 11c 和 13 室](../../5etools-src/data/adventure/adventure-wdmm.json)将石台上的本体写成昏迷、可正常受击的身体。沿用工坊原程序将其按活体处理。在这个片段里，游荡者已在石台旁 5 尺，携带原定装备，不额外赠送物品。按[游荡者职业表与偷袭条件](https://www.dndbeyond.com/sources/dnd/br-2024/character-classes#Rogue)、[昏迷](https://www.dndbeyond.com/sources/dnd/br-2024/rules-glossary#UnconsciousCondition)和[重击](https://www.dndbeyond.com/sources/dnd/br-2024/playing-the-game#CriticalHits)结算。十七级额外 9d6，同一回合至多一次。先查是否命中、是否有优势或满足有效队友条件。重击时实际增加的伤害骰也掷两遍。苏醒后重新看倒地、起身和队友位置。额外骰单独取数。本组没有替玩家支出偷袭骰使用其他效果。[人物和条文核对](passage_edition.py) · [独立复核](passage_audit.py)

原书说明见过画像的人可以认出本体。这里假设已选定目标和分工，未测得取得该情报的概率。灵体仍在壳内时，即使本体已经无法再用，15 分也没有兑现。施法魔像和本体两项目标要分别核实。

## 查一场或一组结果

- [逐场表](../../docs/work-notes/adventure-policy-evidence/passage-20261215/cases.csv)用 `arm, cohort, layout, care, seat, plan, seed` 定位。`observed` 是只认实际越线的比较分，`verified` 还承认同一状态下已证明的能力。`immediate`、`next-turn`、`last-attempt` 分别表示停壳即走、下一次行动走、预定末轮失手后走。`incompatible` 记录立即走会失去本体成果的情况。`changedLife` 与 `changedPayment` 记录获认可的另一条路是否改变成员死亡状态、剩余法术位。队伍生还另列。
- [每组结果](../../docs/work-notes/adventure-policy-evidence/passage-20261215/groups.csv)中 `eligible` 为全队有退路，`together` 为同时停壳，`triple` 再要求阻止本体。[能力开关](../../docs/work-notes/adventure-policy-evidence/passage-20261215/pairs.csv)比较同一个游荡者有无这项额外伤害。换人表始终只换第二位的牧师，另三名队员保留。两类差值分别报告。
- [后续骰点](../../docs/work-notes/adventure-policy-evidence/passage-20261215/futures.csv)有四个有意挑选的边界例子。每个例子先复现原来的两条路，另把实际路线的后续随机数按回合、行动者与回合内次序对齐。多出的取数用预定的独立序列。另开 64 对新后续。装入裁判记录器会改变程序摘要，先复核原始两条路除程序记录哈希以外的全部观察字段，再在同一新版本内核对分歧前后的状态。所有结果只用来检查原因，不给原路线多次抽取成功的机会。
- [约定时机](passage_timing.py)从同一时刻入场。13 室人员从第一、第二或第三轮开始尝试，按原约定照顾伤者。等候时不额外安排防御、其他施法或免费侦察。敌人和 11c 不等他们。撤离期限不延长。两种站位、两种救助约定、角色与替补都分别走完。三组都复核立即走和可用的延后撤离。原计划与前表 `with/joint` 逐场对齐。
- [另外 64 个开场](passage_choices.py)用原确认组的 64 个种子选计划，先前用于探索的 32 个种子不参与。分别比较固定时间、优先实际交付、优先含退路能力的任务分、优先三项兼得、优先全员安全。每一边都按自己的平均表现选，平分先动手。固定后再揭示两个各 32 个种子的测试组。表内 `triple`、`crossed`、`safe` 是比例，`wins/ties/losses` 比较两队已验证的任务分。没有把这些取向假设成玩家群体比例。

## 复算

已有公开记录时直接重建。程序会对照工作目录中的代码、题卡权重和结果，拒绝不完整的记录。

```bash
python -B -m unittest discover -s tests -p test_adventure_passage.py
node --test-reporter=tap tests/adventure-passage.test.mjs
```

要从规则源重新执行，先准备项目子模块。所有可重建的运行目录放在同步区外，工人数不超过可用物理核心数。下列命令每批只调用一次，最后比对公开记录。

```bash
w=$(mktemp -d)
export PYTHONHASHSEED=1 DND5R_SOURCE_ONLY_ROSTER=1 NODE_OPTIONS=--v8-pool-size=1
python -B -m strength.adventure.passage_trials "$w/plain" --workers 8
python -B -m strength.adventure.passage_trials "$w/vessel" --rogue --workers 8
python -B -m strength.adventure.passage_matched "$w/matched" --workers 8
python -B -m strength.adventure.passage_futures --run "$w" --workers 8
python -B -m strength.adventure.passage_report --generate "$w" "$w/report"
python -B -m strength.adventure.passage_timing --run "$w/timing" --workers 8
python -B -m strength.adventure.passage_timing --generate "$w/timing" "$w/report" "$w/delays"
python -B -m strength.adventure.passage_choices --run "$w/choices" --workers 8
python -B -m strength.adventure.passage_choices --generate "$w/choices" "$w/fixed"
e=docs/work-notes/adventure-policy-evidence
diff -qr "$w/report" "$e/passage-20261215"
diff -qr "$w/delays" "$e/timing-20261215"
diff -qr "$w/fixed" "$e/choices-20261215"
```
