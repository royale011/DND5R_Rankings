# 山路上有哪些行动真的改变了结果

[证据总览](../../docs/work-notes/2026-12-25-realized-actions.md) · [野火与后续](../../docs/work-notes/2026-12-25-wildfire.md) · [备用武器](../../docs/work-notes/2026-12-25-expedition.md) · [撤回与再出发](../../docs/work-notes/2026-12-25-second-sortie.md) · [最后的接应](../../docs/work-notes/2026-12-25-last-help.md)

## 读数

所有表都是十三等级的条件对照。以下命令从仓库根目录执行。固定五尺和斜格五、十尺交替整批保留。结果大小和是否翻转都不触发回退。出现严重的距离、范围或寻路冲突时按[现有量距检查](grid_policy.py)重新验证整批。

- [重查翻转](flip_slots.py)读取两套量距合计数据中严格变号的身份并集。[验算](flip_report.py)对每个开局读回每种配法，检查同一手牌在[原先抽取](opening_review.py)和[上一轮枚举](growth_report.py)时的实际结果。使用正式输入时保留原权重。区间抽取不能代替精确加权。
- [原份额](mass_check.py)按输入保存的字面值取有理数。原表将累计值四舍五入到万亿分之一，首尾固定。每个内部边界最多偏移半格。若有 N 个开局、每局三人，任意相邻两套配法的获救人次合计相差不超过 3N。因此 H 种配法仅由转为整数引起的最大偏移不超过 `3N(H−1)/(2×10¹²)` 人次。两方相减时上限相加。这项检验不覆盖原先估计采用率的偏差。用更精细的输入重算时，保留原值，不能掩盖量级更大的差异。
- [法术停用](road_omissions.py)只屏蔽本人原来能选的法术，队友可以正常接手。两组法术和组合条件见 `FOCUS`。反制另核实实际执行入口，传送要在分配愿意同行的人和安排施法者之前处理。已有卷轴与原有持有人保留。[四个条件](omission_report.py)的用量、人数使用万亿为分母。合计取相同手牌的结果，不按哪种结局最好重新分配。
- [专长比例](choice_cohorts.py)对照原输入的选择标志、身份、卷册和具体人物卡。相同观测若对应不同的选取标志则停止。每一组保留原本内部的份额，不能把缺少的选择补成零。两边都有专长和非专长分支时，将子职按本职份额再合成一次。与原值的差只能解释为这次改变比例的影响。
- [野火精魂](wildfire_bond.py)限定事先可安全完成召唤，并令它留在后方。分别核对生效、已过期、只有六轮和重新召唤。只付一次和付两次的时段相同时，第二次不会叠加效果。另试按附近死亡与实际进入触发的灼烧烈焰。[山路验收](wildfire_report.py)核对每张卡原来测到的结果。只观察触发点以及已经过期的组都须与旧记录相同。
- [接入税站](wildfire_day.py)将已支付的召唤带入集结、治疗、实际行军时长和税站首场战斗。按到站时钟扣减，施法者死亡后不重开效果。固定恢复 70 点等没有治疗掷骰的动作不另投 1d8。[整段对照](wildfire_account.py)中 `road` 在山路后人为关闭增益，`across` 延续到实际到期或本次战斗结束。后续回访按原程序观察，未假设精魂随时仍在。未给尚未接入的施法位置、额外救援和守卫行为标价。任务项 `lower`、`upper`、`versusRef12` 与净增上下界的单位是单题的十二分之一，取平均还要除以开局数。
- [扩展装备](expedition_stock.py)按实际版本核对职业训练、力量、额外攻击、战斗风格、武器数值、价格和重量。合作出版物由项目现有书目解析。发放 40 支箭时同步买两个箭袋。受测的四人先按原有办法分担公共物品。[实战](expedition_road.py)对比原用量、备足投掷武器或箭矢、启用一次具体的职业能力。[登记](expedition_report.py)只统计山路。血猎手仅在首次使用选定武器前尝试激活，火焰伤害按每次命中结算抗性。拳斗士的附赠动作要有接敌机会。没有把未接入的同类手段计作零。

## 行动之后还可能发生什么

[停点](unreached_station.py)中的 `gone` 与 `fortLoss` 记录山路失利或到站后四人都已死亡。`down` 要求仍有原队员在世，现场无人能行动、也没有尚待掷完的死亡豁免。还有活着的敌人。`withdraw` 为从山路传送脱身。已到税站再撤走算到站。分别保留只关闭特定交付可能的对照，不改变已经验收的救援。

[第一次抵达](fork_inventory.py)从原开局重放，并用完全相同的急救和死亡豁免核对旧结果。不能用前一段未支付的法术位替代到家以后剩余的法术位。[折返能力](road_landing.py)要求本人还在，清醒、未受沉默或狂暴影响，且本人已准备并有可用七环位，或者原卷轴还在原本合格的持有人手里。其他读者存在只算有交接机会。原定 0 号队员携带传讯石。没有为已留在现场的遗体自动交接。启动四人尝试还要求这四个人都能行动、明确愿意同行并在实际范围内。

[追加治疗](fork_care.py)保留原先攻，调用已有的安全区救治。没有休息或新队员。进入下一整轮才可再次使用动作。同一人的附赠动作、动作、低环位、剩余回气和圣疗逐一核对。[剩余资源](travel_triage.py)的 `full` 指四人都能行动且有人能支付，`strong` 另要求每人超过半血，`strongNative` 还须能用自己的法术位。只检查血量的落点试算没有代算临时生命、抵抗、保命或死亡豁免。

