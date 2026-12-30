# 2E　从安置到折返

[工作记录](../../docs/work-notes/2026-12-25-refuge.md) · [切换安置与救援条件](../../docs/weight-preview/refuge.html) · [文件与执行包校验值](../../docs/work-notes/refuge-20261225/evidence.json)

## 复核

需要本项目固定版本的规则资料和既有 2E 证据。从项目根目录运行。

```bash
python -B -m strength.adventure.refuge_report
python -B -m strength.refuge_choices
python -B -m unittest discover -s tests -p 'test_adventure_refuge.py' -v
```

要重算全部起点和补测，可使用同步目录外的独立目录。下面最多使用八个物理核心。保留半途退出的目录时，第二次从 `--run` 继续，校验值不同则另建目录。

```bash
set -eu
work=$(mktemp -d /tmp/5r-refuge-XXXXXXXX)
export TMPDIR="$work" PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
export NODE_OPTIONS=--v8-pool-size=1 UV_THREADPOOL_SIZE=1
python -B -m strength.adventure.refuge_report --cold "$work/native"
python -B -m strength.adventure.refuge_report --run "$work/native" 8
python -B -m strength.adventure.refuge_report "$work/native" "$work/results"
python -B -m strength.adventure.refuge_report "$work/results"
python -B -m strength.refuge_choices "$work/preview.html"
cmp docs/weight-preview/refuge.html "$work/preview.html"
```

## 分组与复算依据

[验收器](refuge_check.py)从原有行动和当前规则检查资格、付款、看见了什么、是否真实到场，独立重算驱散、路程、奥秘和接替。[报告](refuge_report.py)从压缩回执重建每条请求，按上一步实际遇到的场面确定补测资格。保留原记录和补测两条明细。[汇总](refuge_tables.py)只替换明确修正的行，每种方案各自使用原分母。量距由 [grid_policy.py](grid_policy.py) 对整批处理。备用尺须独立通过，不能逐例选择。

| 试算 | 回放数 | 规则与限制 |
| --- | ---: | --- |
| [原队](refuge_trial.py) | 256 | 64 个编号 × 两种安置 × 两套量距。法师的[搬运](refuge_drag.js.inc)使用实物转移，魔契师[实际接手](refuge_policy.js.inc)。房间边界先于区域坐标。持续到交付或下一处待查位置 |
| 预兆 | 64 | 仅对同批中实际发生接管的 32 个编号启用一枚 8 点预兆。在此之前逐项比较原有行动 |
| [负重](refuge_weight.py) | 16 | 4 个编号，比较交包与不交包。145 磅为条件，包含两套装备。没有给所有物种统一体重 |
| [资源](refuge_resources.py) | 88 | 11 个仍能回访的现场，分别增加休息、拿掉灵体卫士、拿掉黑门支援、拿掉治疗法术。后两项仍按原有队伍剩余资源执行 |
| [额外交接](refuge_backup.py) | 10 | 上一项丢失钥印的 5 个现场。直接查验伤势与后援实际抵达。复用[旧通路](cloud_passage.py)的两端通行读法 |
| [幸存者](refuge_relief.py) | 18 | 三个确定需要折返的现场。比较[纸条](refuge_signal.js.inc)、[自疗与救援](refuge_return.js.inc)及[驱散、靠近和会合](refuge_encounter.js.inc) |
| [尸妖查看](refuge_search.py) | 18 | 三档检查时机。保留动作、位移和实际到场时刻。检查后是否攻击未作假设 |
| [配对重新掷骰](refuge_recheck.py) | 108 | 三处各两种策略、原序和八次追加、两套量距。仅第 14,508 至第 14,760 秒之前的局部行动按交锋、重复编号、人物和事件寻址。自然苏醒与后续门前骰面不变 |
| [武士折返](refuge_flight.py) | 24 | 六次有活着的受驱散者，暂退及尽早回来各自重放。失能者的被迫移动放到下一次实际移动窗口，不能使用动作、附赠动作或反应 |
| [再救援](refuge_relay.py)与[自疗](refuge_margin.py) | 8 | 另有人还能行动就继续。控制效果结束后复核重新交战。第一座门已有的低于或等于四分之一生命时先考虑自疗，也在第二座门前试算 |
| [高环位](refuge_slots.py) | 14 | 确实需要另一种支付的现场与仍付三环的对照。含 2 条严格负重记录。主表按实际执行后的结果列出 |
| [战役延续](refuge_continuation.py) | 36 | 3 处 × 两种庭院死亡豁免 × 两套量距 × 原队与两种新人方案。只比较同一次回门房前后的影响 |

共 660 条回放。第 14,412 秒是巡逻动静，第 14,436 秒是第三轮结束，第 14,508 秒是这次牧师的自然苏醒时点。没有把时钟、生命值或未来骰面告诉行动者。搜索组只改变守军到场的假设。移动组与不移动组均未替换巡逻队。进入实验室后必须仍有停战依据，等待期间仍检查升警和实际打断。

## 交付与归因

- 两座黑门分别占 45%，后援实际通过占 10%。标为完整的条件是三项都已确认。`credit` 只加已核实的项目，未决仍单列，不能作为正式结果。受伤未死、恢复行动、回到门房和全员脱险互不替代。
- 新人的对照在同一名游荡者已确认原队死亡、取得钥印并到门房之后开始。阵容中的新法师在加入前在场外，系统核实此前原队的时间、位置、伤亡、情报、钥匙与支付相符。无新人版本根本不创建该成员。新增一人可用的法术位由独立人物卡支付。
- [战役对照](../../docs/work-notes/refuge-20261225/campaign.csv)中的 original 取无新人路径，extended 取对应战役路径，additional 与 lost 是两者各自独有的项目，same 是两边都完成的项目。最初只有四名队员，后加入的人不能改写原队的死亡记录。
- 仍需在其他合法队伍、装备和不同任务上继续验证。无留言的路径没有断言无法推理，守军发现伤员后的处置没有代为指定。没有把局部出现率或困难程度换成新的权重。
