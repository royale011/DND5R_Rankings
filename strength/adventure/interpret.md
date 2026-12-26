# 复算巡逻队的请求与答复

[切换条件](../../docs/weight-preview/interpreter.html) · [筛选依据、实测和后续问题](../../docs/work-notes/2026-12-20-interpreter.md) · [第一批验收](../../docs/work-notes/interpreter-20261220/audit.json) · [税站附表](../../docs/work-notes/interpreter-20261220/station/audit.json)

## 先核对已提交的证据

在仓库根目录执行。保持资料子模块版本不变。四类文件各自保留原作用途。角色卡确定入场选择，回放决定行动和后续结果，验收表确定程序和输入版本，对照页展示已运行的条件。这里没有写入正式评分的步骤。

```bash
export PYTHONPATH="$PWD:$PWD/tests" PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
python -B -m unittest test_interpret test_lifeline test_relief test_adventure_grid
python -B -m strength.interpreter_view
python -B -m strength.lifeline_view
python -B tools/build_review_skill_bundles.py --check
```

## 重放

先按[山路上一轮](lifeline.md#从角色卡重新开始)准备八份 `run` 输入、生命骰清单 `$w/health`、`$t/fresh`、`$t/requests` 和 `workers`。本次全名册仍用 762713、762721，新开场仍用 938347、938359。每批 286 种三人搭档，每队四人。全名册和新开场不能互代。只用物理核心，最多 16 个。可重建的批次全部写到同步目录之外。下列命令沿用上面的环境变量。

```bash
set -eu
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NODE_OPTIONS=--v8-pool-size=1 UV_THREADPOOL_SIZE=1
o=$(mktemp -d /tmp/5r-interpret.XXXXXXXX)
ln -s "$t/fresh" "$o/fresh"
ln -s "$t/requests" "$o/patrol"
args=( "${run[@]}" "$w/health" )
python -B -m strength.adventure.interpret_cards "${run[0]}" "$o/cards" "$workers"
python -B -m strength.adventure.interpret_trials "${args[@]}" "$o/fresh" "$o/price" "$workers"
python -B -m strength.adventure.interpret_order "${args[@]}" "$o/price" "$o/order" "$workers"
python -B -m strength.adventure.interpret_languages "${args[@]}" "$o/price" "$o/language" "$workers"
python -B -m strength.adventure.interpret_bank "${args[@]}" "$o/bank" "$workers"
python -B -m strength.adventure.interpret_options "${args[@]}" "$o/cards" "$o/bank" "$o/tools" "$workers"
python -B -m strength.adventure.interpret_banner "${args[@]}" "$o/bank" "$o/recovery" "$workers"
python -B -m strength.adventure.interpret_report "${args[@]}" "$o" "$o/main"
ref=docs/work-notes/interpreter-20261220
diff -qr -x station "$o/main" "$ref"
python -B -m strength.adventure.patrol_fates "${args[@]}" "$o/bank" "$o/fates" "$workers"
python -B -m strength.adventure.patrol_fates report "$o/fates" "$o/bank" "$o/status1"
python -B -m strength.adventure.patrol_sight pilot "${args[@]}" "$o/bank" "$o/nor" "$workers"
python -B -m strength.adventure.patrol_sight whole "${args[@]}" "$o/bank" "$o/fort" "$workers"
python -B -m strength.adventure.patrol_review "${args[@]}" "$o" "$o/station"
diff -qr -x call -x look -x return "$o/station" "$ref/station"
python -B -m strength.adventure.patrol_call "${args[@]}" "$o/fort" "$o/call"
python -B -m strength.adventure.patrol_window "${args[@]}" "$o/nor" "$o/look-data" "$workers"
python -B -m strength.adventure.patrol_window report "$o/look-data" "$o/look"
python -B -m strength.adventure.patrol_return "${args[@]}" "$o/look-data" "$o/return"
for x in call look return; do diff -qr "$o/$x" "$ref/station/$x"; done
```

第一次复算时，先核对[来源](interpret_sources.json)、旧批次和汇总。只有明确接受一批新条件，才一起更新程序、已签收的表、入口与对照页。页面生成命令为 `python -B -m strength.interpreter_view --output docs/weight-preview/interpreter.html`。页面从已有首页取显示名，决策不读取榜单成绩。

## 看一场发生了什么

- 先在[上一轮开场](../../docs/work-notes/lifeline-20261220/openings.csv.gz)查种子和队员。参评位置从 0 到 3，巡逻队按 Yaris、Tilda、Ezkaar 排列。结果中的人数掩码按各自名单从低位起读。角色名和 `variant` 一起定位构筑。
- [转达](interpret_fight.py)只在已经发出集结信号后开始。每轮按个人时序处理。老兵在自己的回合表明能翻译，只有听见的人能据此选择。受托者必须真的能把话传给目标。事先认识译者的条件跳过自荐。短句不额外扣主动作，完整说明扣一次，老兵亲自劝说则用自己的魅力。老兵不能替同伴同意。主动劝说和原话转达互斥。
- [核对](interpret_checks.py)从每次发话者、能听懂的对象、距离、遮挡、检定、本人回应及实际施法者的见闻还原。原话转达按原发言者的动作固定骰子，交到对方以前不能使用结果，未送达不计检定成功。每次询问必须有实际支付。先前已决定一起走的原队按原约定执行。没有再叠加预备传送。
- `path.csv.gz` 记录发出信号后的回放。`2.4` 指第二轮先攻表位置 4，位置从 0 起算，非小数秒。空格表示没有记录到该步骤。即时答复旧对照不要求本人另等回合。`answer` 表示本人给出可见答复，`nod` 表示同意，`seenByCaster` 还要求最终确有山路传送者并亲自确认。没有形成信号的开场仍在各合计表内。
- `languages.csv` 和 `cross.csv` 看全分母与同场得失。`common` 只确认通用语，`either` 两名老兵能转达，`direct` 四名队员均可直接沟通。`directFirst`、`relayFirst` 改变[优先询问对象](interpret_order.py)。`near` 系列只把交谈半径减为三十尺，集结手势和可见答复仍按六十尺。`loss.csv.gz` 只用于解释相对通用语条件少救人的场次。
- [建卡语言](interpret_languages.py)和[分配](interpret_mix.py)把十六种选择全部保留。数字掩码的低位到高位依次是参评席、搭档一、搭档二、搭档三，与先攻和落脚格无关。`assignments.csv.gz` 为逐项结果，`random.csv` 为精确加权的期望数。个人选过的同一门语言重掷，队友可重复。只考察懂精灵语的队员亲自交涉，未另加冒险者替队友口译。
- [起始资料](interpret_cards.py)逐一核对 4,366 份来源。不同配法的数量不代表选取概率。未记录语言不能按没有语言理解。`availability.csv.gz` 区分当前、免费、仪式和备选。名单、职业表、法术书、施法条件与实际支付各自核实。
- [全名册](interpret_bank.py)的 `roster.csv.gz` 只改战士对已直接传达且失败的请求是否追加战术思维。不能把仍待转达的原话提前视为已知失败。保留本人、队友和替补的资源变化。相同起始输入才可复用，六个开场对照不复用的结果。`overlap.csv.gz` 只追踪旧组内相同的结果序列，保留字段见验收表。行动或生命值有差异时，观察终点仍可能相同。
- [职业手段](interpret_options.py)和[旗将](interpret_banner.py)分开运行。`tools.csv` 的 `ordinary` 保留战术思维，`language` 为参评席和普通替补本就懂，`tool` 在先尝试常规交涉后按需要启用，`urgent` 允许优先启动。旗将额外语言只算预先选对的条件，知识领域能直接心灵感应。魂刃第一次启动仍需有灵能骰。巧言术一组要求法材或法器可用。`unusedSetup` 指付费后没有用这条直接沟通路径作出请求。`healing.csv.gz` 核对群体恢复的附赠动作、回气、恢复生命和后续结算。该组只在山路启用一次，未加入税站休息后第二次使用、额外反应攻击或位移。
- `batches.csv.gz` 保留分批读数。`opposite.csv.gz` 比较同一指标切换条件后，本队均值变化与相对普通替补的净增变化是否相反。`both` 要求两批各自同向复现。死亡与未决按人数变化记。不同表共用开场，比较条数不等于独立试验数。历史累计取最后一个 `station/look/history.csv`。
- [停止时的状态](patrol_fates.py)只追查十三本职、命流武者和替补。对照的是全名册开场，不是新开场。`station-offsite` 表示现场已无人能继续，并不保证所有人都撤离了。仍要逐个读确认安全、死亡和未决。
- [税站视线](patrol_sight.py)和[税站复算](patrol_review.py)对全名册中真正进入税站的路线另算。原队与替补保留全部开场。比较条件见[工作笔记](../../docs/work-notes/2026-12-20-interpreter.md)。各表的 `old` 只作旧结果复核。`contact.csv.gz` 记第一次判据不同的场面，一场中后来还可能有其他变化。未把这个对照套回其他各项试验。
- [守军求援](patrol_call.py)先看三个开场里受到影响的 49 条记录。[整批复验](patrol_window.py)对所有进入税站的十三本职、命流武者及替补重放，保留未到场者的原结果。守军能看到伤员且在他们自己的回合仍有行动能力才可喊话。提前求援只要求门破且守军看见威胁。听到的条件为已进主厅、清醒、到门外参照点有视线且不超过六十尺。三十尺和明确告知位置仅用于三个开场的试验。自行换位每人至多一次，要求能看见破口，有移动和可用治疗，附近没有优先待救的伤员，不跨越可见敌人的攻击范围离开。以门内十二个示意格的可见数选相邻格，走动仍会触发实际反应。
- [撤回时的资源](patrol_return.py)逐一核对已传送者。只对实际返程且能行动的读卷人或施法者登记机会。即使还有下一次传送的支付条件，也不代表能准确抵达、赶上交战或完成交付。返程后从原驻军记录复核 Nor 的状态，避开落地救治时替换的临时房间。

固定斜格五尺和交替五、十尺都要能在同一套几何条件下自洽。固定五尺内部若有可重复的重大距离、范围或量距矛盾，整批隔离，采用核验通过的交替量距。交替量距也有问题时停止发布。两个条件共用的地图或执行错误要另行修正并复算。不能按哪一种结果得分较高来切换。
