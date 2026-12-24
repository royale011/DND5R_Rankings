# 2E 门口、交接和回头救援的复算

[工作记录和裁定](../../docs/work-notes/2026-12-24-legion.md) · [离线对照页](../../docs/weight-preview/legion.html) · [上轮原表](patrol.md)

## 从仓库内证据复算

以下命令在项目根目录执行。需要固定的规则资料、人物和之前提交的记录。不需要本轮原生运行目录。

```bash
python -B -m strength.adventure.legion_results
python -B -m strength.adventure.legion_handover
python -B -m strength.adventure.legion_after
python -B -m strength.legion_choices
python -B -m unittest discover -s tests -p 'test_adventure_legion.py' -v
```

## 从头建立原生程序和会话

示例以八个物理核为上限，重建文件放在同步目录外。相同版本可以从已有的逐场文件恢复。每次生成报告用新目录。比对解压后的记录和各表，压缩结果可能随工具版本而变化。

```bash
work=$(mktemp -d /tmp/5r-legion-XXXXXXXX)
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1 TMPDIR="$work"
export NODE_OPTIONS=--v8-pool-size=1 UV_THREADPOOL_SIZE=1
python -B -m strength.adventure.legion_edition "$work/play" 8
python -B -m strength.adventure.legion_field "$work/play" 8
python -B -m strength.adventure.legion_stock "$work/play" 8
python -B -m strength.adventure.legion_cure "$work/play" 8
python -B -m strength.adventure.legion_results "$work/play" "$work/return"
python -B -m strength.adventure.legion_gate "$work/play" 8 "$work/return"
python -B -m strength.adventure.legion_branches "$work/play" 8 "$work/return"
python -B -m strength.adventure.legion_wait "$work/play" 8 "$work/return"
python -B -m strength.adventure.legion_handover "$work/play" "$work/gate" "$work/return"
python -B -m strength.adventure.legion_court "$work/play" 8
python -B -m strength.adventure.legion_vigil "$work/play" 8
python -B -m strength.adventure.legion_after "$work/play" "$work/late"
```

### 一、返程

[四个程序和逐场证据](../../docs/work-notes/legion-20261224/evidence.json)以既有 128 个开局、两种补员去向为基础。早期实际未发生的调动不能让同一开局变成两份独立样本。短暂停留和高警戒另查。

- [巡逻队](legion_draw.py)沿用首次踏入 33 区的付款记录和警戒。只在入口没有当场拦人的守军时掷表。尸妖带骷髅为展示条件，带僵尸作对照。平民靠近押送者和与之分开也分别运行。死亡、尚未查明及没有过门都分开记录。额外队形不进入 `all` 的分母。每组的 `A`、`B` 按开局批次分，`9`、`10` 按等级分。
- [队伍行进](legion_column.js.inc)按实际速度、疾走、投射和近战距离查账。原书为 2014 年代冒险，除章节另有指明，新增怪物取原版 MM、TftYP 与 MTF 对应条目。玩家沿用项目 2024 人物。[接战](legion_edition.py)给实验室中的半活化个体和独立巡逻队不同权限。不能把 31 区的 Deathlock Wight 也激活。恐惧武士过第三轮仍在时，先升警戒，停在下一次操控开始前。不死坚韧按单次伤害、重击和光耀例外处理。僵尸投身战斗要付疾走，巨魔分别查火焰和再生。各次掷骰按开局、行动者和事件分别取用。
- [弹药](legion_stock.py)给新增巡逻队按原版 MM 的投掷武器 2d4、弓 2d10 计数。原先足够的路线按已核实的动作复用。会用超的路线从原开局重放，查用尽前应相同的记录以及用尽后何时接近。没有给第五环保留组打开第五环火球术。旧庭院、其他章节和所有敌人的弹药仍需分别核对。
- [灵体卫士](legion_spirits.js.inc)只在返程、牧师守在 33 区门边、至少三个能看见且在范围内的敌人、同伴和平民可明确排除时考虑。先处理眼前的倒地同伴，使用可用的最低环位。按非邪恶牧师取光耀。检查每个敌人回合末的一次豁免，另测出现时也触发。减速后仍能走完本批的近战五尺。按实际伤害检验专注，逐击支付损失。敌手清除后主动解除，不用后队去冒险。没有模拟移动扫过多人、冲进中途增援、复杂视线或所有敌方施法。
- [救治](legion_cure.py)在开门前先检查施法者本人。检查生命、实际施法条件、法术准备、剩余环位和行动时刻。选择最低可用环位，优先保留最后一个三环位给后续机关。实际施放后等到下一轮再开门。站位和动作耗时可与队友本来要做的准备重叠。没有从下一次巡逻的结果倒推治疗。
- [逐项检查](legion_checks.py)和[汇总](legion_results.py)核对 168 条按本批抽取的返程和队形对照、255 条达到人数条件的施法对照、56 条超出库存的补跑、95 条达到伤势条件的补跑，共 574 条。发出警报后未解决的接管仍未决。表中次数是确认量。无返程的开局没有新增返程成本。使用次数与环级总和均不折成额外任务分。
- 空间模型只有最后 30 尺、门边、逼近、两个平民站位和一个偏移落点。逐项核实斜格固定 5 尺与交替 5、10 尺下是否跨过射程、触及或作用范围界线，保留原来的局部距离对照。此次没有发现同一规则自相矛盾，不切换整批量距。这不是完整地图的逐格战斗。
- 上述条件不代表强制所有巡逻都主动攻击。原书允许塞尔人危急时交涉，平民会设法躲开战斗。两种固定队形只检查安全施法条件，尚未给出移动偏好、投降和俘虏出区的结果。更高警戒、尚未抽到的表项和 Tarul Var 接手以后的施法未计。

