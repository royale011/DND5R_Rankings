# 复算失能后的接应和候选任务

[火蛇与苏醒](../../docs/work-notes/2026-12-18-seagrow-aftercare.md) · [冰原与沉船](../../docs/work-notes/2026-12-18-journey-and-salvage.md) · [证据与交涉](../../docs/work-notes/2026-12-18-chain-windows.md)

这些程序不写公开评分。使用项目当前的 Python、Node、已固定的规则子模块和外部空目录。每个命令新建自己的产物，重测时另开新目录。小样、运行包和大量中间文件始终留在同步区外。

## 核对已保存的结果

```bash
export PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1 PYTHONPATH="$PWD:$PWD/tests"
python -B -m unittest test_seagrow_blackout test_frozen_journey test_salvage_watch test_chain_windows
node tests/adventure-fungi-aftercare.test.mjs
```

[1B 验收](../../tests/test_seagrow_blackout.py)重建表格，对四名原队员分别核对净增和归属，检查错配、回溯改写、失效计时与独立掷骰。[旅行](../../tests/test_frozen_journey.py)、[交箱](../../tests/test_salvage_watch.py)和[剧情条件](../../tests/test_chain_windows.py)另用规则推算、临界点和原生角色包重算。

## 从二级队伍重新跑 1B

先按[上一版流程](fungi_retreat.md)重建外部工作目录里的 `$w/primary`。两批额外开场使用同一套已核验的角色和敌人程序。以下保留前一次的 `w` 和物理核心数 `workers`。

```bash
set -eu
d=docs/work-notes/seagrow-aftercare-20261218
python -B -m strength.adventure.seagrow_blackout "$w/primary" "$w/aftercare" "$workers"
python -B -m strength.adventure.seagrow_blackout_report "$w/aftercare" "$w/tables"
cmp "$w/tables/report.json" "$d/report.json"
python -B -m strength.adventure.seagrow_fire_dice "$w/aftercare" "$w/tables/events.json.gz" "$w/isolated" "$workers"
cmp "$w/isolated/fire-dice.csv" "$d/fire-dice.csv"
```

只复算表格可以把第二行 Python 命令的输入换成存档 `"$d/events.json.gz"`。每一行都有自己的开场编号，`cases.csv` 的 `id` 是本轮顺序，`panel`、`original` 和 `role` 一起定位上一轮记录。普通替补只运行一次，再与法师的两种护甲条件配对。

`archive` 复现上回的战斗终点。`wait` 和 `fuel` 分别代表没有抵抗者时火蛇停止和继续攻击。只有真正走到分歧的开场才重新执行，其他开场复用已经核验的相同结果。`Fresh` 表示在安静等待至少一轮后重新接敌时重掷先攻。等待时仍接续原时钟。每个人的第几次稳定决定该次独立恢复骰，先后醒来不互换时钟。新接敌没有给角色补发资源或告诉他们未来结果。战斗开始后保留施法、装备与威胁区域的原有限制。

`A` 为确认返回，`D` 为死亡。只有旧记录可能含有未定的 `S`。最终验收仍要检查到时截断、在安全区域但没回去等其他状态，此批四种结果中都没有这些情况。收礼需要核对物品易手。不能拿活着返回的队员数代替收礼，不能拿收礼次数代替全员返回。

## 重算新任务的条件分支

本节复现 12 月 18 日的旧试排。新评测请使用[现行选题和复算入口](tier_three.md)。

```bash
set -eu
out=$(mktemp -d /tmp/5r-window.XXXXXXXX)
python -B -m strength.adventure.frozen_journey "$out/ice"
python -B -m strength.adventure.salvage_watch "$out/deck"
python -B -m strength.adventure.chain_windows "$out/plot"
cmp "$out/ice/audit.json" docs/work-notes/frozen-journey-20261218/audit.json
cmp "$out/deck/audit.json" docs/work-notes/salvage-20261218/audit.json
cmp "$out/plot/audit.json" docs/work-notes/chain-windows-20261218/audit.json
```

