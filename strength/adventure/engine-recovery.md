# 复核巨像的取件、撤出、过门与待判结局

[取件前](../../docs/work-notes/2026-12-26-engine-recovery.md) · [接合、回援和统计更正](../../docs/work-notes/2026-12-26-after-blast.md) · [先准备六席和两条打法](choices.md#同一打法内比较)

## 先复算已登记结果

```bash
export PYTHONPATH="$PWD:$PWD/tests" PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
python -B -m unittest test_adventure_engine_receipts test_adventure_rod_and_blast
python -B -m strength.adventure.exit_confirm
python -B -m strength.adventure.gunner_egress
python -B -m strength.adventure.engine_review
python -B -m strength.adventure.rod_review
python -B -m strength.adventure.rod_shares
python -B -m strength.adventure.blast_review
python -B -m strength.adventure.delivery_bounds
python -B -m strength.road_overview
```

## 每份证据能说明什么

1. [撤出人员](exit_masks.py)记录撤出位置、生命、稳定、死亡、过门与当时缺席的原队员。[重建](exit_census.py)和[读回](exit_confirm.py)用角色、配法、量距、开局号、队员位置和原来两种取件分工的完整结果签收。五套逐场记录共同使用这份资料。新生成的角色或策略必须有自己的逐人证据。不能用全队过门数减去主角的撤出数。旧铳士两张表的更正见[复算](gunner_egress.py)，每次重放先确认旧场次的结果和资源记录完全一致。
2. [引擎室](engine_retry.py)只在相同入室状态、同样的尝试尚未取出时开始。检查没有移动旧碎片、没有重新分配位置、没有恢复法术位。每颗额外解除魔法检定骰的每个面都按原规则付费后继续执行。[验收](engine_receipts.py)逐一检查付款、伤害、动作、死亡豁免、急救路径、自然苏醒和启动自毁的时点。[分母](engine_review.py)始终使用全部 572 个开局。表 `cases` 和 `arms` 里的安危只覆盖再次取件成功、已经继续跑过撤离的分支。没有结算撤离的不能看成平安。
3. [携带方式](linked_rod.py)在第一次取件前固定。同一取件者已经实际携带两块时才尝试接合。只在上层的实体撤离阶段作这个决定，不影响第一轮原有的全队传送选择。先处理当面需要救治的队员。若守卫可以攻击，另试[当轮保留移动](rod_movement.py)。守卫每次反应只能打一次，触及、视线、位置、护盾术、偏转、闪避和倒地均按实际顺序处理。不能假定普通人花了一个动作还能免费脱离。[逐项记录](rod_review.py)与[三个验收时点](rod_shares.py)互相核对。表中 `retry` 只给此前取件停下的路线增加后续。另选携带策略时从原本取到的路线出发，不叠加重试的交付。
4. [爆炸现场](blast_status.py)保留所有已取出未交付，另查已交付但仍有人需要结算爆炸伤害的路线。上层边缘不等于已经进入井道。无支撑且在井中失去行动的队员与离手的物件分别坠落。原来的攻击、爆炸骰和过门记录不改写。自毁后下层的[搜救](blast_corridor.py)从真实位置与旧先攻开始。只在通道可见、能走、没有新增威胁且有证据能找到两块碎片时执行。一名队员从出口折返，先照顾伤员，再查物件，重新核实口粮、饮水与陆路时间。[逐场签收](blast_review.py)分开记录生命状态、行动、物资和过门结果。没有为上层重建虚构的地图。
5. [条件结算](delivery_bounds.py)把下层有实际交付凭据的分支与未能证实后续的路线分开。`intervals.csv` 中每行对应一种背景、席位、分工、量距、批次与打法。`condition=lit` 只给实际完成过门的下层回援补交付。各项 `Known` 是巨像这道题两边已确认部分之差，`Low` 与 `High` 是两队未决部分独立取界时的宽范围。`TwoTasks` 才将已确认的净增与民团题等份合看。三者都以 1 代表整个分值，乘 100 转成百分点。每份叶节点均保留研究标记，不能把确认部分、区间中点或极端值当作已经结清的正式分数。

## 从开场重新跑

先按[角色输入](field-kits.md)准备 `roles`。下面的 `w` 是外部工作目录，`n` 最多为 16 且不能超过可用物理核心数。每次换程序或输入时新建目录。运行下游之前先核对上游生成的文件与对应的已签收版本一致，尤其是完整原始路线和同一批开局。后续对照只读项目已验收的输入，不会自动选择别的运行目录。

```bash
w=$(mktemp -d /tmp/5r-escape-XXXXXXXX)
export TMPDIR="$w" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
n=1
python -B -m strength.adventure.exit_census "$roles" "$w/people" "$n"
python -B -m strength.adventure.exit_confirm "$w/people" "$w/exits"
python -B -m strength.adventure.gunner_egress "$roles" "$w/arms" "$n"
python -B -m strength.adventure.gunner_egress "$w/arms" "$w/earlier"
python -B -m strength.adventure.engine_retry "$roles" "$w/ranks" "$n"
python -B -m strength.adventure.engine_review "$w/ranks" "$w/retry"
python -B -m strength.adventure.linked_rod "$roles" "$w/joint" "$n"
python -B -m strength.adventure.rod_review "$w/joint" "$w/movement"
python -B -m strength.adventure.rod_shares build "$w/share"
python -B -m strength.adventure.blast_status "$roles" "$w/counted" "$n"
python -B -m strength.adventure.blast_review "$w/counted" "$w/after"
python -B -m strength.adventure.delivery_bounds build "$w/limits"
```
