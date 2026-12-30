# 出发前的选择与场内兑现

[本次试算与限制](../../../docs/work-notes/2026-12-18-departure.md) · [汇总](../../../docs/work-notes/routine-preparation-20261218/report.json)

本包用于排查准备、装备与任务执行之间的差异。输入为正式范围的角色身份和来源、已核验的成长记录、各模块的原生人物和明示条件。输出不进正式分数。不要把旧控制器、原生场景的完整行动和独立能力试验相加。

## 使用范围

- [出发前选法](routine_preparation.py)只接收已核准的当级书目、普通准备、独立授予、可用名额、必须保留的原稿选择、分工和确认缺少的材料。只试法师普通准备，不能拿来改写其他职业的习得记录。新增物资保留原方案，并另给重新考虑的方案。后续得到情报不能再调用初始建卡去换法术。
- [书目重放](routine_runner.py)用原构筑程序重做九个法师子职的每一级。先验有个明确边界。只在通晓语言和魔法飞弹都已入书、都没有被独立授予、确有可用普通位置时，试两种分工的变化。缺材料时优先保留其他已有准备，再补通用选项。不足时按入书先后填，其余同级同优先项用稳定散列打破平局。它们均是试算，不是选取概率。锁定选择不会因材料未到手变成空格。其他法术、包括未接入的用途，仍占据原有位置。
- [范围清点](routine_scope.py)仅取原环境、出发前、无额外投放的一批候选。按身份和等级计数，一种或多种合法备选出现该字段都只记一次。没有声明魔宠已经召来、昂贵材料已经买到或法术已经生效。
- [任务结果](../../../docs/work-notes/routine-preparation-20261218/days.csv)以全队完成度减同条件普通替补，单位为百分点。实际使用每个身份、等级和书目的原份额，跨子职和本阶段等级等份，`team=both` 时两支四人队等份。`batch=0` 是两批合看，初测每批 128 个开场。`activity.csv` 记未加权的程序调用数，同一开场可能多次出现。变化的分工不能被解释为对每位玩家的预测。
- `legacy` 补足已证实的空位，保留账面材料和魔宠的旧授予假设。`absent` 保持同样的准备列表和魔宠，禁止受测者用缺少的有价或消耗材料直接施法。`absentFamiliar` 再拿掉现役魔宠。两者仍有资格从书中学习和准备，始终准备、精通或招牌法术照常保留。
- `repack` 在明确缺上述物资、未携现役魔宠时重新安排普通准备。与之逐项对照的 `interpreter` 承担即时翻译，`quiet` 优先隐秘接近，`earlier` 优先较早入书的余项。`present` 额外有一只已经在场的魔宠，`focus` 有鹰眼术法器并重新考虑准备，`focusPet` 同时具备二者。`ordinary` 仍假设两种供应都成立并沿用旧材料条件。明确缺货是压力条件，不能由开场记录不全推断。
- [检查](routine_check.py)另用两批各 512 个开场。2B 的 `separate` 只把侦察检定的用骰与其他操作分开，保留检定引起的警报、休息、战斗和支出变化。不能说全日所有分支都逐事件配对了。4A、4E 的 `keep` 有玻璃眼却保留原来的法术列表，`focus` 则接受新列表。两者都要重放。所有代码替换只应用到同步目录外的试验副本，查不到预期位置就停止，不能写回发行程序。
- [入口文字和魔宠](salsvault.py)及[五级观察练习](survey_opening.py)均由原生队伍实际付款。原文或桌面给定条件改变时应逐条复核 [来源](salsvault_pins.json)。[港口对照](manifest_check.mjs)保留原 3C 的项目船期、预算和固定交涉开场，只核定各项实际交付。
- [菌洞对照](seagrow_opening.py)沿用原生二级队伍和新资格检查，除已具来源的普通准备外，两套方案保持相同的角色与队友。实测 128 个开场，各在两种房间距离、两种战术、是否提前施展法师护甲下重放。重复条件不算独立样本。旧场景文件 `prior-cave.json.gz` 保留修改前的定点比较。新测试按 `hold` 的战斗事实逐项复核原记录。`active` 单列敌人不再守住已失能者的选择。`whole` 仅作旧交付条件的对照。

