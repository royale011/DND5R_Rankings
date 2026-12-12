# 用相同人物复查一次冒险日判断

## 重评的边界

这批试验分别复查人物的选法来源、受控题里的行动选择、具名角色在任务中的表现，以及能按原权重判定的整组目标。每份记录的适用范围不同。尚未完成整版复算，当前官网各榜沿用原发行。

- [选法来源](sheet_lineage.md)可以回答人物卡上的法术从哪里来，是否有不同成长路线给出同样的最终清单。
- [专注](focus_trial.md)、[解除负面状态](condition_trial.md)、[当地见证与远程侦察](witness_trial.md)、[查明过去发生的事](history_trial.md)记录本次采用的实际方案、费用和交付。
- [收到报告后的换备](spell_day.md)按职业和实际等级运行，保留前段支出、个人情报和休息中断。
- [任务目标](day_evidence.md)从同一组角色的事件记录核实二次交付和截止时间。未完成的目标只在证据支持时给出上下界。
- [名册核对](roster_review.md)分别列出正式收录、原始人物生成、原生队伍登记和实际运行四种范围。

## 如何区分没成功、没测到和还缺办法

举例来说，牧师这次没有符合条件的材料，不能施放高等复原术。可以记录症状没有在规定时间内被解除，也要注明此人缺少可用的已实现路线。只凭这条记录，不能断言其他构筑在这里也束手无策。

| 记录 | 能看出什么 |
|---|---|
| `performed` | 确实做了，效果有可能成功或失败 |
| `interrupted` | 实际过程被中断，检查发生时点、已付代价和已发生的后果 |
| `no-opportunity` | 当时没有适用目标、本人行动或其他必要时机 |
| `no-route` | 本次观察和这套已接入的办法里没有可执行路径 |
| `unimplemented` | 已知有相关办法，仍缺具体执行机制或必要的使用史 |

这五项记录执行经过。局部成败、只测得数值、没有可用结果另记。旧版的覆盖限制仍然保留，不能把局部交付升级成整题通过。没有新的行动记录时，也不从一个旧结果反推当时是否真的付了费用。

## 解除魔法的选择

旧的 3.1、3.2 直接把待解除法术的环阶传给行动者选槽，事前并没有角色取得环阶的记录。新版将选择和判定分开。盲选有保留高环位和愿意投入最高可用环位两种策略。另设原施法者事先交付准确施法记录的条件，只在此条件下把记录送到角色手中。这是专门核对情报价值的布景，不代表平时自动能认出环阶。

在同一盲选策略下，两个隐藏环阶必须得到一样的首次选择。检查包括实际耗槽、施法属性检定和目标是否真的解除。另对用到的单次 d20 检定穷举 20 个骰面，保留随机试验与精确计算两个读数。没有法术或付款途径时不生成虚构的 d20 成功率。

## 复算入口

在带完整公开资料的仓库根目录中，用固定发行的资源索引。以下命令每次使用新的外部工作目录。正式输入、历史控制组和新试验分开保存。

```bash
work=$(mktemp -d)
index=data/strength/local/v2.41.4-strength-1d3c266b34a63cca
python -m strength.adventure.source_census --index "$index" --out "$work/before" --per-identity --levels {1..20} --workers 8
python -m strength.adventure.source_census --index "$index" --out "$work/after" --per-identity --levels {1..20} --workers 8 --lineage
python -m strength.adventure.source_comparison "$work/before" "$work/after" --out "$work/compare"
python -m strength.adventure.roster_review --index "$index" --census "$work/after" --native-probe --out "$work/roster.json"
python -m strength.adventure.controlled_reassessment --work "$work/controls" --workers 8
python -m strength.adventure.intervention_study --work "$work/history"
python -m strength.adventure.dispel_comparison --work "$work/dispel"
python -m strength.adventure.steading_reassessment --work "$work/steading" --workers 4
python -m strength.adventure.day_evidence --work "$work/days"
```

