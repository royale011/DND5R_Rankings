# 当前冒险日选题与十三级对照

[现行试排](../../docs/work-notes/ironrot-bank-20261219/levels.csv)已纳入兰德罗取件。下文保留民团与巨像早期局部对照的复算方式。旧表按当时书目生成，程序校验值已随新入口更新。

[此前题量](../../docs/work-notes/current-bank-20261219/levels.csv) · [取舍依据](case_reviews.json) · [本轮结果和限制](../../docs/work-notes/2026-12-19-tier-three.md)

## 新评测使用哪个入口

- 选定题位后用 [mission_registry.current](mission_registry.py) 读验收目标。旧清单的「取得碎片」用于核定章节和升级时点。新版要求实际通过椭圆门交付。民团另核实及时脱险、结盟和传讯石交接。见[目标复核](review-scope.md)。

- `current_bank.candidates()` 保留候选、未决和复盘条目及理由。只从 `current_bank.plan(tier)` 取当前安排。传入 `first="censer"` 会替换十三等级的民团任务，不能同时给两条路分配份额。
- [选题判据](../../.codex/skills/official-dnd-ranking-review/references/module-reviews.md#选择官模章节)需要人核对原书、实桌讨论和具体修法。程序根据已核实的证据作一致性检查，不从评论数量推断结论。记录中的 `reports` 只收与同一问题直接相关的讨论，反例及不同评价另列。每个修法同时写明来源、影响范围和能否收敛。
- 对同一原题，项目、社区或原书的修法都可让它通过这一项检查。改变目标、大改剧情或需要重建大量遭遇与地图的替代方案不能直接证明原题可用。若未查完，保留待核。局部冲突单列。仍无法收敛并有相应社区证据时，剔除受影响的案例，保留旧材料供复议。
- `bank_review`、`chain_windows` 的历史试排和旧审计文件继续用于复现当时的结果。旧清单不能直接派给新评测。选题检查通过也不代表正式评分所需测量已齐全。

## 重新计算

在具备公开规则快照和子模块的工作树执行。临时文件从一开始就放在同步目录外。根据物理核心数设置并发数，最多 16。

```bash
set -eu
d=$(mktemp -d /tmp/5r-tier3.XXXXXXXX)
workers=8
export DND5R_SOURCE_ONLY_ROSTER=1
python -B -m strength.adventure.current_bank "$d/selection"
python -B -m strength.adventure.social_roster "$d/hands" "$workers"
python -B -m strength.adventure.inquiry_cards "$d/hands" "$d/bodies" "$workers"
python -B -m strength.adventure.tier_three_cards "$d/hands" "$d/casts" "$workers"
python -B -m strength.adventure.tier_three_report "$d/hands" "$d/bodies" "$d/casts" "$d/report"
diff -qr "$d/selection" docs/work-notes/ironrot-bank-20261219
diff -qr "$d/report" docs/work-notes/tier-three-20261219
PYTHONPATH="$PWD:$PWD/tests" python -B -m unittest test_tier_three_bank test_day_bank test_chain_windows
```

先用 [69 处原文](tier_three_sources.json)和上次开场卡的摘要核对输入。[补入法术信息](tier_three_cards.py)时按完整卡片定位。同一身份的不同准备及装备可以有相同的属性和技能。只有核对过法术来源、施法属性、实得法术位后，才按原份额汇总。署名构筑核实实际施法职业，魔契位和普通法术位分开扣。当前施法试算一次只用一道已准备的解除魔法。施法者须能使用言语和姿势，队友可以接手取件。不包含前室已用掉该资源的场次。

## 表格怎么看

[队伍表](../../docs/work-notes/tier-three-20261219/party.csv)的 `anchor` 指第四名同伴，分别为普通同伴和固定诗人。其余为待评者、护卫和向导。替补队只换待评席，按实际能力重新分工。每个数值的 `Net` 列都是相对于同场替补的差。概率用百分数，概率差用百分点。耗时、尝试次数和伤害用原单位，代价的正差代表多付出。

- [皮亚拉多斯](pyarados.py)。`personalReach / near / guideJoins / canAct` 比较本人或队伍靠近、向导出箭与合并的介入机会。只测直线、无遮挡、可用空手和正常行动，不看伤害能否击倒敌人。`pick / push` 为有工具时单独开锁和直接推开路障的机会。两项都不等于结盟。山路、首箭、时钟、民团结局分别在 `road / shots / travel / station` 中。这些是有明确输入的分支。没有对应战斗结果时留空。
- [巨像](landro.py)。`navigate / hours / overEight / helpHours` 为单段领路成功率、平均小时、超过八小时的概率、另有熟练者能协助的小时数。原生劣势和优势抵消，不叠加。超过八小时还需结算额外行军和遭遇。`findCrystal / noticeWalls` 限实际到过 L6 主动搜查或到 L28 检查墙体。前者不免费获得晶体，后者不能取消守卫。具体取件时钟见 `engine.csv`。
- `firstTouch / fourTurns / touches / psychic` 为最适合的一人首次尝试、四人各试一次、平均动作和平均心灵伤害。按第一次成功即停。每人剩 21 HP 时第一次失败最多损失 20 HP。`cast / safeGrab / afterCast / afterHarm / actions` 改为先查看能否支付解除魔法，分别记录实际尝试施法、通过 DC 14 后安全取件、失败转为徒手的合计取件率、伤害和总动作。移除后才有的反击、失衡和倒计时不在这些概率内。
- `hp8 / hp12` 固定四人各剩 8 或 12 HP。`pause` 为第一次有人倒地时停下核实救援和物件归属。`repeat` 允许失败者继续，生命值降到入场一半或以下时换人。`afterRepeat` 先试解除魔法，再按重试条件尝试。全部按 2d10 分布逐次枚举，未抽取随机样本。
- `directions / opposite / history` 记录变化方向与历史对照。所有比较只在相同队伍、原配法和实际条件下进行。不同的试法、估算的行动机会、同一人被代劳和共同开场都不能额外增加题量。