- 冰原的 `journey.csv` 先按原书任务和每日行军推进，再核对最慢一人、寻路和拿药时间。`before30` 严格早于第 30 天，`by30` 包含第 30 天。`meanBy60` 只对第 60 天末前已完成的分支取平均。`noResult` 与 `lostToDisease` 分开。其他疾病造成的后果、没有取到药、随机遭遇花掉的时间和后续资源尚未接入。口粮表 `stock.csv` 中 `empty` 只有营地物资，`intact` 保留原起装，`self-catered-voyage` 另减去四人九天船程。出现 `missingAtSea` 时，后面还须先解决船上缺口。
- 沉船的 `relay.csv` 单列起箱、交接、翻船后待救与中断。`guide-first` 表示向导的先攻在前、护卫负责最后的起箱检定。表中的 `protected` 是一次确实触发掩护时的结果，`withCast` 才计入施法者倒地和伤害不足的可能性。`clocks.csv` 的 `arrive` 从抵达时开始承伤，`waiting` 从第 10 轮开始承伤。四人队里的其余成员不自动帮忙。这里只研究指定人手的交接机会，余下的法术位是开场条件，需要前段实际付款来确认。
- `windows.csv` 是 15 个候选在当前试排中的有效范围，仍须检查完整的任务链。若同一章先做另一件事，调用 `chain_windows.plan(..., first="censer")`，完整替换该位置，不能增添题量。`speech.csv` 的 `personal` 只看本人，`team` 允许同伴按已知熟练接手。第四位是普通同伴或固定诗人。表中分开列出不同能力模板，尚未给模板、NPC 处境或扮演路线估算出现频率。

本次在 NERO-FLOW 上复现，`5etools-src` 为 `59e39df`。程序与上次对照的差别有实际回归用例。先修了最后一名活人已经稳定、晶体尚未破坏时的提前结束，重放全部 3,200 个开场。重新校验短暂中断不触发新先攻。冰原的快慢行军优势在开发时曾写反，现用独立的累积概率交叉核对。施法检查另外区分了手持长棍与未持、有无材料、姿势和休息。

## 复算王子和学者的交谈

```bash
set -eu
out=$(mktemp -d /tmp/5r-social.XXXXXXXX)
workers=8
export DND5R_SOURCE_ONLY_ROSTER=1
python -B -m strength.adventure.social_roster "$out/hands" "$workers"
python -B -m strength.adventure.social_report "$out/hands" "$out/results"
diff -qr "$out/results" docs/work-notes/social-20261218
PYTHONPATH="$PWD:$PWD/tests" python -B -m unittest test_social_evidence test_chain_windows
```

从有公开规则输入和资源快照的独立工作树运行。按本机物理核心数设定并发数，最多 16。中间卡片和数据库都写在工作树外。核对 [49 个来源位置](social_sources.json)、护卫与向导的模板、开场卡摘要和[验收文件](../../docs/work-notes/social-20261218/audit.json)。书目、卡片或原文改变时要回到对应依据重核。参见[结论和仍待决定的问题](../../docs/work-notes/2026-12-18-social.md)。

- `social_roster` 在隔离进程中扩展原十三列，增加巧手、宗教、历史。普通卡保持原来无新增库存、未获专项情报的起手分布。逐项核对配置和份额后，只有检定完全相同的卡才合并计算。具名路线按各自的职业等级和稿件生成，未并入本职分布。`exchange` 是七级职业熟练对换，另作对照。
- `anchor` 为第四位队员。混合队带普通同伴，固定诗人队带同级诗人。另两人是护卫和向导。参评席换成普通替补后重新分工。每项事先按已知加值及保底算期望总值，优先期望高者，同期望优先保底总值高者。选择时看不到 DC、后续考题或别人将掷出的结果。默认每个关口只派一人，不默认全队试一遍。只用卡面已有加值、适用的可靠才能和银舌，以及剧情明示的优势。有条件能力见验收文件的复查清单，不为它们自动支付费用或加骰。
- `social_actions` 只接收当事人能掌握的事实。两次洞悉各自提供追问理由。确认诉求、是否在场、获得机会和亲自完成分别传入。`social_evidence` 在相同的已知信息下沿原作分支枚举。各次独立检定按 d20 精确计数，后一次使用前一步真实结果。两种主持裁定没有混合比例。
- `social_report` 按同一身份下已有的开场份额对条件概率求平均，表中为百分数，最多保留六位小数。每个 `Net` 列是该项相对同条件替补的有符号百分点变化。包括被赶走、额外花一小时等代价，此类列增加通常更差。表中多个列反映同一事件的不同条件或步骤，不能相加。

### 七级列名

