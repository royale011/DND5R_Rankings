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
- [再次出发](via_fork.py)从原先抵达安全处后的治疗记录接续。传送术付费、卷轴持有人、同意、行动顺序、十尺范围和落点分别核实。先走四英里半，再按原来最后半英里的视听与行进程序处理，取消前一场的七十尺行进奖励。只有假设沿路没有再受阻拦、首次接近才开战，才进入这批税站交锋。原有三名民兵在城内，不加入战斗。[复核表](fork_measurement.py)按真实进入的组数记录 `entered`。从山路起算时，这些行进都已超过时限。按交付净增试算仍除以全部开局，不除以到站的场次。两份生还变化只涵盖实际重放的部分。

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
python -B -m strength.adventure.fork_measurement "$w/secondTrip" "$w/return"
```

后两组沿用已签收的 41 席记录。前面 11 项干预的名单、配法和执行条件各有来源。不能因为都用了同样的开局，就把不同版本的前后段接起来。
