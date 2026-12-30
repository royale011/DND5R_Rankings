# 2D 的团风对照与复算

> 12 月 17 日更新见[洞内侦察](cavern.md)。下文的交替量距记录有一处回合衔接错误，仅供复核旧结果。固定五尺组没有漏走这段路。

[读结果](../../docs/work-notes/2026-12-16-tabletop.md) · [上一轮接应](signal.md) · [程序入口](tabletop_report.py) · [公开输入和结果](../../docs/work-notes/adventure-policy-evidence/tabletop-20261216/)

## 哪些选择可以合在一起

| 影响的内容 | 做法 |
| --- | --- |
| 玩家重视哪项表现 | 保留调权页现有设置。改权重只重算同一批已测结果。 |
| 同桌交流、角色行动依据 | 本题的 A、B、C 只改变岗哨冲突时能否出发、何时把已有异常视作紧急情况。 |
| DM 希望展开遭遇的篇幅 | 开场前指定。本题只在第一颗顺利带回后增加一次可见异常引起警报的机会。 |
| 接应者愿意承担的风险 | 谨慎、常规、积极三种选择只改未找到人时的接应决定。实际看到人后要继续查能否接回。 |
| 先攻公开、即兴夺取、魔法物品可得性 | 各有独立规则或环境依据。保留为后续对照，不能从“合作”推定全部开放。 |
| 斜格、音量、地图视线 | 规则和现场条件单独核验。固定五尺若有实质距离冲突，整批改用验证通过的交替量距。后者也有问题就先修。 |
| 预知目标、掌握对方精确位置、读取未来骰、重复用同一资源 | 只用于检查程序是否会受错误信息影响，不给读者当作团风选项。 |

## 事先确定的范围

用前两批 316412001、326412001 和复核两批 356412001、366412001 各自起算的 32 个连续开场。每种量距各有 128 个开场。复核组单列。两队各以普通德鲁伊、月亮结社试两种准备。固定队由诗人保护向导，行动无踪留给侦察者。混合队使用行动无踪的方案在向导躲藏前已付费，侦察时核对同一次专注。两队都按地图逐人核查锁边视线。混合队的普通替补只查第一颗回岸。固定队换上普通替补后，[诗人自己变形](tabletop_bard.py)，通过个人记忆再次入巢。护卫可以接应。两人都不能借用已经离队的德鲁伊的能力。

[听者的记录](tabletop_sound.mjs)与[出发决定](tabletop_choice.mjs)分开。沿 B6 已开通的通道量到岸上。按《城主指南》第 34 页的音量档，海盗警报沿用原来的 2d6 × 50 尺。岗哨拦截时，同一时刻取首个实际交手位置一次，落空也记。按交手次序另取一组 2d6，常规用 10 尺倍率。非常响亮的 50 尺倍率另跑。双方听同一声警报共用该次骰。声音覆盖、暗号含义、目击目标、同意撤离、实际接走分开核对。听到警报不透露发声格，也没有让黑龙读取玩家意图。

| 页面选项 | 程序值 | 与常规组的区别 |
| --- | --- | --- |
| 常规合作 | standard | 已有可听线索或失约才出发。桌上公开的冲突或倒地能影响投入。 |
| 严格角色信息 | private | 听见异常仍能去查看。紧急传送要有约定暗号或已经失约，未见人就深入还要看保护和退路。 |
| 宽松合作 | open | 公开的岗哨战斗本身也能启动接应，依旧实际定位。 |
| 动态挑战 | extended | 事先决定给这段留出篇幅。第一段没响警报、躲藏和开锁都一次完成时，下一段守卫的首次有效搜索可以触发警报。场内证据不够时没有额外动作。 |
| 谨慎接应 | careful | 不额外给自己隐形深入。在会合点里侧观察一格。 |
| 积极接应 | bold | 能早到就早到。无掩护也愿意往里找到第 60 格，遇到已能确认的目标则按现场行动。 |