[返回山路](back_on_trail.py)复核所有满足最后一种条件的开局。在施法者下一个可用的先攻位置继续，不给投法术的人第二个主动作。始终用已走过的四个入口位置。同行者和敌人的后续行动要按实际顺序结算。原来就已脱险的巡逻民兵留在后方。传送结果按独立事件处理，可连续出意外。偏离、相似区域、落点被占及已没有原战斗可接的情况都保留未决。本次不安排第三次传送。

第一次尝试单独重写留守人员的回合循环时，部分场次的状态在队伍尚未回来之前就已改变，结果作废。改为在原程序中观察施法者的先攻位置，先验原执行的完整回执，再使用该刻的独立副本。重新接敌后按已经支付的资源继续。[验收](second_sortie.py)逐条验证选择、支付、抵达是否有原战斗可接、同一人员及后段时钟。[试算](rescue_trade.py)只纳入出发时有队员见到民兵仍在原地的路线。扣去同场替补的变化，保留偏离、未决和死亡。不得在看到结果后只选全员都能安全回来的开局。

[已备选项](aid_inventory.py)只核实这 40 条参评路线已有的普通准备和具名人物卡。不能据此排除另一次准备、先前召唤或已付过的长期效果。[坐骑试跑](steed_rescue.py)使用真实大型占地，按原队友优先和待评席优先分别分配唯一的等候区。路径搜索要求去路、回路及斜格扫过的空间都空着。骑手不在坐骑上，主人失能后才在其回合结束时检查。坐骑用撤离动作避免借机攻击，以一次附赠动作治疗，返回原位。原记录已经发生位置或范围冲突时不擅自补入治疗。发生冲突的开局单列，仍在原始分母里。

[坐骑计数](steed_account.py)中 `down` 指原来以全场失能结束的山路记录，也包括原队已经全部死亡的场次。`downBeforeDeath` 另核至少还有一名原队员在世且本次分到坐骑的情形。`ready` 表示恢复生命后能行动，`nextStart` 表示以后有回合开始前已经清醒。均不能代替目标交付。[边界试算](rescue_cutoff.py)只对原观测的未知范围加条件，不把后来才试的折返或坐骑结果强行接回去。所有输出仅供诊断。

## 复核现有结果

在带相应公开子模块的仓库根目录运行。程序不会写新榜。

```bash
export PYTHONPATH="$PWD:$PWD/tests" DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1
for module in flip_report mass_check omission_report choice_cohorts wildfire_report wildfire_account \
  expedition_report unreached_station road_landing travel_triage second_sortie rescue_trade \
  aid_inventory steed_account rescue_cutoff
do
    python -B -m "strength.adventure.$module"
done
python -B -m unittest test_adventure_flips test_adventure_road_spells test_expedition_stock \
  test_adventure_fork_timing test_adventure_rescue_window_scope
```

## 从相同人物卡重建

先按[十三级输入和开场](field-kits.md)准备 `$roles`。下面每一步都用本库已核对的前置记录，输出目录必须在同步树外。若变更前置版本，先核对并重建下游，不把两版混合。每个物理核心至多一个工作线程。下列取一个线程，按本机核数增加时上限 16。

```bash
set -eu
w=$(mktemp -d /tmp/5r-road-XXXXXXXX)
export TMPDIR="$w" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
n=1
replay_adventure_module() {
    python -B -m "strength.adventure.$1" "${@:2}"
}
replay_adventure_module flip_slots "$roles" "$w/flip" "$n"
replay_adventure_module flip_report "$w/flip" "$w/recheck"
replay_adventure_module mass_check "$roles" "$w/scale"
replay_adventure_module road_omissions "$roles" "$w/omit" "$n"
replay_adventure_module omission_report "$w/omit" "$w/spells" "$w/scale"
replay_adventure_module choice_cohorts "$roles" "$w/cohort"
replay_adventure_module wildfire_bond "$roles" "$w/bond" "$n"
replay_adventure_module wildfire_report "$w/bond" "$w/impact" "$w/cohort"
replay_adventure_module wildfire_day "$roles" "$w/day" "$n"
replay_adventure_module wildfire_account "$w/day" "$w/complete"
replay_adventure_module expedition_road "$roles" "$w/extra" "$n"
replay_adventure_module expedition_report "$roles" "$w/extra" "$w/gear"
replay_adventure_module unreached_station "$w/scope" create
replay_adventure_module fork_inventory "$roles" "$w/fork" "$n"
replay_adventure_module road_landing "$w/fork" "$w/town"
replay_adventure_module fork_care "$roles" "$w/triage" "$n"
replay_adventure_module travel_triage "$w/triage" "$w/cost" "$w/town"
replay_adventure_module back_on_trail "$roles" "$w/cost" "$w/trail" "$n"
replay_adventure_module second_sortie "$w/trail" "$w/second" "$w/cost"
replay_adventure_module rescue_trade "$w/change" create
replay_adventure_module aid_inventory "$roles" "$w/prerequisites"
replay_adventure_module steed_rescue "$roles" "$w/aid" "$n"
replay_adventure_module steed_account "$w/aid" "$w/watch"
replay_adventure_module rescue_cutoff "$w/timing" "$w/watch" create
```

本批在 NERO-FLOW 完成。用于恢复的两份运行归档存放在本机缓存 `dnd5r-adventure/20261225-rescue-window`，未上传。第一份保存山路、火场、晚宴和初次配装，第二份保存后续试算。源码、输入指纹和用于重验的证据随分支提交。
