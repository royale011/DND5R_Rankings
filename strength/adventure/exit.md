# 从哪一步重放撤离

[读人物经过和结果](../../docs/work-notes/2026-12-15-exit.md) · [逐项证据](../../docs/work-notes/adventure-policy-evidence/exit-20261215/) · [上一轮人员结局](aftermath.md)

## 只改决定，不重置现场

4D 的四人都用上一轮的十七级人物、准备、库存、先攻、法术反制和伤员搬运程序。先核对[原章第 23 层](../../5etools-src/data/adventure/adventure-wdmm.json)中 11c 的本体和 13 室的附身、驱离及法柱。停用一柱就会触发灵体离开。旧怪物转移后的法术位和反应沿用同一份记录。临时效果不自动等于永久解决。

本次仍是假定队伍已经进入两间房，不额外开通门路或传送。13 室和 11c 有独立的通道，各由两段二十尺直线组成，入口到安全线共四十尺。[移动与动作](https://www.dndbeyond.com/sources/dnd/br-2024/playing-the-game#YourTurn)允许先花动作再使用剩余移动。[疾走](https://www.dndbeyond.com/sources/dnd/br-2024/rules-glossary#DashAction)能多走一段，但要有可用动作。仍要查受伤、倒地、负重、反应和行动是否真的成功。两条直线没有斜步，本批不改方格量距和整批回退条件。

沿用第五轮结束前抵达的题卡要求。程序从第 0 轮记起，第四轮开始于第 18 秒，第五轮开始于第 24 秒，恰好第 30 秒才抵达已经超时。截止后再观察至多五轮，不补发原任务成果。撤出条件只看本人或实际携带者是否在截止前过线。伤者仍需另查救治与生还。初始队伍、控制程序和结局定义见[两室后续](aftermath_shop.py)。

## 八条独立运行的计划

| 名称 | 公开约定 |
| --- | --- |
| `early` | 前两轮处理现场，第三轮开始撤离。 |
| `base` | 完整复现上一轮。前三轮对仍在响的法柱尝试解除，第四轮开始撤离。 |
| `conserve` | 与原计划同样最多三轮。13 室有人看见或听见一根柱子已停，自己的后续决定转为撤离。 |
| `advance` | 前三轮沿用原计划。第四轮三根柱子都在响且本人仍有合法施法机会时再试，随后使用剩余移动，不等结果有利。 |
| `hold` | 同样在第四轮再试。出手者留到第五轮离开。这一组用于对照等候的代价。 |
| `insist` | 延续 `hold`，第五轮三根仍响且本人仍能施法就再试一次，然后使用剩余移动。 |
| `signal` | 同样在第四轮再试。本人听见柱子停响就当轮走，否则等第五轮撤离。 |
| `joint` | 前三轮按 `conserve`，必要时第四轮按 `signal`。从开场独立执行，不从已知结局拼接。 |

[决策程序](exit_orders.mjs)只接收当事人看得到的柱况、房间与正在执行的分工、自己是否带着伤员和是否拿到当轮合法报价。各人先照原计划接应倒地同伴。正在搬运时先继续移动。特定一人决定留下时，另一房的人无法因此获得消息。各计划都不是对所有职业能力的穷举。诊断通道关闭时只封 13 室的末段，不能据此断言没有其他出口。

[行动记录器](exit_replay.mjs)每次从相同开场重建。第 3、4、5 轮各自开始时保存状态摘要。关键动作前另记当事人的局部观察、行动序号及现场摘要。施法后先处理反制、结算检定、扣除实际付款，再记录一次。摘要包含先攻位置、时钟、事件历史、人物状态、所在房间、法柱与敌人状态、反应、付款及前序命令，只供事后查验。不同选择会改变后续掷骰顺序。这里的成功表示记录中有一次完成的办法，不表示重掷后必然成功。

[核验程序](exit_audit.py)复查上一轮的人物、伤亡、移动和支付，重建停止发声的柱子。比较 `hold` 和 `signal` 时，要求到同一次成功结算后仍一致。比较 `hold` 和 `insist` 时，要求到第五轮首次有机会再施法之前仍一致。后者只能证明当时可另选，不能保留未支付的停壳成果。任何一个条件错位都停止出表。

## 表格口径

每批使用两组各 32 个开场种子。每个种子都按牧师在 13 室或 11c（`near`、`apart`）、优先治愈真言或优先群体医疗术（`care`、`mass`）、第二位为牧师或普通替补分别运行。`original` 用前次 64 个种子并逐条校准旧流程，`fresh` 另取 64 个种子。最初六条走法之后补充 `signal`，从原组观察到提前收手和当轮行动的效果后，又在单独运行前登记了 `joint`。最后为组合计划留出 `validation` 的 64 个新种子。`blocked` 另有 4 个种子，32 组条件，只查边界。计划与种子见[开场清单生成器](exit_trials.py)。

- [按开场查证](../../docs/work-notes/adventure-policy-evidence/exit-20261215/witnesses.csv)中 B 代表同一路线停壳并按时越线，S 只停壳，X 只全员按时越线，短横线代表两项都没有完成。`separateOnly` 指有 S 和 X，但八条路线中都没有 B。不能用两条路线组成一个 B。也不把“未找到”判成角色做不到。
- [决策点](../../docs/work-notes/adventure-policy-evidence/exit-20261215/pairs.csv)按条件计数。`postStop` 检查第四轮付款后的分歧，`missedExit` 只数直接走能撤回、等一轮却不能的情形。`lateOffer` 检查第五轮仍能再试的机会，`trade` 指放弃疾走才达成停壳，而原先能按时越线。字段 `afterPayment` 和 `beforePayment` 可在逐开场表查对应摘要。
- [各计划结果](../../docs/work-notes/adventure-policy-evidence/exit-20261215/groups.csv)中的 `joint` 列是停壳且全员越线的场数，`plan` 列里同名的值表示组合计划。`secureInTime` 和 `allSafe` 分别记录截止时与观察结束时的全员生还。`dispel` 数实际付款，`repeat` 数停壳后对其他柱子继续支付的次数。[施法支出](../../docs/work-notes/adventure-policy-evidence/exit-20261215/resources.csv)按人、法术、环阶、时限前后分列。没把节省的法术位再折成分数。
- [同一队伍改走法](../../docs/work-notes/adventure-policy-evidence/exit-20261215/changes.csv)列出新增与失去的成果。[换人净增](../../docs/work-notes/adventure-policy-evidence/exit-20261215/net.csv)只在同一计划下用普通替补替换第二位，单位为百分点。两次比较不能混用。`cases.csv` 是每次运行的结果，`index.jsonl` 和 `actions.jsonl` 共同保存可重建的记录。
- 开场数量不代表玩家选择率。不能用它估计某种团风的流行程度、真实 DM 会如何行动或整个职业在本级的综合名次。所有结果均标为 `rankEligible=false`。

## 复算

```bash
python -B -m strength.adventure.exit_report
python -B -m unittest discover -s tests -p test_adventure_exit_replay.py
node --test-reporter=tap tests/adventure-exit-replay.test.mjs
```

从规则源重建时先准备项目子模块，使用同步区外的新目录。并发数不超过本机物理核心数。已完整核验的输入和作业可续跑。

```bash
work=$(mktemp -d)
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONHASHSEED=1 NODE_OPTIONS=--v8-pool-size=1
python -B -m strength.adventure.exit_trials "$work/play" --workers 8
python -B -m strength.adventure.exit_report --generate "$work/play" "$work/report"
diff -qr "$work/report" docs/work-notes/adventure-policy-evidence/exit-20261215
```
