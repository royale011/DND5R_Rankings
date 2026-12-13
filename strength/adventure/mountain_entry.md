# 1E　同一队伍进入山门守备区，再保住退路

[后续重放](stone_tooth.md)接着检查退入树林、观察烟源、恢复、打结、下攀和撤回。下文仍保留原批次的首次检定。

[更新后的入口转移、实跑和撤离范围](../../docs/work-notes/2026-12-13-regroup.md)修复了恰在门线开始或结束移动时的区域记录。执行新版时继续运行文末的复核程序。以下保留前一版的判据与原始对照。

这版使用 `1E-mountain-door-interior-v2`。进入守备区和全员撤出仍各占 50%。沿用[原山堡程序](mountain_return.md)的行动、视线、生命、背负、门和守卫状态。原有的西厅集合点与各批记录保留，便于复查目标变化。

## 先确认每个人实际去了哪里

| 路线 | 什么时候承认这一人已进守备区 | 还缺什么 |
| --- | --- | --- |
| 正门 | 通过 2 号房的矮人之门，身体已完全进入 3 号房一侧 | 本地运行模型中的门线在 90 尺处。按五尺占位，身体中心到 92.5 尺才够。原来 100 尺的西厅集合点仍是可选站位 |
| 烟囱 | 确实下到 7 号房 | 看见烟、找到洞口、固定绳子都不等于人已下去 |
| 兽人隧道 | 先到另一层的 21 号房以后，再实际进入守备区，例如从 15 号房沿大楼梯抵达 10 号房 | 不能把 21 号房直接连到 10 号房。中途的敌人、地形、路程和支付仍须由现场程序证明 |

[入口判据](mountain_entry.py)只汇总经执行器核实的越界事件。四名原成员都要有实际到达的依据，同一人往返不能补另一人的缺口。允许不同成员走不同的已核实路线。观察结束时证据不足仍是未知。撤离要等四人都进入后，再按原规则核对每名成员在安全区的最终状态。背负、拖行沿用原有的实际承重、移动和生命检查。门外提前离场不算完成撤离。

正门用[逐次移动记录](exit_checks.py)核对进入事件和前后顺序。通过门线的转移和整个身体离开门道是两个时点。队友已经在外侧转弯处站定时，下一轮可再移动五尺给后面的人让位，必须付出本轮真实移动力。没有把后面的人直接移到空位。

## 分开重算三件事

1. 只加入让路的选择，保留原定西厅集合要求。比较原计划和新计划实际撤出的人数。
2. 固定上一组行动，按新地点再查一次进入时间。`reinterpreted` 仅表示旧行动在新目标下的读数。
3. [重跑现场](door_feedback.py)时，改变裁判和个人视图的到达位置。只有亲历或看到同伴已经到达的人才更新其观察。队伍可以更早折返，不给角色阅读裁判名册的权限。复查同一批动作时看不到这种后续影响。

开门另用四种策略。原策略 `repeat` 用作对照。`maximum` 只在本人掷出 20 仍失败后才停止重复，适用于公开本人的骰面。`once` 在本人第一次失败后便撤回。`wait` 在本人第一次失败后最多留两个回合给内侧的队友反应，再考虑撤回。等待时仍能做其他合法动作。门重新打开且自己看见时，旧的失败记录不再限制下一次尝试。各角色没有自动共享检定结果。首次推门失败以前，其余条件和选择保持相同。没有人推门的场次不另起一份重复样本。

## 烟囱目前能核到哪里

[原文位置和技能输入](entry_trials.py)区分侦查、走到附近、发现入口、实际下攀及其后续。原作《愤怒熔炉》第 35 页要求向导初上山坡时作 DC 10 求生检定。成功只给出大致方向。到达 B 附近，被动察觉 15 可以发现烟囱，主动寻找烟源为 DC 10 察觉。到达 C 附近，被动察觉 15 可以发现兽人隧道，花时间搜索该处也会发现。这些都不凭空把角色放到对应区域。

