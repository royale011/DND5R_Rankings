# 接应者自己的退路怎么复算

[研究记录](../../docs/work-notes/2026-12-19-egress.md) · [同一批伤员的撤离对照](../../docs/weight-preview/index.html#egress) · [来源与程序](egress_sources.json) · [验收](../../docs/work-notes/egress-20261219/audit.json)

## 从哪个时点接续

用[上轮签收的接应记录](rally.md)选择原先已经安排一人留在 L27 看井口的开场。不按是否成功拿到碎片、有无救醒或者是否活着回来筛选。保留 `distress` 和 `quietCall` 两种约定。两者都接受明确求援和失约，前者还接受听见交锋。已看到同伴开始下井时按实际情况接应。

重放 L27 之前的同一段经历，按角色原有准备、装备、伤亡和消耗继续。先复现原有四人位置、三个资源条件、两种信号的结果。接应者在下面不会给上层施法者凭空提供援助。选择退路时不读取隐藏的守卫资料或未来结果。

- [事前核对](egress_plan.py)以已知的高度、上行路线、起身、移动、攀爬速度、能否花动作或附赠动作治疗、绳索及付费法术为依据。逐格消耗移动，不能把本回合差半格的移动留到下回合用。估计回程余量时假定按路走得通，不用后续实掷结果。攀爬失败、遇敌受伤、动作被打断和路线被占留到实跑结算。预估能走和确实脱险分别记录。
- [到场与离场](egress_field.py)从 L27 高度 70 尺出发，到 L28 的 85 尺。普通攀爬走到井边 5 尺、爬升 15 尺花 30 尺移动，再移 5 尺踏上楼面。速度 30 尺的角色如果先在等待时爬到 80 尺，下一回合接近花 15 尺，剩下 15 尺可退回一格井壁。若要避免借机攻击，还得留出撤离动作。这不代表所有职业都能同时施救。提前上移只用已经见识过的井壁凹槽，按原书第 87 页付 DC 12 运动检定，失败不改位置。不会让接应者抢先占用取件人需要的绳索。
- 井口高度 85 尺的水平格按可立足的边缘处理，下方才是垂直井壁。楼上离开井口的实心地面阻挡下方视线。站在井道内仍能直接看到正上方开口处的角色。井口较开的压力对照允许上方临边者与井中高度 75、80 尺的角色互相看见，实际攻击仍须够得着。井壁上失能的角色跌落，按落差和实际反应结算。没有把一方的施法视线和另一套遮挡下的安全性合并。
- 借机攻击要求有反应、能看到、确实因主动移动离开触及范围。每名中型守卫分别记一次反应，在守卫的实际回合开始刷新。坠落本身不触发借机攻击。按当版数据使用单次拳击，不得把多重攻击当反应。[2024 战斗规则](https://www.dndbeyond.com/sources/dnd/br-2024/playing-the-game)与[规则答疑](https://www.dndbeyond.com/sources/dnd/sae/sage-advice-compendium)可对照。撤离替代原本未用的动作，不同时保留闪避。治疗后不刷新移动、已花的法术位或反应。
- [途中观察](egress_option.py)只在能走到且能停留的井格看。看不清仍按原行动继续。看得见时根据目标状态和实际射程检查是否可以施救。若提前停下，按已走的路计费。[尝试让绳](egress_line.py)在同一位置试抓井壁，成功才能空出绳索。[实际行动](egress_tactics.py)另外登记施救前后的生命、剩余移动、反应、后续敌方攻击和谁被击倒。
- [首次施救后的行动顺序](landro_order.py)只纳入到场就实际救醒同伴的记录。每条先匹配两组原始施救状态和结果，再核对改变顺序策略前的座位、回合、两人生命、伤员是否倒地、能用的移动和退路。公开顺序的对照从接应者当回合起沿先攻表循环检查。守卫是共同先攻的一个组。只掌握此前声音和当前站位时，不给隐藏的下一行动顺序。

## 复建

先执行[楼下接应的复建](rally.md#复建)，保留同一 shell 的 `z`、`x`、`args` 和 `workers`。下列临时结果只写到同步目录外。并行数不超过实际可用物理核心数和 16。

```bash
set -eu
e=$(mktemp -d /tmp/5r-egress.XXXXXXXX)
python -B -m strength.adventure.egress_trials select "$z" "$e/selected.json"
for arg in "trials pilot spot" "trials all match" "choice pilot sample" "choice all ledge"
do
  read -r job scope name <<< "$arg"
  python -B -m "strength.adventure.egress_${job}" "$scope" "${args[@]}" "$e/selected.json" "$e/$name" "$workers"
done
python -B -m strength.adventure.egress_line "${args[@]}" "$e/selected.json" "$e/rope" "$workers"
python -B -m strength.adventure.egress_tactics "${args[@]}" "$e/selected.json" "$e/judgment" "$workers"
python -B -m strength.adventure.egress_report "$x" "$e" "$e/report"
python -B -m strength.adventure.landro_order select "$e/judgment" "$e/care.json"
python -B -m strength.adventure.landro_order "${args[@]}" "$e/care.json" "$e/order" "$workers"
python -B -m strength.adventure.landro_results "$x/books" "$e/report" "$e/care.json" "$e/order" "$e/report/order"
diff -qr "$e/report" docs/work-notes/egress-20261219
PYTHONPATH="$PWD:$PWD/tests" python -B -m unittest test_egress test_rally test_reclaim test_weight_preview test_review_skill_bundles
python -B -m strength.weight_preview --check
python -B tools/build_review_skill_bundles.py --check
```

## 从哪张表查

1. [汇总程序](egress_report.py)先校验输入、原有整队结果和此次各分支的同场对照。固定斜格五尺为主，五尺和十尺交替作参照。两套分别核对上层、井壁、下方通路和实际距离。若主量距内部冲突，整批改用核过的替代量距。只有结果不同不会触发回退，替代量距也出错就停止出表。
2. `same` 是同一批安排接应的开场。`treated` 只看确实有救治的记录，不同策略选中伤员的机会可能不同。`firstAid` 从同一次首次救醒分开比较。`availability` 记录真正面对出发决定时的行动、伤情、绳索与回程时间。`options`、`sight`、`line` 分别记录撤离选项、途中观察和让绳。`differences` 用同一开场查得失。`examples` 保留具体位置、事件与施救轨迹。原始事件的回合、座位均按程序中的记录号。
3. `prior` 为原先判定，`floor` 修正楼板遮挡，`openFloor` 开放临边视线。`spare` 能安全移动就用余下移动，`press` 还允许承受借机攻击。`low`、`high` 在等待时尝试先爬 5、10 尺，`stay` 上移 10 尺但不接着移动。`lowOpen`、`expose`、`exposedCheck` 单列守卫也能看到井壁的压力。看主动上移带来的影响时要比较同一种视线条件。
4. `check` 上移后看能否按时治疗、是否有额外回合和安全离场办法。收到紧急信号时允许额外冒险。`checkGround` 从原平台出发。`safeOnly` 要求当前绳路可用且有当回合治疗并受保护退回井壁的预算。`tenth` 另给最后一轮机会，其余沿用九轮。两种倒计时均从真正取件开始。
5. `look` 与 `wait` 对照见到人就留在井内和额外等候。后者仍须有可用的时间。`yield` 允许试抓凹槽让绳。`healOnly` 在井内看得到且能救治伤员才停下，`handover` 再尝试让绳。`highLook`、`lowLook`、`checkLook` 验证先上移再观察。`openLook`、`openWait`、`openHigh` 另验井口视线。
6. `treated` 作为策略名指只在到场已救醒人后才考虑冒险撤离。`fit`、`screen` 分别要求健康或额外具备护盾术防护。`balance` 同时核对已救醒、生命过半、现场可见威胁和绳路或可用羽落术，沿用途中救人并让绳。`back` 再加提前上移和时间检查。`alert`、`openPress`、`backOpen` 另核井口敞开条件。这些均为检验用的选择，不是玩家行为频率。
7. `panels`、`whole` 和 `net` 将每项变化加回上轮对应的完整任务和普通替补，保留没走到此处的开场。`order/turns` 与 `order/joint` 专门给出先后顺序和同一次治疗后的结果。[局部顺序汇总](landro_results.py)在 `order/whole` 把局部改动还原到职业的完整分母。两级目录的 `opposite` 各自记录方向相反的情况，`order/history` 保留累计次数。两级验收清单都明确排除正式发榜。