所有条件都只在本人可行动的时机出发。最早按得到依据后六秒、或事先约好的五分钟失联时限。紧急传送入场先看能否付两次四环。常规组考虑给接应者自己隐形时，还查剩余的二环位能否负担这次与后续补施、是否还有一环治疗、至少一个四环和合计三个四环以上法术位、同意同行及至少五分钟日照余量。这个储备是本次试验策略，不是规则规定的最低消耗。实际施法按每一次付款、专注和合法目标重验。对照只调整这个局部决定，不代表玩家整天的风险偏好。

## 怎样看表

- [分支选择](tabletop_panel.py)只看首次可能改变的决定。无警报时复用已走完的共同经历，仍重跑可能因 DM 应变而出现新警报的路线。额外抽查没有介入机会的 36 条，核对回执逐字节相同。全部结果逐次对照自己的基准，未根据结局倒选团风。
- [conditions.csv](../../docs/work-notes/adventure-policy-evidence/tabletop-20261216/conditions.csv) 的 prior 和 check 各 64 个开场。alert 是遇警，left 是出发，lost 和 risk 分别是侦察者与接应者未回岸人次，died 是两人中确认死亡人次，paid 只含接应者在搜救中实际消耗的法术位，renewed 单列补施。未回岸和死亡不能相加。
- [comparisons.csv](../../docs/work-notes/adventure-policy-evidence/tabletop-20261216/comparisons.csv) 的 scope 区分两颗装回和第一颗回岸。net 是本组比替补多完成的次数。shift 是这个差值与常规组的差。different 是所跟踪的行动起点、支出、状态或结果有变化的开场数。不能直接解释为影响档位。
- [contacts.csv](../../docs/work-notes/adventure-policy-evidence/tabletop-20261216/contacts.csv) 每条真实触发的警报记一次，不重复写复用行。silent 关掉岸边接收的公共环境声音，保留队内求援。alarmOnly 另认海盗警报。loud 另把交战按非常响亮处理。这三组只用于归因。
- [depth.csv](../../docs/work-notes/adventure-policy-evidence/tabletop-20261216/depth.csv) 从 B12 首次实际受击后检查本人还有没有记录在案的行动窗口。只算水平路线下限和单独声程骰，不能据此计入已经发声或提前出发。后续要检查沿途守卫、主动呼救是否破坏潜行、回到集合点及具体救援。
- [高处遮挡](tabletop_cover.py)核验这批未再次入巢、已在入口撤回的特定状态。投射到宝堆的魔法和有屏障的来人分别核对。此前资料中未触及这种站位，继续保留旧核验程序。
- [归档](tabletop_archive.py)与[父版程序](tabletop_source.py)逐项验证来源、请求、响应和压缩页。2,951 条实跑包含两种量距和多种分工。23,040 行配对含复用与控制，不作为独立样本。各组采用相同的外部骰号，按实际选择更新行动史。

## 怎么重现

直接运行 `python -B -m strength.adventure.tabletop_report` 可离线复核。只有从头实跑时，才按[前一轮](signal.md)准备 signal 的运行目录。把该目录路径放到 `signal`，输出始终放在同步目录外。只用物理核心，每个核心最多使用一个硬件线程。

```bash
set -eu
work=$(mktemp -d /tmp/5r-tabletop.XXXXXXXX)
export PYTHONHASHSEED=1 DND5R_SOURCE_ONLY_ROSTER=1
python -B -m strength.adventure.tabletop_basis "$signal/limit" "$work/plain" --workers 8
for role in scout bard
do
    python -B -m strength.adventure.tabletop_run "$signal/limit" "$work/$role" "$role" --workers 8
    python -B -m strength.adventure.tabletop_run "$signal/limit" "$work/other$role" "$role" --workers 8 --baseline "$work/$role"
done
python -B -m strength.adventure.tabletop_report --generate "$work" "$work/release"
diff -qr "$work/release" docs/work-notes/adventure-policy-evidence/tabletop-20261216
python -B -m strength.weight_preview --check
```

网页只带已验收的汇总。没有用本项替代正式发布的子项向量，也不会把未覆盖的职业填成零。今后要让团风改变整张榜，需在同一阶段补齐角色和替补各自的整日结果、两支队伍、两种生涯环境和对应官方参照，再按定制条件重新查档。