第 40 页的烟囱约 80 尺。此处按每人首次独立检定一次比较，运动 DC 15，顶部已可靠固定绳索时降到 5。差 5 或以上需要 DC 10 力量豁免。掉落时还有剩余高度、热炭、声响与守卫的反应。首次检定失败并非必然坠落，未一次通过也不能认定队伍最终进不去。

固定四人没有登记绳索。[游荡者的起始选项](https://www.dndbeyond.com/sources/dnd/br-2024/character-classes) A 自带[窃贼套组及其中的绳索](https://www.dndbeyond.com/sources/dnd/br-2024/equipment)。第 34 页也说明可以在矿镇布拉辛德尔补给。采购要在行程中实际成立，一条绳索按 XPHB 为 1 GP、5 磅。不能见到烟囱才回头宣称早就买过。普通装备表没有证明这支队已把足够的绳索带到顶端或找到可用锚点。打结对照单独假定物品、长度、锚点与动作条件足够，并检查使用者能否一次打好结。

第一轮只报告烟囱的条件概率和隧道的入区判据。绳长、定位、多人相互协助、中途保护、羽落术、重试、落地遭遇、从 21 号房上行和其他完整日程均未作为已通过的事实。这些缺口不改变正门的实测。

## 复算

按[同队对照](decisions.md)准备好 `sectors/native`，将其位置赋给 `native`。工作目录须在仓库外。先装配原版作为父包，后续只改新建的副本。

```bash
work=$(mktemp -d)
mkdir "$work/base"
python -B -m strength.adventure.mountain_return_edition --work "$work/base"
python -B -m strength.adventure.exit_checks --base "$work/base" --work "$work/line" --workers 8
python -B -m strength.adventure.door_feedback --base "$work/line" --work "$work/active" --workers 8
python -B -m strength.adventure.entry_recheck --base "$work/active" --work "$work/further" --workers 8
python -B -m strength.adventure.entry_trials --base "$work/base" --native "$native" --out "$work/checks"
python -B -m unittest discover -s tests -p test_adventure_entry_routes.py
```

`exit.jsonl` 的 `start` 是原来记录，`end` 是让路对照，`interior` 是同一条轨迹测得的新入区时刻。`feedback.jsonl` 的 `parts` 来自改过现场目标的重放。只有 `repeat` 覆盖所有行。比较四种决定须限制到同一批实际推过门的记录。`chimney.csv` 每行同一身份、成长路线与固定队伍，`Party` 和 `Reference` 是同条件角色队与替补队。个人首次攀爬用 `first`，四人首次均通过用 `all`，至少一人需要豁免用 `anySave`。不得相加。


## 精确门线与重新集结

[当前版本](mountain_positions.py)对同组控制器统一应用[走过的区域](doorway_steps.mjs)。20 尺属于门外，90 尺属于堡内。恰好到达一条分界线和从线上离开分开计算。经过每个相邻区域时仍须交给原有会话检查移动和乘客。实际进入的条件仍然是全身通过，并非中心刚好到达门线。

在上面的 `door_feedback` 生成 `$work/active` 以后执行。各次调用使用内容指纹锁定的输入，旧运行包不变。`--workers` 可按可用的物理核数增加。新试验也有生成过的记录可以直接复核。

```sh
python -B -m strength.adventure.doorway_recheck "$work/active" "$work/recheck" --workers 1
python -B -m strength.adventure.retreat_risk "$work/active" "$work/retreat" --workers 1
python -B -m strength.adventure.return_bounds "$work/retreat" "$work/active/regroup.mjs" --workers 1
python -B -m strength.adventure.regroup_state "$work/retreat" "$work/active/regroup.mjs" --workers 1
python -B -m strength.adventure.feedback_verify
node tests/adventure-doorway-steps.test.mjs
```

`retreat.json` 保留有未知后续时的原范围。`bounded.json` 限定在本队和本次行动中没有其他有效复活路径，逐场判断还有哪些结果可能实现。`open.json` 保存仍待判定的时刻、位置、生命、死亡和稳定状态。不要把观察截止当作任务结束。
