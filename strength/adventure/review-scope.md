# 给重评选对目标和分母

[每个等级的目标索引](../../docs/work-notes/new-targets-20261226/selection.csv) · [分项覆盖](../../docs/work-notes/new-targets-20261226/summary.csv) · [提前截住卡斯](../../docs/work-notes/2026-12-26-branch-goals.md)

[二级与七级的逐人试算](../../docs/work-notes/2026-12-26-patients.md)由 [patient_delivery](patient_delivery.py) 验收。读到的任务收益只适用于该处已执行的分支。

[书的去向和救出受控者](../../docs/work-notes/2026-12-26-commissions.md)分别核实委托入口和共同结果。由 [hook_choices](hook_choices.py) 核查终点和机会，[hollow_rulings](hollow_rulings.py) 核实特殊法术与双委托试算。

[防护、附身与四项交付](../../docs/work-notes/2026-12-26-spirits.md)分别由 [spirit_cases](spirit_cases.py) 和 [quest_returns](quest_returns.py) 核实。

[另十一项验收](../../docs/work-notes/2026-12-26-chapter-endings.md)使用 [chapter_endings](chapter_endings.py)，与[原书对应各段](ending_sources.json)一起检查。[十六级尖塔](spire_delivery.py)为 `pilot`，安全停靠和四人抵达各一半。见[接送实测与分项](../../docs/work-notes/2026-12-26-landing.md)。[五级画像](lily_goals.py)为 `pilot`，八个验收事实只占一个题位。默认按四人等份读取，每人解咒和脱险分别占本题 1/16 和 3/16。优先找人用同一次行动另算对照，不能并入主评。见[确认主次的依据](../../docs/work-notes/2026-12-27-choices.md)。见[复测与尚未解决的部分](../../docs/work-notes/2026-12-26-lily-verdicts.md)。

```python
from strength.adventure.lily_goals import PEOPLE, Receipt, read, paired
from strength.adventure.mission_registry import current
facts = read([Receipt(name, ended=60) for name in PEOPLE], at=120)
goal = current(5, "spa")
result = paired(goal, facts)
assert goal.value(facts) == result["equal"]
assert all((float(s.low), float(s.high)) == (0.25, 1) for s in result.values())
```

## 先核实这个等级有没有这道题

十级 [Pangil](../../docs/work-notes/2026-12-27-pangil.md) 使用实际观察的 `report`、`cleared` 和 `saved`，各占 1/2、1/8、3/8。按时点核对先后。确认安全获救包含先前已解除腐化，未解除腐化就已经死亡不能再算获救。同理，四级《空心矿井》确实消灭了邪魔时，全村诅咒已经解除。

四级《空心矿井》从 Paloma 的请求开始，两队均按[三个实际结果](../../docs/work-notes/2026-12-27-homecoming.md)验收。用 [Contact.known](foundry_trail.py) 只取当时已经掌握的消息。即使没先见到母亲，也可能从别处找到工场、救人并完成交付。用 [Commission.report](foundry_landing.py) 按实际观察时点验收。确认分离前后的事实，杀死仍受控的宿主不得取得活着送回的分。见[验收和时限](../../docs/work-notes/2026-12-27-hollow.md)。

新评测先调用 [mission_registry.current](mission_registry.py)，参数依次为实际等级和题目。它继承 `current_bank.plan` 的选题与份额，核对 [continuity_start](continuity_start.py) 的出发依据、[review_goals.mjs](review_goals.mjs) 与各题现场验收的分工。不能把早期候选简介或标题直接作为完成条件。以下例子里，已取件且撤出、仍没确认交付时，保留整个交付范围。未执行的题不能调用这个例子补值。

```python
from strength.adventure.mission_registry import current

goal = current(13, "colossus")
assert goal.kind == "pilot"
outcome = goal.value({"delivery": None})
assert (outcome.low, outcome.high) == (0, 1)
```

`registered` 有既定分项，`pilot` 有本次对照口径，`pending` 仍无已经核定的完整分项。前两种也不能凭此认领正式测量。现场先据实际记录区分明确达成、已证实失去和确有未决后续，分别交给 `True`、`False` 或 `None`。没有进入的支线、缺失的执行器或未知的角色能力不得借用这个三值入口。4E 失窃前的路线另由 [sanctuary_branch](sanctuary_branch.py) 核对。批次、配法和跨等级的后续步骤见[区间验收](interval-review.md)。

在仓库根目录用 Python 3.12、Node 及项目的公开资料子模块复算。下列命令只核验，若给第一条命令追加一个全新的外部目录参数即可重建表格。旧版 `review_scope.weights` 只负责分项，不校验每个题位的适用等级。

```bash
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1
python -B -m strength.adventure.assessment_scope
python -B -m unittest discover -s tests -p 'test_adventure_mission_registry.py'
```

## 原有题卡的独立核对

[本轮记录](../../docs/work-notes/2026-12-25-volunteers.md) · [按等级看题位](../../docs/work-notes/review-scope-20261225/bank.csv) · [分项与实际份数](../../docs/work-notes/review-scope-20261225/objectives.csv) · [送货的 52 组上下界](../../docs/work-notes/review-scope-20261225/receipts.csv)

