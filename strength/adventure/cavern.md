# 海湾侦察者受伤以后

> 后续已修正 B4 厨房视线，接入混合队取物。本页只描述当时的控制条件，现行试验见[接应和实物送件](rendezvous.md)。

[读本次结果](../../docs/work-notes/2026-12-17-cavern.md) · [回放和明细](../../docs/work-notes/adventure-policy-evidence/cavern-20261217/) · [前一轮岗哨对照](tabletop.md) · [复核程序](cavern_report.py)

## 先说明在比什么

本题取 10 级的两支四人队。固定队有诗人、护卫和向导。混合队把诗人换成普通队员。评测席为德鲁伊或月亮结社，两队各跑直接侦察和使用行动无踪的准备。固定队能靠诗人支援向导，德鲁伊可以在变形前为自己施法。混合队的行动无踪在向导出发前就要支付。后来还生不生效，看同一次专注有没有断。

用[前一轮](tabletop_cases.py)四批开场，每批连续 32 个。前两批记为 prior，另两批记为 check。两套量距分别保留所有 128 个开场。每个开场在多种条件下反复使用，不能把每次重放当成独立玩家。复核组沿用同一张地图，不能代替另一道题。

先检查每一支队伍是否真的飞进 B12。原有开场有 2,048 条记录，其中 1,226 条进入这段。其余 822 条仍留在各自分母中。从第一次有可能做不同决定的时点开始核对，没有按是否倒地选人。每次从当天开场运行，第一次接敌以前的队伍、时间、位置、资源、躲藏、移动和先攻要和原记录一致。

## 角色能知道什么

