# 飞行术、携带和下井

[结论](../../../docs/work-notes/2026-12-30-lift.md) · [事前边界](plan.md) · [验证输入](../../../docs/work-notes/flight-20261230/events.json.gz)

仅用于局部复核。输入沿用上轮持件现场，先试 238，再走另外六个相同条件的现场，最后从剩余 494 个已有开局各取至多一个符合者。用与战斗无关的固定次序排列原位置，只看当时阵容和行动资格。既有剧情、场上状态、队友、轮换、骰流与交付终点不变。不分发本机运行库。

在项目根运行，用 Python 3.12 和上一轮 [ROLES 与 ARCHIVE](../discovery/README.md) 的同一份签收输入，原分工未压缩 tar 摘要见前次记录。每条是单物理核受保护负载。所有输出从一开始就放在同步目录外，保留主机预留、温控和任务锁。

```bash
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD/tools/adventure_assignment/discovery:$PWD/tools/adventure_assignment:$PWD"
f=tools/adventure_assignment/flight
out=$(mktemp -d)
export TMPDIR="$out"
for phase in example repeat other; do
    python -B "$f/flight_trial.py" "$ROLES" "$ARCHIVE" "$phase" "$out/$phase"
done
python -B "$f/audit_flight.py" "$ARCHIVE" "$out/example" "$out/repeat" "$out/other" "$out/verified"
python -B -m unittest discover -s tests -p 'test_adventure_escort_flight.py'
```

- `flight_trial.py` 重新立起原队，核对费用、接触前状态、额外载重和原有准备。原三个场次组按已声明的条件分开。出现无法验证的路线就阻止该对照签收。
- `lift.py` 复用撤离执行器，一次施法，一份专注，持续中才能飞。以实际付款后才发生的接触、移动和受击为准。绳索若改派，必须另查维持原顺序的分支。补查井底有人时的碰撞裁定，不补造上层地图。
- `audit_flight.py` 从初始余额、付款、各次受击、豁免、位置、物件交接与人员记录独立重建关键事实。核签过的口径没有未覆盖的救援骰、二次羽落或悬空相撞。额外骰或新状态要补证据后才能扩围。公开测试可直接从压缩事件重建全部汇总。
- `events.json.gz` 每条为样本组、原下标、位置、配法、原开局、固定五尺与交替两套现场。现场内第一项为分工前状态，第二项按方案分支。每条保留 receipt、log、terminal。行动日志列为时点、逃生轮、动作、细项。原始付款、先试顺序与人员掩码沿用[上一轮字段](../README.md)。
- `matched.json.gz` 按原下标、位置和量距逐条列出费用和结果。`outcomes.json` 分组列依次为样本组、量距、批次、分工和观测。fast 为旧快手，ground 为战士无额外飞行，lift 给战士，self 给施法者自己，dual 一次四环给两人。PriorLine 维持原来的首位用绳人，Plain 不另用可选撞击。配对按前者到后者，more 和 less 分别数后者更多或更少的场数。deliveryPatterns 三位按 fast、ground、lift 依次排列，1 表示该方案确认交付，0 表示尚未确认。
- provider、runner 是指定的奇械师和战士。两人均脱险为 both，同时确认交付为 bothWithDelivery。through、outside、dead、unknown 分别为过门、已脱险未过门、死亡、安危未决。paid 是分工以后全队用槽次数，slots 为全程。各人过门时的余额要分环单查。`end.landed` 是最后一名飞行目标撤出后主动结束。若专注中断后还能离开，仍按实际记录验收。
