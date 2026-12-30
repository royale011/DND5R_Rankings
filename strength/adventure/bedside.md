# 2E　核实一次屋内接触

[工作记录](../../docs/work-notes/2026-12-26-bedside.md) · [上游安置与守候](refuge.md) · [救援终点](rescue-episode.md)

## 证据范围

[原案](refuge_search.py)确定守卫从哪里来、何时到门前、何时进门、进门时能看见谁。保留原来的三处警戒记录、三档额外等待和两套量距。所用的室内接触假设限定为五尺，不能从区域号推出房内任意两人的距离。巡逻者在庭院已经用光箭矢。此处沿用原战斗的近战武器。其他房间的人不会因此获得视野。

[接触执行](bedside_contact.py)从原有不可变运行包生成一个有独立标识的版本。按第 31 区的说明，未完全苏醒的原守军服从 Phaia 的特定命令。解除这里的威胁后，仍能看见后来从庭院进门的巡逻者。攻击在原行动执行器结算，受到伤害时注销旧的稳定记录，并调用[共用的零生命值结算](life_runtime.mjs)。原地查验与攻击分别收费。查验组最久观察五次行动，只用于覆盖这组已有的先后顺序。攻击组在首次命中的动作后分别检查停止和打完连击。没有把五次写成任何任务的期限。

[接触核验](bedside_report.py)逐次回读目标、护甲、优势、实际伤害、死亡豁免、原定苏醒、动作、附赠动作、环位和引导神力。核对原来的 18 个无后续对照时，只消除已经稳定者账上留存的旧死亡豁免点数。前段实际受到的伤害、死亡与苏醒时间必须相同。卧倒不一定昏迷。对已经醒来的伤员，近身攻击有优势仍需另外核对是否重击。

[回到庭院](bedside_return.py)只延续两种驱散策略。重新进入时检查谁还在庭院，不能让已经离开的尸妖占两处地方。按[当日回执](bedside_day.py)检查读信只花一次动作、入口、伤员、拿回钥印、集合和两座黑门的实际奥秘检定与交接。见到尸妖只作确认威胁的条件。是否立刻使用驱散仍是策略对照。自疗但没有驱散的局面仍需处理敌人，未借用其他路线的交付。

[再干预](bedside_after.py)在同一条路线上分别补完危急时刻、门前低生命值时的治疗和从实验室出发前的保护。沿用原来的死亡豁免，不假设又有援军或又受攻击。[后续验收](bedside_outcomes.py)对未经补测的路径保留其原始权重和结果。表中 `confirmed` 是已经确认的成果，`pending` 表示后续还须复核。没有证据时不把 0 写作任务失败。

## 运行

先在项目根目录核对已提交的三组记录。仅从原始任务重建时，才需要另按[上游说明](refuge.md)在同步目录之外准备 `$w/native`，包括原始安置回放和对应的 2E 运行包。

```bash
export PYTHONPATH="$PWD:$PWD/tests" DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1
python -B -m unittest test_adventure_bedside
```

从头复算时采用一个工作进程，进程数至多为可用物理核心数，且不超过 16。每次改变运行包版本，都要重核前段。从未跑完的位置继续时保留对应版本的外部目录。

```bash
export TMPDIR="$w" NODE_OPTIONS=--v8-pool-size=1 UV_THREADPOOL_SIZE=1
n=1
python -B -m strength.adventure.bedside_contact "$w/native" "$n"
python -B -m strength.adventure.bedside_report "$w/native" "$w/contact"
python -B -m strength.adventure.bedside_return "$w/native" "$w/contact" "$n"
python -B -m strength.adventure.bedside_day "$w/native" "$w/contact" "$w/court"
python -B -m strength.adventure.bedside_after "$w/native" "$w/contact" "$w/court" "$n"
python -B -m strength.adventure.bedside_outcomes "$w/native" "$w/contact" "$w/court" "$w/after"
```