1. [侦察者的决定](cavern_choice.mjs)只读已走的路、亲眼见过的守卫、伤势、已有形态和剩余次数。把本人两次行动之间实际损失的生命和临时生命相加。之后拿见过的最严重一轮来判断危险。没有把敌人的充能骰、下一次伤害、接应者能听到的距离或任务分数传进去。
2. [荒野变形](https://www.dndbeyond.com/sources/dnd/br-2024/character-classes#Druid)保留心智能力和说话能力。按这次的裁定，可以再用一次附赠动作变回同一种猫头鹰。只有临时生命耗尽才考虑。普通德鲁伊本次得 10 点，月亮结社得 30 点，原有伤势照旧，剩余移动不会重置。[临时生命不能相加](https://www.dndbeyond.com/sources/dnd/br-2024/playing-the-game#TemporaryHitPoints)。另跑不用这招的一组。[玩家对同形态再次变形的讨论](https://www.reddit.com/r/DnD/comments/1szigb0/wildshape_into_wildshape_temporary_hitpoints/)只帮助辨认裁定差异。
3. 入场已经用掉一次变形。常规策略先花较宽裕的一次。仅剩最后一次时，若当前生命连同临时生命承受不了刚才见过的最重一轮，才再次花费。若仍不够、尚未看到目标且还在往里飞，才提早折返。另测逢伤就补、每次留出两轮余量和坚持量完方位。已经耗尽次数，可以再花法术位的时机单独列出。这次没有让角色自动兑换或使用月光步。
4. 受击后，如果继续深入再承受一轮同等伤害就可能倒下，趁本轮还能开口先喊。返程先移动到本轮能抵达的位置，仍有这种危险时就喊。若补过临时生命才扛得住，只在没看见过岗哨，或按自己的行程估计离上次看见守卫的地方已不超过一次疾走时喊。这只是待检验的策略。角色不知道声程骰。每次深入最多主动喊一次，返抵岗哨遇袭时仍可按原约定再喊。
5. 到 B12 被发现，原来的躲藏已经结束。脱离视线以后重新躲藏，重新核对中毒、专注和加值。不能把喊之前的躲藏沿用到回程。声音按进过的通道和实际高度量，沿用[上一次的音量档](tabletop.md)。同一声用一组 2d6 × 50 尺，对岸上和各处守卫分别算。B6 的哨兵听见后，若又有可用的目击和行动机会，可以提高警觉。海盗不会因此学会队内暗号，守卫听见也不保证一定遇警。
6. 接应者在严格组 A 和常规组 B 要听见信号、有其他现场依据或已经失约才出动。B 可以据桌上公开的冲突考虑投入，A 只认角色自己的消息。宽松组 C 可凭已经公开的冲突出发。提前出动只到事前量过的 B1，随后按实际视线和岗哨冲突处理。诗人紧急入场要确认四环位够付两次，实际按次扣。护卫要步行。岗哨警报和交手声按岸上留守者能听见的范围记，不能拿它们推断洞内位置。提前出发后，返程再呼救还要核对接应者走到了哪里。
7. 另查接应者已经赶到会合点、在里侧一格初次看见队友还在险区移动的情况。原策略会折返。对照只观察到下次行动，若亲眼看见伤者才按新情况行动。要核到真实的施法、再受伤、撤回和后续送件。试验不会凭角色倒地直接开通 B12 深处的搜索和营救。

## 量距和现场后果

[原书 B9、B12 和图 7.2](https://www.dndbeyond.com/sources/dnd/drde/chapter-7-before-the-storm)写明路面的异常、伏击和酸池伤害。飞过水面与坠入池中分开处理。测完最后一处参照物就切换返程方向。每格五尺时本轮已用 40 尺，继续飞到第 18 格。斜格五尺、十尺交替时已用 65 尺，继续飞到第 12 格。此前的程序在后者漏走了 55 尺。两组都复核转向后的剩余移动，不能靠说句话才获得这段移动。遇到严重量距矛盾时遵守[整组切换](grid_policy.py)，两个方案都有问题先修。

[移动可以少于上限](https://www.dndbeyond.com/sources/dnd/br-2024/playing-the-game#MovementandPosition)。临水对照只用去程经过的第 32 至 39 格和当回合的剩余尺数，沿已知路径重新算到对岸的费用，继承当回合斜格次序。若用过疾走仍不能一口气飞到第 40 格，就先停在第 31 格上方。不能预知下一次充能、倒地位置或伤害。继续让两名敌人按当时所见移动和行动。

[坠落](https://www.dndbeyond.com/sources/dnd/br-2024/rules-glossary#FallingHazard)、入池、回合开始的酸液、死亡豁免及中毒期间无法恢复生命分别核。坠落和入池按两次不同伤害来源处理。回合开始先记酸液，若这一下会致命，另查[先掷死亡豁免](https://www.dndbeyond.com/sources/dnd/br-2024/rules-glossary#SimultaneousEffects)有没有立即恢复意识的机会。两种敌方处理是就此停止攻击，或留在原位、仍能看到且充能可用时继续释放孢子。后者只作压力对照。稳定和恢复意识都不自动算脱险。干地上无后续攻击时另用分数精确计算三种去向，和该次实掷分列。

## 查表

| 文件 | 如何解读 |
| --- | --- |
| cases.csv、totals.csv | 每个开场和每 64 个开场的汇总。original 为旧记录，legacy 只修移动，quiet 在 B12 不喊，ordinary 依伤情判断。quiet 作为准备方案名时指固定队使用行动无踪，要与策略列 arm 区分。used 标明实跑、未进入或核对后无需改动。 |
| motion.csv、attribution.csv | 旧版、修移动后、再加自保但不呼救、再加呼救。按这个次序分别看差。正负各记，不能把三项当作能移植到任意团风的独立加分。 |
| matched.csv、net.csv | 固定队逐场和分批比较装回两颗。普通替补自己分工，诗人用普通变形侦察，未经过本轮改动的四处测距动作。与已验收的同一开场比较。混合队未接通送件，安装列留空。 |
| calls.csv、range.csv | 发声位置、时间、本次声程、岸上和岗哨的可听范围。range 表按同一位置的 36 种音量骰结果计数。不是 36 桌玩家的频率调查。 |
| windows.csv、falls.csv | 各次受伤、可行动窗口、是否有机会再兑换次数，落地时的真实高度、位置、重叠、伤害和伤者去向。pressure 为 1 时继续原地攻击。orderOpen 标出需要再核回合开始顺序的个案。 |
| crossing.csv、watch.csv | 两组局部选择。前者取直接侦察的固定队，后者取符合现场目击条件的常规路线，以及六种“信息和求援”对照中相同的目击。每种都保留原行动及后果。 |
| paired.csv、shift.csv | 各策略相对旧记录的逐场变化和常规方案相对旧版的分批汇总。交替量距要用 motion 表区分修复和策略。 |
| cross.csv、variation.csv | 只在完整的三种信息条件乘两种呼救时机下计算。每种条件内先算刚受伤就喊相对按伤势判断的变化，再逐场比较两种条件下这个变化差多少。保留非零次数、方向、总量和绝对值之和。 |
| reuse.csv | 先只看执行时会不会做同一串决定，再查实际重放的完整回执是否相同。没有核验的组合不做加法预测。 |

## 复算

离线验收运行 `python -B -m strength.adventure.cavern_report`。要从头跑，在[上一轮](tabletop.md)得到 scout 目录后，把路径赋给 `scout`，输出放到同步目录外。按实际物理核心数调小或调大 workers，每核心最多一个硬件线程。

```bash
set -eu
work=$(mktemp -d /tmp/5r-cavern.XXXXXXXX)
export PYTHONHASHSEED=1 DND5R_SOURCE_ONLY_ROSTER=1
python -B -m strength.adventure.cavern_trial "$scout" "$work/ordinary" --workers 8
python -B -m strength.adventure.cavern_factor "$scout" "$work/paired" --workers 8
python -B -m strength.adventure.cavern_archive "$work" ordinary
python -B -m strength.adventure.cavern_quiet "$scout" "$work/muted" "$work/ordinary-packed" --workers 8
python -B -m strength.adventure.cavern_bank "$scout" "$work/bank" --workers 8
python -B -m strength.adventure.cavern_watch "$work" "$work/watch" --workers 8
python -B -m strength.adventure.cavern_report --generate "$work" "$work/release"
diff -qr "$work/release" docs/work-notes/adventure-policy-evidence/cavern-20261217
python -B -m strength.weight_preview --check
```