有些单题已经改过，历史程序仍要按当时的条件复算。新任务从 [review_goals.mjs](review_goals.mjs) 读目标，从 [review_scope.py](review_scope.py) 读分项。两处都只核对这次要用的版本。正式发布仍需签收整套执行记录。

| 题目 | 采用哪份证据 | 旧条件怎样保留 |
|---|---|---|
| 1A | [送货](wagon.md)核对完整货物在车上，巴森在村里接收这辆车。货物占 75%，希尔达活着送回占 25% | 两车通过路口留作单独对照。不能把一张接收凭据填两次 |
| 1B | [菌洞](fungi_goals.mjs)由 Sinensa 实际赠礼 | 午夜时限只作压力对照 |
| 1E | [山门](recovery.md)要求四名原队员进入同一守备区，撤离分另验原队如何把人带回 | 走过其他层不代表进入守备区 |
| 2D | [火场](respite-card.md)在每个人活着到达安全区时验收，后续离开或遇险另记。见[实际执行入口](fire_receipt.py)和[按行动配对的后续版本](tavern_dice.py)。[海湾](harbor.md)查两颗宝石是否按时离开且实际装回 | 三轮塌顶和入夜前就装好分开对照 |
| 3D | [仪式](breach_contract.mjs)以有效窗口内真正开门为准。后续个人回程和通路关闭仍要各自成立 | 是否持续护持和受伤另记 |
| 4D | [撤退](passage.md)必须有同一局面下兼容其他战果的退路。[两路撤回](outpost.md)允许原队员安全分开 | 不能以简单的全员同处一地代替能力验证。旧图的体型问题见[后续修正](pursuit.md) |

1E、4D 和 [4E 的 18 级](sanctum.md)必须另核对实际证据。`reviewGoal` 对这三题返回 `independent: true` 和空的 `monitor`，分项仍可查。4E 要给实际等级。归档时显式选 `archive`。1A 和 2D 的目标从验过的原生运行包取出，保留包和目标文件的指纹。核对入口不会改写封存包。2D 在副本中更新救援的验收时点，再与新目标逐项核对。旧版的 `current_contracts.mjs` 负责当时的题卡和 1B 调整，单独加载它不能覆盖其后各题自己的改动。

## 从已判结果读上下界

```python
from strength.adventure.review_scope import confirmed_bounds

low, high = confirmed_bounds("1A", 1, {"cargo": True, "guide": None})
assert (float(low), float(high)) == (0.75, 1.0)
```

只有现场程序已经判定的完整交付、确认失去、尚未确定才能分别传入 `True`、`False`、`None`。函数不替场景判断因果。缺项、重复使用旧式两车编号或把数字当作布尔值都不能过。对 1A 历史的一车分支，只用逐场记录核对分母和已知区间。没有把这些旧场次当作当前模拟的独立开局。

## 为什么还不能写入总榜

后续已加入[新版区间接口](interval-review.md)，可以接收证据完整、仍有真实未决结果的整组任务。下文保留当时的题位统计和点值入口说明。缺失题目或整段未实现的角色仍不能进入正式成绩。

[试排](current_bank.py)按阶段先给每级同等份额，再由同级不同任务分用。四阶段分别为 11、13、14、15 个题位，含 28 个既有题位和 25 个候选。跨等级使用的同一题会占不同等级的题位。移出的《埋葬的王朝》没有重新进入。十三级先取香炉只替换民团那个位置。

[范围表](../../docs/work-notes/review-scope-20261225/bank.csv)依据出版封顶逐条筛选。原来的 559 个非具名身份和 9 篇具名构筑合计 568 个身份。具名构筑的 10 条分支用于计算，不增加身份权重。级别与题位加上这些路线后有 29,479 个组合，还没有展开环境、常规配法、队友或次数。表中 `thisStudy` 仅标这一次两道十三级任务的轮换观察，未包括七级的局部检定或往期实测。该列为零不说明别处没有试过。

[十三级两题合看的对照](../../docs/work-notes/review-scope-20261225/paired.csv)沿用各占阶段冒险日 1/12、冒险日占总体一半的假设。列名末尾数字对应[本轮角色编号](../../docs/work-notes/volunteers-20261225/parties.csv)。只给这两题对应的线性贡献，不代表其余等级、作战和非战斗能力，也没有换算到公开评级。正式入口 [repeated_scoring.py](repeated_scoring.py) 仍验证整级、同一协议、双批次和完整的可评分证据。现行发行的队伍维度和试排的 286 组轮换尚未统一，不能把同一结果复制进两个固定队伍。

## 验收

```sh
python -B -m strength.adventure.review_scope
node tests/adventure-review-goals.test.mjs
python -B -m unittest discover -s tests -p 'test_review_scope.py'
```

对照原始程序时，分别传入[货车版本](wagon_edition.py)和[海湾版本](harbor_edition.py)生成的、目录名等于完整版本指纹的运行包。

```sh
python -B -m strength.adventure.review_scope --compare "$wagon_bundle" "$harbor_bundle"
```