### 二、重试和换人

[交接证据](../../docs/work-notes/recheck-20261224/evidence.json)从采用自疗、允许五环、灵体卫士按敌方回合末触发的普通队形继续。相同条件不重复执行。原本停在重新评估或没有施放解除魔法的窗口才可能受影响。普通补救试本人继续，换手对照在第一处改为魔契师接手，再单查归还后全队等一轮，另有高环解除魔法对照。高环对照也允许本人继续。交接成本从首次处理第一道黑门起算，和返程表的起点不同。

- [换手](legion_gate.js.inc)允许重新说明查书得到的事实。核对发话者和接收者、六秒说明、实际持有、归还、失去行动能力后的治疗和取回。再次评估用的是之前实际损失的生命，不能读取未发生的伤害。低血量被击倒时，损失可能低于原攻击的伤害，本次只把它当作参考。
- [分支](legion_branches.py)只展开三个开局里第一次停手后，31 区的第二次检定。其余条件和骰序固定。计两个 d20 和两个 d6 的 14,400 个等可能组合。成功时不承受反噬，原骰的成功能代表该组。失败时按总伤害 2 到 12 分别重放，保留实际资源、掉落和继承的行动顺序。只有成功与否和实际伤害影响这个位置的后续，不能套用到按失败幅度判定的检定。
- [核验](legion_handover.py)覆盖 50 条普通补救、6 条整队和 198 条失败路线。只重掷此处。两种补员条件分别展示，未把成功对照和枚举再相加。新增的 `newDrop` 只统计这一次反噬直接击倒操作人的可能性。

### 三、此前没抵达的 57 场

[再查庭院与伤员](../../docs/work-notes/vigil-20261224/evidence.json)限定补员留守 35 区。先按[原阶段](legion_court.py)实际记录筛出 33 个观察期结束时仍在交锋的开局与 7 个不宜单独返回的开局。保留已支付的攻击和伤亡，延长到最多 40 轮。后一组要先有实际查书动机，全队返回北口，清除仍在的敌人，法师再按预定方向查书。

[逐人查看](legion_vigil.py)复核原先与新增的 12 处救援，各试等待和醒后协助。施救者回到庭院后才查知伤情。只在原守军已清、法伊亚离开、能留下观察且不跨过新警戒的条件下等待。没有补长休、短休或免费起身。Kelson 的自然恢复从实验实际停止起算。牧师醒得较早时可以先救别人。同伴或病人在出手时已醒就不能再按旧消息花位。时钟先到四小时时保留新遭遇未决。联络需走到 32 区石前、身上有钥印并实际取得回应。这只证明接通，没模拟求援谈判或缚魂。

[最近状态](../../docs/work-notes/vigil-20261224/closures.csv.gz)保留全部 57 个开局，包括 5 个不在这两批续跑范围内的旧停点。记录死亡人次仅限各自停点，不等同终局。不能用缚魂、团灭后重开或新卡替换，直接填补未验证的后续。
