# 从出发装备核对到第二次抵达

[按 548 席查证据](../../docs/work-notes/2026-12-26-level13.md) · [跨题及子职能力](../../docs/work-notes/2026-12-26-second-mission.md) · [第二次走山路](../../docs/work-notes/2026-12-26-second-road.md)

## 先复核已保存的记录

在根目录运行。以下命令不读取运行时缓存，也不生成正式成绩。

```bash
export PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
export PYTHONPATH="$PWD:$PWD/tests"
python -B -m unittest test_adventure_companion_routes test_adventure_two_missions test_adventure_paid_arrival test_adventure_rescue_followthrough test_adventure_second_road
python -B -m strength.road_overview
python -B -m strength.volunteer_choices
```

- [出发卡](companion_cards.py)与[实地行动](companion_patrol.py)核对最后 11 席。注意协力者的原生动作、可用身体部位、能否携物和能否借用队友库存。铳士按手中武器的装填、距离和实际攻击动作判断。施法子职把[山路动作](spellshot_patrol.py)、[到站机会](spellshot_station.py)和[进站后实际消耗](spellshot_repeats.py)分开。铳士的重复数据按八次合计保存。按单次读数时除以八。
- [全部名册](readiness_panel.py)先核对身份和原始配法份额。前三批与各自的来源指纹配对。每个身份只取预定组。读数相同的比较截止于开放下列战术之前。页面里的单项试用分开展示。
- [第二个任务](second_mission.py)只沿用同一批能复核的人物卡。两种取件安排共用分歧前的状态。[接回可用动作](restored_actions.py)只在指定人物上生效，退出时恢复原来的执行方法。[备选策略](priority_actions.py)、[移动](visible_movement.py)与[受击](incoming_attacks.py)另行核对。观察动作时必须保留当时地图生效的路径与占格规则。观察前后应能重现相同的付款和结果。
- [税站接续](action_arrival.py)把动作带入后段，留在后方的人仍然缺席。功力、灵能骰和引导神力按本人余量和确有凭据的恢复核对。[重复核算](ability_confirmation.py)按 1、2、4、8 取同一串后段记录的前几次。每个开局的整题份额不变。表中 `change12` 为山路增减人次乘重复数、再加交付增减乘九，除以 `scale` 得到试算变化。两种量距和分批、合批结果互不相加。
- [原队留守](remaining_party.py)重放到过税站的原记录。不能凭前两栏相同推定第三栏的战斗过程也相同。[逐条核实](remaining_report.py)只对已证明的人员、敌人和当时行动机会下结论。允许已撤离者主动回援时，结局为未决。若按不再回来试，`limited` 是仍未验收交付的场次。另一列 `handOpen` 保留原范围。
- [再次出发](via_fork.py)从原先抵达安全处后的治疗记录接续。传送术付费、卷轴持有人、同意、行动顺序、十尺范围和落点分别核实。先走四英里半，再按原来最后半英里的视听与行进程序处理，取消前一场的七十尺行进奖励。只有假设沿路没有再受阻拦、首次接近才开战，才进入这批税站交锋。原有三名民兵在城内，不加入战斗。[复核表](via_fork_report.py)按真实进入的组数记录 `entered`。从山路起算时，这些行进都已超过时限。按交付净增试算仍除以全部开局，不除以到站的场次。两份生还变化只涵盖实际重放的部分。

## 需要重新执行时

按[出发说明](field-kits.md)准备 `$roles`，保留当前来源版本。用全新的外部工作目录。同一台机器同时运行的计算进程总数不超过可用物理核心数，每个脚本最多十六个。下例默认串行。多个模块共享输入版本，请按顺序生成。复算表保留在工作目录，审阅后再决定是否更新项目内的凭据。

