# 从龙巢接触点继续结算

空手撤回后的实际争夺、伤亡和交付见[第二次入场](vigil.md)。

[读结果](../../docs/work-notes/2026-12-16-perch.md) · [前段和位移](treasury.md) · [逐场输入与结局](../../docs/work-notes/adventure-policy-evidence/perch-20261216/) · [撤回后还剩的机会](../../docs/work-notes/adventure-policy-evidence/perch-window-20261216/)

## 数据怎样接起来

从原来的火场开始重放，用上一批的真实行动、物品、付款和时间核对到接触点。换了执行程序，开场程序的摘要会变。继续维持秘法眼时，眼也要从看见落点并结束改成继续观察。其余差异须有独立解释。对照载入后重新计算完整记录的摘要，须与程序原始回执匹配。两套量距各自完整检查，只有一边触发的情况保留原有条件，不在另一边编一场战斗。

| 分组 | 行数 | 内容 |
| --- | ---: | --- |
| base | 598 | 上批 292 次法师之手接触、135 次向导接触、83 次落地接触。另在 44 个相邻站位开场中各测一次先撤、坚持清场 |
| assisted | 554 | 同一批 510 个接触点保留秘法眼，看到伤情或到期接应。另测 44 次只按时间接应 |
| down | 44 | 保留同一份约定，在看见倒地时才提前入场 |
| directions | 356 | 有明确外部位移时，法师与普通替补各跑两个站位。固定 5 尺各 44 个开场，交替量距各 45 个 |
| floor | 33 | 只要有宝石在入口落地，就检查接应法师能否看清和拿到。只用已核过的接续结果替换相应记录 |
| repeat | 264 | 固定 5 尺下同一批 44 个开场，六个条件单独核对传奇动作的共用骰 |

总共 1,849 行。前四组对应 1,552 条比较记录。第五组不会扩大分母。最后一组只检查取骰方式。同一开场下的不同选择来回比较，不能加起来估计真实出场率。

## 执行约定

- [接入先攻](perch_edition.py)时，重新检查黑龙的高台格、向导中途停下的格子或法师之手的位置，沿用原有角色。隐形仍在的向导以优势掷先攻。原来的骰面作为第一颗。保留每个人已经行动过的时间，所有参战者都有机会进入下一回合时再开始第一轮。
- [走向宝堆](perch_move.mjs)按实际占格逐步结算。向导可以沿原路往返。试图避开借机攻击时用撤离动作，疾走不重置斜步。拥堵时不穿过挡路者。能安全停下时可以闪避。高台下方、酸池水面和两处石笋限制飞行，按每步扫过的格子核对。使用既有的龙巢交战选项，仍有限定的地形、遮挡、飞行和选敌策略。
- [失去意识](perch_fall.mjs)时把手里的物品掉在所在格，留住已收好物品的归属。起身、拾取和收好分别记账。触发前已同意同一施法者、同一目的地的回程，在能确认位置、满足距离、没有死亡或被附着等障碍时，允许接走后来倒下的人。落地前只同意了去程的人，须在回程前另行表态。
- [入口急救](perch_shore.mjs)与巢内行动共用时钟。死亡豁免、医药检定和治愈真言按实际行动依次处理。两位队员分别持有或同一人持有两颗时，都核对每件物品随谁离开、到村和安装。黑龙存活时返程沿用 8,400 秒的条件。
- [接应](perch_reserve.py)使用先前的超时、可见伤情、接应意愿与分批撤离处理。控制范围是洞口留守者未提前受到 B1、B2 干扰的分支。洞口施法声若引起增援，须另接后续。第二趟只在双方已经分别表态的条件下考虑。未测到的路线不能作为已兑现的救人或取物成果。
- [给双方相同信息](perch_common.py)是条件对照。镇长没有给出落点，厨房的图也没有自动变成精确方格图。两边独立从村里开始，向导和诗人须实际走到交接时刻，方可读同一份位移。只允许凭约定时间接应，不能用没有施放的秘法眼查看洞内。
- [核对回执](perch_audit.py)时，按真实行动者、施法、每回合通道、早先同意、物品转移和截止时间检查。[传奇动作](perch_dice.py)按两种办法配对，保留新出现的时机和实际变化的豁免、伤害、反应。额外触发的攻击不能套用上一击的骰面。
- [重返窗口](perch_window.py)只检查空手退回的法师留守组。把角色未入场时的先攻位置与双方实际先后顺序合并。法师能否先动另查同一时钟是否还有待办急救。按遇敌结束的占格保留暗幕魔兽，另查黑龙能否靠一次飞行接近落地物品。没有模拟黑龙一定会这样做。

## 表格

`cases.csv` 列出原站位 `walk`、高台偏东 `lip`、偏西 `back` 和相邻一格 `edge`，以及落地暴露 `entry`、全掩护 `pace`、法师之手 `hand` 与全部遮蔽的 `inner`。各自的分母只包括真实触发的前段，见[原先的到达情况](../../docs/work-notes/adventure-policy-evidence/treasury-delivery-20261215/summary.csv)。

`order` 为 `recover` 时法师在洞口等候，诗人与向导优先取物。另比较 `escape` 先撤与 `clear` 坚持清场。`overdue` 只按约定时间，`down` 还考虑倒地，`standard` 还考虑受伤。名称沿用旧试验，不能据此把某个选项写成玩家平均行为。`chart` 是共同位移对照。`paired.csv` 的换人对照与同队换决定分开。未解决洞口警报时交付差值留空。统计法师任意门和接触后法术位时，不重算入场前已经用过的资源。

## 复算

先运行公开复核，不需要先前的本地缓存。

```sh
python -B -m unittest discover -s tests -p test_adventure_perch.py -v
node --test-reporter=tap tests/adventure-perch.test.mjs
```

需要重新模拟时，先按[上游步骤](treasury.md#复算)在同步目录外准备 `$run/eyes` 和 `$run/carry`。下列示例使用八个物理核心。从仓库根目录运行，保留原始结果以供独立复核。

```sh
set -eu
work=$(mktemp -d /tmp/dnd5r-perch.XXXXXXXX)
proof=docs/work-notes/adventure-policy-evidence
python -B -m strength.adventure.perch_trials "$run/carry" "$work/base" --workers 8
python -B -m strength.adventure.perch_watch "$work/base" "$work/assisted" --workers 8
python -B -m strength.adventure.perch_common "$run/eyes" "$work/directions" --workers 8
python -B -m strength.adventure.perch_signal "$work/base" "$work/assisted" "$work/down" --workers 8
python -B -m strength.adventure.perch_pickup "$work" "$work/floor" --workers 8
python -B -m strength.adventure.perch_repeat "$work" "$work/repeat" --workers 8
python -B -m strength.adventure.perch_report --generate "$work" "$work/verified"
diff -qr "$work/verified" "$proof/perch-20261216"
python -B -m strength.adventure.perch_window --generate "$work/window"
diff -qr "$work/window" "$proof/perch-window-20261216"
```