受控题默认重放最初 12 个种子、四个等级、四个独立席和连续队伍，以及两套环境和两种器材条件。先核旧版轨迹指纹，再在同一张请求表上跑新版。新动作可能改变后续掷骰次序，故只承诺起始种子相同。独立试验的其他任务不能随意变化。连续队伍则一路沿用现在的资源和状态，重新观察之后的任务。

`paired.csv` 列出本轮重测的六类受控题。只在双方都观察到相同含义的局部结果时直接计成败变化。若有未知，`delta_low` 与 `delta_high` 是将每次未观测结果分别取允许的极值后，成功次数变化可能落入的范围。它们不代表统计置信区间，也不表示某职业能解决全部未知情况。即使区间为正，仍要查清究竟是能力、代价、信息、任务条件还是已实现的选择发生了变化。

`missing_before` 和 `missing_after` 分别表示只有旧版或只有新版缺记录。两版同时缺失另列 `missing_both`。三者相加再加 `paired` 才是该行总次数。未观察到的原因可查 `controls.json` 的 `localByAttempt`。

取证题另行复查牧师的神圣干预。程序只接受本次重评留下的同一份运行包。先重放前序行动，再比较上次长休后未使用、已用过两种情况。前者另试一次在赶路时疾走。只在需要且有主动作时支付疾走动作，实际到达后仍要施法、听到回答并交给接收者。原始使用史未记录的场次仍然未知。

来源复查的旧组使用 `ddcc0e75` 实际运行的原记录。新程序省略 `--lineage` 可重跑原算法。两次的入口文件指纹随代码更新，比较应核对按顺序排列的逐案内容指纹。新组另外按[抽查清单](../../docs/work-notes/adventure-policy-evidence/reassessment-20261212/verified-sources.json)的 `independentColdMatches` 取 21 个身份，分别用 `--identity` 指定，等级选 1、3、5、7、10、11、17、20。去掉 `--per-identity`，在新的外部目录中逐人逐级各开独立进程，再运行 `python -m strength.adventure.census_report "$work/after" --independent "$work/sample"`。本轮抽查使用 `PYTHONHASHSEED=9347`。

## 同一批人的送件和换备

在仓库根目录沿用上面的 `work`。每组输出都含原始布置、角色来源和行动记录。汇总时核对同一个人的起始选择、任务、资源和对应的骰序。公开表保留各行读数与原始文件指纹。

```bash
mkdir "$work/receipts"
for lv in 3 7 11 17; do
  python -m strength.adventure.matched_party --work "$work/standard-$lv" --level "$lv" > "$work/receipts/standard-$lv.json"
  python -m strength.adventure.matched_party --work "$work/short-$lv" --level "$lv" --deadline 120 > "$work/receipts/short-$lv.json"
  python -m strength.adventure.matched_party --work "$work/aware-$lv" --level "$lv" --deadline 120 --consider-time > "$work/receipts/aware-$lv.json"
done
python -m strength.adventure.spell_day --work "$work/relay" --ritual-lead 606 --protect Wish > "$work/receipts/spell-replay.json"
python -m strength.adventure.spell_day --work "$work/short" --subject Wizard --level 17 --ritual-lead 605 --protect Wish > "$work/receipts/spell-short.json"
python -m strength.adventure.spell_day --work "$work/zero" --subject Wizard --level 17 --ritual-lead 0 --protect Wish > "$work/receipts/spell-zero.json"
python -m strength.adventure.reassessment_report --inputs "$work/receipts" --out "$work/tables"
```

## 可供独立核验的记录

判断每次变化，先按身份、等级、组、组内位置及原卡指纹锁定输入，再查当时的可见信息、执行证据和目标。法术表与选择证据绝不授予执行权。送件以收件为准，未付费的方案不会写成已支付。各题的 `rankEligible`、`rankingEligible` 或 `ranking_eligible` 均为假。

可以单独检查 [3A](steading_reassessment.py) 的目标权重与事件、[3D 和 4B](day_evidence.py) 的交付和待判权重、[配对结果](paired_outcomes.py)的上下界。这三种检查只需要已记录的输入与判据。以后换用形式化证明工具时可以直接从这些小问题入手。角色是否真的得到消息、地图或法术仍须回查具体取得过程。