```bash
set -eu
w=$(mktemp -d /tmp/5r-continue-XXXXXXXX)
export TMPDIR="$w" PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
export PYTHONPATH="$PWD:$PWD/tests" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
n=1
python -B -m strength.adventure.companion_patrol "$roles" "$w/last" "$n"
python -B -m strength.adventure.spellshot_patrol "$roles" "$w/shot" "$n"
python -B -m strength.adventure.spellshot_station "$roles" "$w/shot" "$w/gate" "$n"
python -B -m strength.adventure.spellshot_repeats "$roles" "$w/shot" "$w/gate" "$w/again" "$n"
python -B -m strength.adventure.companion_report "$roles" "$w/last" "$w/shot" "$w/gate" "$w/cards"
python -B -m strength.adventure.spellshot_review "$w/again" "$w/cards" "$w/resources"
python -B -m strength.adventure.readiness_panel "$w/cards" "$w/roster"

python -B -m strength.adventure.second_mission "$roles" "$w/other" "$n"
python -B -m strength.adventure.restored_actions "$roles" "$w/actions" "$n"
python -B -m strength.adventure.priority_actions "$roles" "$w/priorities" "$n"
python -B -m strength.adventure.visible_movement "$roles" "$w/walk" "$n"
python -B -m strength.adventure.incoming_attacks "$roles" "$w/incoming" "$n"
python -B -m strength.adventure.shared_actions_report "$roles" "$w/other" "$w/actions" "$w/priorities" "$w/walk" "$w/incoming" "$w/second"

python -B -m strength.adventure.action_arrival "$roles" "$w/actions" "$w/later" "$n"
python -B -m strength.adventure.action_arrival_report "$w/later" "$w/arrivals"
python -B -m strength.adventure.ability_confirmation "$roles" "$w/later" "$w/confirmation" "$n"
python -B -m strength.adventure.ability_measurement "$w/confirmation" "$w/observations"
python -B -m strength.adventure.remaining_party "$roles" "$w/remain" "$n"
python -B -m strength.adventure.remaining_report "$w/remain" "$w/ending"
python -B -m strength.adventure.via_fork "$roles" "$w/secondTrip" "$n"
python -B -m strength.adventure.via_fork_report "$w/secondTrip" "$w/return"
```

后两组沿用已签收的 41 席记录。前面 11 项干预的名单、配法和执行条件各有来源。不能因为都用了同样的开局，就把不同版本的前后段接起来。

## 同一套武器换站位

[结果与判断](../../docs/work-notes/2026-12-26-approach.md)记录其余 38 对、近身射击和普通替补。先按上文准备 `$roles`、`$w` 和 `$n`。

1. [巨像的其他配法](extended_mission.py)从已定的三批装备重建 48 席。十名本职与 38 个子职按实物发放弹药。取件前后都保留装填和已用能力。[两种距离](reach_replay.py)只在轮到本人、自己看得到对手并能行动时允许在射程内停下。两次独立委托的库存不相互挪用。[配对核验](paired_loadouts.py)从已保留的三批出发记录逐场核对份额、实际选到的卡、携行和开场。没有另测巨像的角色，站位表中对应的格子留空。
2. [近身对照](point_blank.py)用同一件左轮、同种伤害和命中，先关掉 Pistolero 的近身射击，重现本职的两种走法，再开放训练。保留武器本身的装填和射程制约。掩护检查期间恢复原角色自己的能力，不能借用近身射击。表内 `trained` 是正在开枪且身边有可见威胁时，专属规则参与判断的次数。其他劣势、实际命中和最后交付另核。受击记录来自前段两处交锋，不含自毁，生还和交付延续到后段。
3. [民团的整日流程](gunner_day.py)让三类选择都进入税站，分别保留弹药、装填、已用死亡欺诈、时钟和实际入场身份。普通攻击的参照取自本职。保持开枪偏好而关闭训练的对照使用相同纸面配法的 Pistolero。区别这个固定决策试验与允许临场换招的真实选择。实际到站后才重复。两次战斗后同一条命不能领用两次资源。
4. [普通替补](rotation_reference.py)带自己的装备与补给重放前后段。[轮换比较](rotation_scoring.py)核对完整两批各 286 组三人搭档、每 13 组的职业数、开头 26 组的两两配合和四人位置轮换。每一侧交自己的完整开局，顺序可以变，不能只凭种子相同就配对。用原有的[分段汇总](repeated_scoring.py)合并各自的后续。入站时刻和余量不一致的两个队伍可以分别重放。没有进入后段的一方保留一份原结果，不额外创建重复开局。
5. [逐批报告](rotation_report.py)里，`confirmed` 和 `reference` 分别是两侧的已确认部分，`net` 是二者之差。`low` 至 `high` 是宽范围检查，允许未核到后续的路线还有机会。普通替补单独重放，任务、环境或队伍版本不合要求时不能写入正式评测。当前样本只用于研究。没有把 286 份队伍复制到旧的两个固定队伍入口。

```bash
python -B -m strength.adventure.extended_mission "$roles" "$w/bigger" "$n"
python -B -m strength.adventure.reach_replay "$roles" "$w/range" "$n"
python -B -m strength.adventure.paired_loadouts "$w/bigger" "$w/range" "$w/paired"
python -B -m strength.adventure.point_blank "$roles" "$w/close" "$n"
python -B -m strength.adventure.point_measurement "$w/close" "$w/paired" "$w/train"
python -B -m strength.adventure.gunner_day "$roles" "$w/patrol" "$n"
python -B -m strength.adventure.gunner_results "$w/patrol" "$w/gun"
python -B -m strength.adventure.rotation_reference "$roles" "$w/reserve" "$n"
python -B -m strength.adventure.rotation_report "$w/reserve" "$w/pairedReturn"
python -B -m unittest test_adventure_mission_pairing test_adventure_rotation_pairs test_repeated_scoring
```

