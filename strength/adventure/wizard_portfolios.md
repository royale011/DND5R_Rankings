# 法师的书、专长和开锁分工

[本轮结论](../../docs/work-notes/2026-12-18-careers.md) · [试算页](../../docs/weight-preview/index.html#career) · [逐阶结果](../../docs/work-notes/wizard-options-20261218/stages.csv) · [法术书复核](school_books.md)

## 先确定角色，再抽具体任务

选取既有成长记录能从一级连续复核到二十级的九个法师子职。在同书环境、不另投付费背景分支、无额外物品配发的前提下，先从原始规则重建两套法术书，再逐级核对普通准备、学派赠予、专长、法术精通与招牌法术。没有把可能获得的卷轴写入书里。预言师的第三眼是独立能力，比较时两边都不把它额外授予为通常准备的识破隐形。未测这项能力的强度。

- [逐项重建](career_wizard.py)检查九个子职、18 本书、1,180 张不同开场卡，以及合并前 1,280 条逐级来源记录。起源和职业资源按原卡保留。更换普通准备必须来自当级已经入书的法术。初始状态固定，旧程序按题号换法术的入口对本组关闭。
- 每个子职有混合和侦察两套书，分别追到未选塑能专家，或在 4、8、12、16 级支付专长的五种记录。这里沿用项目的跨书权限假设，选塑能专家需要《启封奥秘》。变化师的两种行动选项分别保留为条件对照，不能说角色永久失去了另一种选择。总计 100 条连续记录，含同一人物在不同使用条件下的对照。它们不等于一百个独立玩家。
- 终局份额逐条追溯到每一级。例如 16 级的一张预言师混合卡对应 12 级取得专长的 4.5% 和 16 级取得的 3%，当前状态相同，在 12 至 15 级的投入却不同。当级同卡只计算一次，再回到各自的成长史。逐级份额、任务净增和按完整路线结算后的加权值必须能相互复算。100 条记录共 2,000 个等级点。
- 原项目的两套法术书占 75% 和 25%。试算可以只改两本书的比例，保留内部不同专长时点的原有份额。平均分不应随同一张卡在资料库里被列几次而改变。另列不选该专长的对照，依然保留该子职自己的来源规则。
- 这项检查能确认选法与成本。每个法术的目标、持续时间、材料和全部效果仍要逐项接入。角色同时能解决几道题，不表示能在同一次行动中重复使用同一份资源。

## 从空位到实际行动

在 445 张同时满足“书里有敲击术、还未准备、普通位置确有空余”的开场卡上，追加一项出发前就确定的常备选择。其余法术和装备不动。没有对缺位置者免费加法术，也不借用一次并未发生的短休。[法师记忆法术](https://www.dndbeyond.com/sources/dnd/br-2024/character-classes#Wizard)是另一种取得路径，需本人达到 5 级、完成短休、能读到书且换出一道合法准备。

第一次在原分工下按五日和 17 个现场岗位运行，未发生一次本人施放敲击术。逐条核对后发现，旧开锁程序在工具失败后排除了刚试过的人。旧题另有分路和安静开锁的限制。后续验证三项仍有响声解法的旧题。2D、2E 各涉及 113 张开场卡，3E 涉及 173 张。其余 159 张是 T4 开场，在这些旧题里没有相同的有声开锁机会。

[重放条件](knock_roles.py)有两项。第一项把法师和第四席的完整人物对调，保留原有岗位顺序。第二项假定操作者确认失败后还有六秒，仍看得见五尺外同一把普通锁，允许本人再用动作。两种队伍各保留原分工和预先换岗。本人[追加动作](lock_followup.mjs)要当场检查角色状态、距离、能否说话、是否仍有准备和可支付的法术位。失去目标就不能开锁。[敲击术](https://www.dndbeyond.com/sources/dnd/br-2024/spell-descriptions#Knock)一次只解一把锁。声音由目标发出，最远 300 尺。原题要求安静的地方仍禁止这种解法。

这批是旧锁题的局部裁定对照，保留原控制器的一次警报代价。未假定海盗全都听见、都知道谁施法，也没有直接把 2D 的一次开锁当成两道锁、拿齐宝石或成功返程。实际地图、第二把锁、声音传播、守军反应和余下完整路径须由新版场景核验。

## 两队如何独立分工

在两批各 256 个开场上，分别比较这支队伍自己换岗前后的交付。只有两批都偏好换岗，才预先为这支队伍换岗，否则保留原分工。评测队的选择看不到替补结果，替补也不知道参评者的法术表。每支队伍的决定都固定到另外两批各 1,024 个开场。核查同一角色的骰序后，又用两批新的 1,024 个开场作最后复核。

旧对照将两队成员按列表倒序，除了换人，还改变了组内谁先行动以及谁拿哪组骰。即使混合替补队第一和第四席是完全相同的普通替补，也可能改变结果。主对照按岗位放置全套人物，保留组内顺序。同质的替补互换后，必须在两支队伍的相关任务中逐项确认混合队替补读数不变。其他队伍的人员不同，仍允许出现变化。倒序安排单列为对照。

这是诊断分工造成偏差的办法。另批数据验证的是预先固定的选择是否稳定，不能让实战角色凭隐藏题号得知要带什么、最终任务得分或未来骰值。也不能把一次预选结果当成玩家真实选择率。正式决策要以已知目标、在场人员、可用资源和时间为依据。

## 如何复核

先按[主试算](portfolios.md#复算方法)生成外部目录中的 `$work/cases`，再在同一项目根目录下执行。以下命令在同步区外临时复制已准备的开场，复核时保留相同卡、不同队伍和独立批次。

```bash
python -B -m strength.adventure.career_wizard "$work/cases" --workers 8
cp -R "$work/cases" "$work/old-order"
python -B -m strength.adventure.knock_roles "$work/old-order" --workers 8
python -B -m strength.adventure.knock_roles "$work/old-order" --workers 8 --confirm
python -B -m strength.adventure.knock_roles "$work/cases" --workers 8 --by-role
python -B -m strength.adventure.knock_roles "$work/cases" --workers 8 --by-role --confirm
python -B -m strength.adventure.knock_roles "$work/cases" --workers 8 --by-role --final
python -B -m strength.adventure.wizard_portfolio_report --parent "$work/cases" --ordering-control "$work/old-order" --out "$work/wizard-report"
python -B -m strength.adventure.wizard_portfolio_report --out docs/work-notes/wizard-options-20261218
```

[校验与汇总](wizard_portfolio_report.py)对照完整逐级历史和按原始份额折回的分项结果，检查基准组一致、已付费的敲击术次数、普通替补对称性和没有重用训练开场。报告中的 initial 或 first 是最初两批，confirmation 是首次留出复核，final 是校正岗位后再取得的新开场。eligiblePP 只在确有空位的配卡中平均。fullPP 还按九个子职等权、本阶六级等权和同一子职内的配卡份额折算。

- [锁题对照](../../docs/work-notes/wizard-options-20261218/conditional.csv)中 swap 表示是否预先换岗，extra 表示本人能否再花一个动作。成绩差在同一岗位内比较常备和未常备敲击术。
- [分别选择分工](../../docs/work-notes/wizard-options-20261218/assigned.csv)允许准备法术前后的两支评测队也各自选择。替补在同一外部条件下只选一次。
- [方向统计](../../docs/work-notes/wizard-options-20261218/order.csv)里 forced 表示强制双方换岗，separate 表示两队独立决定。另有[累计数](../../docs/work-notes/wizard-options-20261218/movements.csv)和[具体反向记录](../../docs/work-notes/wizard-options-20261218/reversals.csv)。同一个开场会出现在多个条件中，不可将行数视为独立样本数。