## 复算

在项目根目录运行，依赖项目现有的规则子模块、Python 和 Node。下列命令不在同步目录内写临时文件。若只核对已经存档的数据，用第一段即可。

```bash
export PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
d=docs/work-notes/routine-preparation-20261218
w=$(mktemp -d /tmp/5r-departure.XXXXXXXX)
python -B -m strength.adventure.departure.routine_evidence "$d" "$w/report"
diff "$d/report.json" "$w/report/report.json"
python -B -m unittest discover -s tests -p test_routine_preparation.py
```

重新跑人物时，按顺序执行。工作目录必须未使用过；物理核心少于八个时相应减少 `workers`。最耗时的是重建法师和菌洞的逐回合战斗。

```bash
set -eu
workers=8
pkg=strength.adventure.departure
python -B -m "$pkg.routine_scope" "$w/roster" "$workers"
python -B -m "$pkg.routine_runner" "$w/books" run "$workers"
python -B -m "$pkg.routine_check" "$w/books" "$workers"
python -B -m "$pkg.salsvault" "$w/entrance"
python -B -m "$pkg.survey_opening" "$w/focus"
python -B -m "$pkg.seagrow_opening" "$w/cave" "$workers"
fleet=$(python -B -c 'from strength.adventure.allies_fleet_edition import build;import sys;print(build(sys.argv[1]))' "$w/harbour")
mkdir "$w/evidence"
node --v8-pool-size=1 strength/adventure/departure/manifest_check.mjs "$fleet" > "$w/evidence/manifest.json"
cp "$w/roster/census.json.gz" "$w/books/observations.json.gz" "$w/books/controls.json.gz" "$w/entrance/salsvault.json" "$w/focus/survey.json" "$w/cave/seagrow.json.gz" "$d/prior-cave.json.gz" "$w/evidence/"
python -B -m "$pkg.routine_evidence" "$w/evidence" "$w/independent"
diff "$w/report/report.json" "$w/independent/report.json"
```

脚本按地址核对已用的早期研究数据及原生角色，拒绝缺失、重复或改变的开场。详细输出还包括 `local.csv`，可按学派、人物等级、任务、队伍和批次检查均分。不同个案里的物资供应、受伤与恢复不能互相继承。

## 复查赠礼、救援与战斗时长

完成上面的菌洞重放后，沿用同一个外部目录。第一步要先核对追击组的实际行动，第二步只在符合条件的对照队里调用茹娜拉。第三步在另一份副本里延长观察时间，再从开场允许原本会空等的施法者移动到射程内。后续依次检查备用武器、增补箭矢、敌人绕行和失能者的占位。最后一步用新增的两组实际伤亡重做救援对照，始终单独结算。

```bash
python -B -m strength.adventure.seagrow_check "$w/cave" "$workers"
python -B -m strength.adventure.temple_return "$w/cave" "$workers"
python -B -m strength.adventure.seagrow_limits "$w/cave" "$workers"
python -B -m strength.adventure.seagrow_kit "$w/cave" "$workers"
python -B -m strength.adventure.seagrow_pursuit "$w/cave" "$workers"
python -B -m strength.adventure.seagrow_crossing "$w/cave" "$workers"
python -B -m unittest discover -s tests -p test_seagrow_controls.py
```

查看[各场赠礼与交还](../../../docs/work-notes/routine-preparation-20261218/gifts.csv)、[救援处理](../../../docs/work-notes/2026-12-18-seagrow.md)和[战斗后续](../../../docs/work-notes/2026-12-18-seagrow-followup.md)。两种准备共用观察条件。不能把战况未决、稳定但仍在敌人身边、全员死亡合成同一种未交付。

完成直穿对照后，按[撤离与掩护](../fungi_retreat.md)在同一批开场继续核对普通替补、救人分工、后续结果和可选外援。