后两份核查读取仓库内已签收的前段表，不自动把工作目录当作正式来源。若改变了前段，先比较两份原始记录、付款和程序版本，再用更新过的存档重算下游。

## 重放同卡能力和两条战士路线

[为什么会同分](../../docs/work-notes/2026-12-26-ability-review.md)按原文、装备、触发、代价和完整结果分别核对。以下命令在项目根目录运行。重新生成需要 [出发准备](field-kits.md)提到的角色输入。将 `roles` 设为对应目录，运行和测试副本放在同步目录外。`n` 至多取可用物理核数，脚本上限 16。

```bash
export PYTHONPATH="$PWD:$PWD/tests" PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
python -B -m strength.adventure.ability_review
python -B -m strength.adventure.spear_results
python -B -m unittest test_adventure_spear_pair test_adventure_ability_windows
```

```bash
w=$(mktemp -d /tmp/5r-abilities-XXXXXXXX)
export TMPDIR="$w" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
n=1
python -B -m strength.adventure.ability_trials "$roles" "$w/run1" "$n"
python -B -m strength.adventure.ability_station "$roles" "$w/run1" "$w/fort" "$n"
python -B -m strength.adventure.longsword_control "$roles" "$w/sword" "$n"
python -B -m strength.adventure.longsword_station "$roles" "$w/sword" "$w/blade" "$n"
python -B -m strength.adventure.ability_review "$w/run1" "$w/fort" "$w/sword" "$w/blade" "$w/review"
python -B -m strength.adventure.spear_trials "$roles" "$w/spears" "$n"
python -B -m strength.adventure.spear_results "$w/spears" "$w/strength"
python -B -m strength.adventure.ability_witness "$roles" > "$w/recorded.json"
```

- [公开身份与原文](ability_sources.py)核对职业、版本、子职简称、等级与原文条目。兼容旧版的引用按来源中对应的条目对照。没有把标题当动作。未试的项目仍要回到原文判断。个人私设不可放进这些表。
- [原卡](ability_trials.py)的 `off` 组与既有山路停点、巨像两种分工记录逐场对照。原队和替补都保留实际结果。[到站重放](ability_station.py)在原状态上只换税站的事件骰，固定携行、库存、入场时刻、民兵和物资。加载后续重走同一段时先核对记录，计一次。接续缺失时保留未决。
- [触发](ability_window.py)和[结果核对](ability_outcomes.py)中，`seen` 分别指进入检查的命中、攻击检定、豁免骰或将要降到零的伤害。`met` 指满足目标、时点等要求。`shared` 为已有优势，`spent` 为本回合已用或余量不够，`fired` 为实际改变了掷法、伤害或恢复量。按房间列出的次数不可相加当成开局数。一个开局内首次实用的时点可以不同。
- [分项](ability_summary.py)的 `road` 只在实际到站时重复。民兵安危按 572 个开局各三人，交付按各自重复数求平均。原队生还按每个初始队伍算，分母为 `starts × repeat`，未进税站的原队保留相同比重。`same` 和 `fast` 是另一题的两个对照。`delta` 比同卡关闭，`lowerNet` 比同队替补，两者各除以 `scale`，乘 100 得到百分点。`broadLow` 和 `broadHigh` 允许未确认交付仍有机会，用于检查后续是否仍可能改变判断。`lifeOnlyAfterUse` 按同开局的原队安危合计数改变、已确认任务分持平计。没有把它加到任务分里。
- [逐条路线](ability_paths.py)区分撤走、到站、扫清山路仍未到站及其他停点。末项没有认定死亡。`changes` 只定位交付有变化、任务和生还变化方向相反或任务改善而确认死亡也增加等开局。回到完整分母看贡献。[逐次受击](ability_witness.py)另取猫剑士在固定五尺下改变交石或任务与确认脱险反向的开局，和肌肉法师改变交石的开局。重放核对原凭据后输出两侧的山路与税站事件。数组第四项是从零起的后段编号。没有交石变化的个案取第一次。十三个解释性开局不另计入主样本。
- [敏捷路线](longsword_control.py)分别尝试用短剑和长剑触发削弱，单独核对[换武器的后果](longsword_results.py)。[力量路线](spear_pair.py)从 27 点购点、农民、四次属性值提升重建起始属性和技能，按职业与背景的金币选项及原来同级普通装备预算核对。支出 1,537 金币。出发前 151 磅，另按相同规则分配共同补给。长剑两手近战。另一手可抽矛投掷，每次扣一支，进入后段保留实际余量，负重按出发时验收。只跟踪投掷支数，未测战后回收。两边都有武器精通，实际命中后，只在对手下次攻击且尚未轮到本人时施加削弱。[两种量距对照](spear_results.py)的 `own` 与 `paired` 分别按当前路线、四种情况共同比对分组，各自覆盖全部开局，不相加。