默认全程能交流，纸条因倒地而掉落，一名指定观察者能接触，不偷祭司笔记，存活矿工提供线索，王子能出面。表的每个变化从同一组条件出发，采用对应列明示的改动。

| 列 | 读法 |
| --- | --- |
| encouraged、extraHour、minerFallback | 已鼓励，另花一小时问路，或调查没找到而由矿工指认。另有去学院的十分钟步行。 |
| seeCopy、takeCopy、admit | 抢先发现、够得着并取得、问出合谋。追问合谋不要求先拿到纸条。 |
| paperAndAdmission、private、requested | 书面匹配加口供后顶住辩解。只捡一张纸时，矿工私下提示或仅请求作证的结果相同。 |
| verified、noDropVerified | 主管当面核实补充证言的条件，后者没有掉纸事件。核实机会没有默认开放。 |
| paperAndInference、corroboratedAdmission、noDropWitnesses | 另试允许单份匹配材料加间接证据推断，或允许凭交代与转述的旁证。最后一列假定没有纸条掉落。 |
| doubtfulSupport、doubtful、beforeDenial | 只知缺乏信心时的支持、最终拘押和主管听取后相信指控的概率。后者还未处理 Kirina 的辩解。 |
| diceOnly、missed | 限定只掷说服，或错过与 Simbon 的交谈。均保留结尾反驳。 |
| askedAgainSupport、askedAgain | 已听到缺乏信心，另外察觉到线索并成功问明时可针对回应。未察觉的分支仍会普通鼓励。两列依次为取得支持和最终拘押。 |
| noAnswer、clueOnly、confirmed、confirmedSupport | 没听到挖苦时需先有追问依据。分别没有回答、只听出不自信、确知救人责任。末列为第三种情况下王子支持的概率。 |
| declinedLead、completedLead | 只知缺乏信心，额外邀请被拒或确实完成带队行动。 |
| allSee、recovered、far、farRecovery | 四人都在场各有一次观察，或另见捡回并有机会偷取。后两项是够不到掉落点时，没有或另有偷取机会。 |
| research、dismissed、understood、pageOnly | 限定看到研究且有理由才取页，分别看识别、被送客、至少十五分钟读懂、无掉纸时靠纸页和交代走通。 |
| both、bothPrivate、bothVerified | 两处都有取证机会。依次按匹配纸面材料加口供、两人的纸面材料也能互证、再允许已核实的证言来补证。 |
| bothInference、bothWitnesses、noSurvivor | 前两项在两处均有机会时分别放宽对推断和转述的要求。末项回到只捡纸条，没有矿工能指符文。 |

### 十三级列名

默认已实际保留长生药和龙鳞，有一次 S3 查找并带回文件的机会，学者在觐见现场。表中没有授予通往这些地点的战斗胜利。能获得和保有这些东西的概率需由前面遭遇给出。

| 列 | 读法 |
| --- | --- |
| noticed、slip、admitted、noticeWithoutSlip、earlyDice | 洞悉成功、没人看出时听见失言、追问出目的。另测听不清失言和只能掷威吓。 |
| documents、history、sufficient | 找到文件、找到且知道历史背景、已有三类证据。背景知识不增加证据种类。 |
| full、appeal、afterDenialOpen | 需要且得到完整供述、仍需向皇帝说服、常规举证没能取信而尚有开放解法。 |
| twoPlusSearch、onePlusSearch、searchAlone | 查文件前已有两类、一类或没有其他在手证物，分别计算皇帝最终采信的机会。 |
| noSearch、noSpy、alchemist | 以两类为起点。分别不查文件、学者不能在场作证、已带来独立炼金师供词。 |
| helped、withHelp | 允许近处另一名调查熟练者及时[协助](https://www.dndbeyond.com/sources/dnd/br-2024/rules-glossary#HelpAction)时，实际获得协助的概率和最终采信率。 |

`changes.csv` 和 `opposite.csv` 分别汇总及逐条列出反向变化。使用既有 `margin_review.classify` 判定，升降方向指队伍本身。`history.csv` 的旧实跑来自[分工累计](../../docs/work-notes/wizard-options-20261218/movements.csv)，旧精确检定来自[三种视角](../../docs/work-notes/adventure-policy-evidence/margin-shelter-20261218/checks.csv)。每种视角复用原始条件，不把它们加成独立样本。
