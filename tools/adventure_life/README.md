# 生命领域的组队、支付和任务接续

这是隔离的复核程序。它能检查能否取得和支付，能推进到一部分实际交付，不能凭此生成新版强度分。读[本轮范围和复核结果](../../docs/work-notes/2026-12-30-life-first.md)。保留原始来源、每个分支的身份、前后余额和同一批同伴。没有将重放次数算成样本量。

## 输入与运行

使用项目 Python 3.12 和 Node 26。下列顺序从仓库根运行。只向同步目录外的全新工作区写入大文件。需本机提供下列三个经核对的依赖，缺少时先按各自原程序重建，不能用空文件代替。

- `ACCOUNT` 指向签收的 `v2.41.4-strength-1d3c266b34a63cca` 的公开资源索引目录。原文按该版读取。
- `LIFE_V3` 指向[三级同条件组队](../adventure_increment/door_jobs.py)当时生成的 `all.json`。检查摘要及每个独立开局的队友、席位和配法。
- `MTH` 是[官道与井口运行包](../../strength/adventure/mouth.md)中 `929139e5…` 的已验收目录。只沿用指纹相符的格图、骰流、目标与道路规则，不直接继承四个固定职业、旧装备或他们的进度。

先按现有项目保护程序确认目标卷、整机可用量、进程限制、亲和性、物理核组、温度与占用锁。命令表示被监控的负载。不要在同步目录里创建临时库。Linux 下 `LIFE_CPUS` 是监控程序允许的物理核心列表，用逗号分隔。单进程准备步骤只用一个物理核心。运行时不要启用 Python 的 `-O`。

```bash
set -eu
export W="$PWD" PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1
export LKEY='Cleric/Life Domain/XPHB' DND5R_SOURCE_ONLY_ROSTER=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 UV_THREADPOOL_SIZE=1
export NODE_OPTIONS=--v8-pool-size=1
: "${ACCOUNT:?}" "${MTH:?}" "${LIFE_V3:?}" "${LIFE_CPUS:?}"
export LC="$(mktemp -d)"
export TMPDIR="$LC"
here="$W/tools/adventure_life"
for stage in roster rights edition join_grants schedule companions bind checkseats march
do
  python -B "$here/$stage.py"
done
node "$here/grants.mjs"
node "$here/grants_item.mjs"
node "$here/divine.mjs"
python -B "$here/divine_history.py"
python -B "$here/replay.py" "$LIFE_CPUS"
python -B "$here/negative.py"
```

## 可以核对什么

1. `roster.py` 逐份查卡、容量、常备和缺口。原投影指纹保留生成时的键顺序，外部清单用规范序列化。两种摘要不能互换。`rights.py` 验证专长投入。`join_grants.py` 只补有依据的法术和准入。材料、机会、效果仍由现场处理。
2. `schedule.py` 只登记同书、准备窗口 0、库存 0 的起点。`companions.py` 查 13 个本职。每个同伴各按原份额与逐席骰序选择。主角必须遍历全部本级代表份额。一级、二级按牧师本职执行，没有提前取得生命领域。实际接续不重抽。
3. `bind.py` 和 `verify_lineup.mjs` 核对各级角色和普通替补，依输入逐张检查出场。20 级无历史的全新出发只用于授权检查，不能传到战役。`divine.mjs` 检查已有冷却、付款、共用次数、长短休和非法重放。`divine_history.py` 保留旧份额与分支，区分已确认使用与未知状态。
4. `march.py` 按本人初始装备生成 1A。保留旧题中已约定的三种施法职业戏法。诗人、术士取印本建议。奇械师与德鲁伊为已有技能选项保留神导术，余下名额各带一个伤害戏法。普通替补用项目核过的装备包和 d8 生命骰。法师护甲实际支付。圣徽不代替钻石。
5. `replay.py` 逐个开局运行官道、接续和交付。四人同场。两种量距、两个怪物版本、两个参评身份共用每个开局。只在分队交车和全队先交车的分支将行动接到 [AdventureSession](../../strength/adventure/session.mjs) 的货物验收，按货物所有权、地点、实际接收和时间验收。未验收支路不能按失败填入。每个续跑必须匹配此前的完整记录。输出 `road.json` 和 `receipt-1a.csv`。用新目录独立复核时分别比较这两份结果。
6. 运行覆盖有明确边界。当前只核实已接通的武器、施法、伤害、急救、俘虏、追踪、资源和分工。未完整接通其余战术、武器精通、其他敌人及接续的所有恢复机会。临时程序不能用来声称职业只有这些做法。被劫后缺少物品归属时，不把装备和法术书凭空补回。
7. 继续到官道后续时，`trail.mjs` 读取同一批次的照料、出发和交付记录，核对本人装备、照明、货款、休息和行军。只有实际到达才由 `approach.mjs` 核查过溪、观察和探路时的可选应援。首次交锋用 `contact.mjs` 延续本人及原队的状态，`check_contact.py` 从另一侧核先攻、每一步斜格价、占格、支付、治疗和本轮结果。`contact.json` 与 `contact-inputs.json.gz` 分别为汇总与逐项凭据指纹。首轮结束不能替代最终任务结果。
8. `negative.py` 在内存中复制两条实际交战记录，核查错误付款、错误环位、跨人施法、错误来源、超额移动、错误治疗量和反应时点。故障样本不写入任何回执。

## 二十级干预与接应

先按上文核对人物。一个工作目录只放一版程序的输出。以下步骤按上文同一用户、资源限制、目录和物理核执行，机器繁忙或温度超限时由外层守护暂停。不要把环境变量指向发布库的写入目录。大批量运行需要使用现有的[资源保护入口](../adventure_increment/guard.py)或同等的本机保护。

1. `history_forms.py` 按逐级表与既有历史验证六套实质配法。旧就绪字段只用来对照旧表，不是行动频率。只有同一段内确定没有长休，才可以让所有正的剩余长休数共用当段的动作选择。接下来的恢复仍须按个人实际余数。设 `PHASE=$LC/history-first`，新建空目录，运行 `python -B "$here/history_forms.py"`、`node "$here/history_funds.mjs"` 和 `node "$here/check_decision.mjs"`。
2. 4D 的第 7 室用 `python -B "$here/riddle_run.py" riddle-main` 和 `python -B "$here/riddle_check.py" riddle-main`。先看是否已知、是否有契主能答，再看能否支付。明确与含糊答复是互斥的外部条件。核验时只认实际开启和逐人穿越。已经拒绝的错误拼写文件不需要重建。
3. 在 `$PHASE` 先建空的 `guarded` 子目录。王座运行 `python -B "$here/crown_replay.py" guarded 0 572` 和 `python -B "$here/crown_check.py" guarded`。原始引擎版本和角色表都由 [crown.py](../adventure_exact/crown.py) 给出。它保留最初任务的原始控制组。另一个对照只改变反制后的用招，见下文。
4. 重建 4E 的原始场景，三种伤员应对方式和接续条件。表中 Bard 是固定席位的旧编号。实际身份、施法与付款按每次真正创建的人物。普通替补没有牧师或诗人的授权。此处使用同一套法师、圣武士、游荡者队友和原先的 144 个开局，只适用于固定队对照。

```bash
python -B "$here/bell_source.py"
python -B "$here/bell_stage.py" check-e report-only
python -B "$here/bell_stage.py" check-f
python -B "$here/history_controls.py" check-d
python -B "$here/after_balcony.py" check-g
python -B "$here/contact_owner.py" check-h
python -B "$here/bell_decision.py" check-i
mkdir "$PHASE/check-d/throne/terminal"
node "$PHASE/check-d/throne/king.mjs" terminal 0 572
mv "$PHASE/check-d/throne/terminal" "$PHASE/terminal"
python -B "$here/crown_check.py" terminal
for pair in chapter-proof/check-d chapter-react/check-e chapter-window/check-f chapter-care/check-g chapter-self/check-h chapter-plan/check-i
do
  sample="${pair%/*}"
  program="${pair#*/}"
  python -B "$here/bell_batch.py" "$sample" "$program" updated chapter release 0 144
  python -B "$here/bell_check.py" "$sample" "$program" chapter 144
done
python -B "$here/history_verify.py"
python -B "$here/episode_pairs.py"
python -B "$here/bell_compare.py"
python -B "$here/bell_evidence.py"
python -B "$here/episode_preference.py"
node "$here/ritual_tail.mjs"
python -B "$here/bell_controls.py" check-e chapter-react
python -B "$here/bell_controls.py" check-f chapter-window
python -B "$here/bell_controls.py" check-h chapter-self
python -B "$here/bell_controls.py" check-i chapter-plan
```

- `check-d` 延续原来反复尝试的处理。`check-e` 只凭亲眼看见疗效或清醒伤者的报告恢复判断。`check-f` 也允许倒地者已经过了自己下一回合时，旁人再考虑一次救人。三个条件都要实际支付。在新机会出现之前，连续查询不会重新开放同一动作。`control-patches.json` 只恢复两份旧程序的已知差异，应用前后都检查源码摘要，不能用来改正式程序。
- `check-g` 允许阳台战后由同伴接手，按伤势决定如何安排既有的短休机会。`check-h` 另核接触者同时付费。没有拆除的半位面不算通过。亲手付款时能否自己或带人继续行动还要单独核实。
- `check-i` 保留同样的合法选项。法师开场就打算用预警术时，依据之前亲见的伤害、伤员状态、敌方额外攻击和同伴接手窗口决定是否先动用九环位。角色提出的优先顺序仍要通过合法性与实际付款核验。`episode_preference.py` 核对第一次执行差异有没有提前读入后续行动。
- `bell_controls.py` 只在确定已到达并已消耗唯一钟琴次数时，更换传奇抗性裁定。保持原来实际观察到的豁免，不推断改用其他压力打法的效果。先在逐次距离计算中对照两种斜格成本，再重跑存在不同读数的整个开局及两组不变开局。任何实质几何冲突需要先隔离整批，复验后按约定统一切换。不能从有利结果反选量距。
- `bell_batch.py` 的首尾是开局下标，含首不含尾。一次完整读回要覆盖 0 到 143，包括未进入内室者。崩溃后只接收已验身份、来源、种子和 25 份人物状态的完整记录，暂存半包要隔离后重试。开局数、配法份额和真实行动不因恢复而增加。

### 开局与使用记录

用 [intervention_opening.py](intervention_opening.py) 将上一次有凭据的使用、实际完成的长休和开局分开。直接余额 `known` 与上次消费记录 `history` 只能给一种。前者已经扣过此前的长休，后者的 `rests` 从消费后算到当前交接。新增的 `elapsed` 只数交接后完成的长休。有真实余额或明确跨级交接时，以它们为准。

- 独立模组全新开场才用 `independent=True`。已知刚从十九级升到二十级用 `first_twenty=True`，上一段至多剩一次普通干预的长休。单独给一条相同人物卡不构成新开场。
- 上次明确用过祈愿、后来没再使用、只缺两个骰面时，`uses="grand"`、`usedAt=20`、`proof="only-faces-missing"`、`noLaterUse=True` 并提供 `key` 和实际长休数。保留原 16 个等可能分支。向后推进只递减各自的 `left`。已知骰面时直接给 `faces`。普通干预使用后还须长休一次。可用资格由 `options` 读取，试拟和没有出手都不消耗，提交时才 `spend`。
- 缺二十级中途使用史时，保留各个可能的余数，分别算就绪与冷却。只在下次长休前的匹配结算上调用 `sensitivity` 取六四对照。它不产生分支概率。两位牧师不能共用使用史。未演算的后续不能假定 40% 会同时恢复。
- 从仓库根运行 `python -B "$here/intervention_compare.py" "$PHASE/opening-history.json"`。输出路径需要未占用。它只读已核对的三题条件结果，用分数计算本职和领域、各批次及合并值。按 [版本与条件表](../../docs/work-notes/life-20261230/opening-entries.json) 与 [核验](../../tests/test_adventure_life_opening.py) 检查，不能据此改写旧榜。

## 一级路口的另一种分工

先保留原先四人官道、分队及洞口的实走回执。用 `python -B "$here/fork_replay.py" near-travel` 从路口重新起算，`python -B "$here/fork_pairs.py"` 按同一批人核对到洞口首轮。分支只读取角色当前可用的治疗来源。真正到达后再查伤员位置、出手顺序、移动、视线、付款与生效。已选择先探路仍然可能交货，不判定送货失败。

## 一级岗哨、再会合和一次折返

继续使用上节生成的两套前段。默认的 `shots-2` 已按当前开始回合的时点清除护盾。若要复核修正前的 34 份旧记录，可在隔离副本用提交 `c69c47b5` 的程序先生成两套旧首轮。修正后独算的首轮和自身比较应无差异。后续只能接修正后的 `expiry`。旧首轮绝不作为修正后的人员状态载入。

以下每一行都是一次受保护运行的命令。继承前述环境变量，从同一仓库根调用。保留完整的 572 个开局、两种分工、两套格距和两版敌人。每次重建都需要全新的外部目录。中断时保留旧目录作诊断，缺项不得跳过。每个 `*-report.json` 只记录对应节点，不产生整日签收。

```bash
export WATCH_WORK="$LC/watch-results"
python -B "$here/watch_run.py" expiry contact 0 572
python -B "$here/watch_check.py"
python -B "$here/watch_run.py" travel after_post 0 572
python -B "$here/post_verify.py" travel
python -B "$here/watch_run.py" return-one meet_at_fork 0 572
python -B "$here/meet_check.py" return-one
python -B "$here/watch_run.py" revisit reenter 0 572
python -B "$here/again_check.py" revisit
python -B "$here/watch_run.py" symmetric revisit_all 0 572
python -B "$here/equal_check.py" symmetric
python -B "$here/watch_negative.py"
```

`ranged` 沿用坚持远程接应的分工，`close` 也允许先按近行计划分工。重放前段逐个检查原始凭据，守卫使用原来在场者的状态。回头报信的守卫去和回分别付时。另一次访问有自己的骰序，已掌握的位置和发生过的代价继续有效。到过现场却无法确认后续的记录保持自己的状态，不能改成重新开局。

主体、本职和替补在一级没有第三条领域轨迹。交货台账和接应实况分开。名单、射角、武器、移动、护盾、按回合支付、出图位置、长休轮值、物品归属、再出发条件以及同一台账的拒绝例均按真实场次检查。适用范围和不能从中推出的结论见[本轮笔记](../../docs/work-notes/2026-12-30-life-first.md)。

## 西路岩架和照明

沿用签收后的两种分工、真实抵达与会合。新建外部目录，按上文的进程保护要求逐条执行。每次只改变一个可见条件。先生成不休整及有理由停留休整的完整入口，再独立从路口验证资源到位后接战。四个交锋条件共用原始开局，不能按四批相加。

```bash
export RIDGE="$LC/west-results"
mkdir "$RIDGE"
export WEST_LIGHT=restore
WEST_PAUSE=none python -B "$here/west_run.py" first west_arrival 0 572
WEST_PAUSE=actual python -B "$here/west_run.py" rested west_arrival 0 572
WEST_PAUSE=none python -B "$here/west_run.py" torches-first western_crossing 0 572
WEST_PAUSE=actual python -B "$here/west_run.py" torches-rested western_crossing 0 572
WEST_LIGHT=hold WEST_PAUSE=none python -B "$here/west_run.py" held-first western_crossing 0 572
WEST_LIGHT=hold WEST_PAUSE=actual python -B "$here/west_run.py" held-rested western_crossing 0 572
python -B "$here/west_check.py"
python -B "$here/west_geometry.py"
python -B "$here/lamp_check.py"
python -B "$here/west_negative.py"
```

- `west_check.py` 核对来源、两批分母、伤后整备、实际照明、骰序、顺序、支付和同行状态。`west_geometry.py` 从实际轨迹重建位置、受波及者、移动和施救距离。只在固定五尺有实质几何矛盾且另一套完整覆盖并通过时，整批退回交替量距。不能靠切换量距跳过记录错误。
- `hold` 保留火源交接、放下和落水，只关掉失去照明后的重新点亮。`restore` 允许实际接手。两者始终检查点火者的资源、持灯者的手、物件位置和战斗时钟。西侧队列只表示已通过岩架，不提供人质位置、照亮整间囚室或带人回到村里的证明。
- `lamp_check.py` 可从独立目录 `WEST_COMPARISON` 读同版 `held-*` 记录。复核过往错误时，才通过 `WEST_REJECTED` 读旧照明试算，追加 `earlierUpper`、`formerBow` 两项诊断。通常复算不需要这两列。`toss_check.py` 仅对已经隔离的旧副本使用，分别比较 `immediate` 与 `no-stop`、`protected` 与 `stopover`。不重建旧错误，不用这四份记录作为后续行动的输入。
- `west_negative.py` 在下标 85 的完整回执副本上检查缺少付款、错人、漏判暴露、共享随机地址等二十个错误。证据的边界见[本轮工作笔记](../../docs/work-notes/2026-12-30-life-first.md)。

## 从岩架撤回，再按实际状态重返

继续使用原 `RIDGE` 和同一套出发记录。从仓库根运行，按以上相同的保护条件依次执行。第一次通过者不另作一次重返。只有确实带到遮蔽处并且醒来的四名原队员可以用下一段。即使选择同一条路，也要继承上一回已经发生的落石、守军的伤势、蛇、水池、人物状态、法术位和所持物品。未能带齐人员的其他路线保留后续。

```bash
export WEST_LIGHT=restore
for stage in first rested
do
    if [ "$stage" = first ]; then export WEST_PAUSE=none; else export WEST_PAUSE=actual; fi
    WEST_PICKUP=off python -B "$here/west_run.py" "carry-$stage" west_cover 0 572
    WEST_PICKUP=on python -B "$here/west_run.py" "move-$stage" west_cover 0 572
    WEST_TEND=none WEST_POOL=off python -B "$here/west_run.py" "retain-$stage" west_again 0 572
    WEST_TEND=before WEST_POOL=off python -B "$here/west_run.py" "heal-$stage" west_again 0 572
    WEST_TEND=individual WEST_POOL=off python -B "$here/west_run.py" "individual-$stage" west_again 0 572
    WEST_TEND=individual WEST_POOL=on python -B "$here/west_run.py" "shared-$stage" west_again 0 572
done
python -B "$here/west_care_check.py"
python -B "$here/west_care_negative.py"
```

`WEST_PICKUP` 只管撤回时捡起掉落的实物。后续一律读取 `move-*`。只允许在同一地点的照明交接，重返前有证据需要时才允许另一位队员提供燃料和火绒盒。没有补发装备。`west_care_check.py` 先检查原有分母和分组证明，再分开核对三种照护选择、共享物资和已经完成的交易。参数错误、缺席、时钟或身份不符都应中止。`shelter-pooled.json` 是本段总表，可按 [测试](../../tests/test_adventure_life_shelter.py) 把三个公开文件合回并校验摘要。新条件尚未成为正式排名输入。

## 同一版本重建一级的范围效果

上文为早先各步的条件记录。当前分支从官道开始，使用 [范围交点](acid.mjs) 和单一伤害池。旧回执不可直接送入后续。重放顺序仍按本页各节。用新的外部 `LC`，从 `replay.py` 开始到 `shared-first` 以及 `shared-rested` 都要跑，不能只换新程序重做最后一场。对照旧差异时可另设只读的 `BEFORE_AREA`，指向早期 `6c7ab706` 官道批次的工作区。不设仍可复核当前开局，旧差异字段留空。

```bash
python -B "$here/acid_check.py"
python -B "$here/area_negative.py"
python -B "$here/area_legs.py"
python -B "$here/area_slope.py"
python -B "$here/area_release.py"
```

四张格子从同层格线交点展开。法术的射程从施法者量到交点，范围另算。为避免伤及自己人和俘虏，先找安全交点，再按能影响的目标数、原本优先的目标、距离决定。并列时的几何次序只在已有条件相同后使用。射程内的各目标分别豁免，一次施法只掷一份共同伤害。记录是谁施法、谁接受豁免、谁受伤，同行不同身份不能互借资源。同一卷首控制组要用同一批初始身份和种子。历史材料的保留路径见[工作笔记](../../docs/work-notes/2026-12-30-life-first.md)。

`area_release.py` 只向未占用的外部 `area-public` 写出对应统计和指纹。任一量距出现几何冲突，先看全套位置复核。两边共享的错误须两边重建，旧成绩不移用。当前读回器只接收已验证的默认量距。需要真的切换时会中止写出，按[整批选择](../../strength/adventure/grid.md)处理后再单列切换依据。

## H6 囚室，照明、接战、交涉与伤员

沿用 `RIDGE` 中重新核过的 `shared-rested`。还原原队、已用物品、照明、先攻、人数、伏击逃兵和警报。按照上文的保护和温度限制单独运行下列命令。以下试算没有给出带回希尔达的结果。

```bash
export WEST_LIGHT=restore WEST_PAUSE=actual WEST_TEND=individual WEST_POOL=on
python -B "$here/west_run.py" den-ready den_entry 0 572
H6_POLICY=center python -B "$here/west_run.py" den-ledge den_clash 0 572
H6_POLICY=corners python -B "$here/west_run.py" den-view den_clash 0 572
H6_POLICY=request python -B "$here/west_run.py" den-talk den_clash 0 572
python -B "$here/den_check.py"
H6_POLICY=corners python -B "$here/west_run.py" den-rescue den_aid 0 572
H6_POLICY=request python -B "$here/west_run.py" den-rescue-talk den_aid 0 572
python -B "$here/den_care_check.py"
python -B "$here/den_negative.py"
H6_POLICY=corners python -B "$here/west_run.py" terms-after den_terms 0 572
H6_POLICY=request python -B "$here/west_run.py" terms-early den_terms 0 572
python -B "$here/den_terms_check.py"
```

- `center` 仅作先前格心视线条件的对照，仍要真实移动人质。另两种使用角点射线和当时的掩护。让敌人先提出条件与队员主动请求对话覆盖同一批人。主动请求只允许一名看见人质或确实收到目击者提醒的在场成员尝试。一次尝试用掉动作，军官回应前仍须接着行动。愿意先听一下也没有交出人质。
- `den-ledger.json` 记录到真实回应。`halt-aid.json` 只接停手时还有机会救人的人，时钟和人物资源连续。死亡或未处理结果不等同获救。`den-terms.json` 展示同一团队无需长时等待就能行动、进一步等待苏醒、获准额外休息各自的条件。赠送治疗药水是另一个裁定的局部数值对照，实走库存没有接受这瓶药。
- 公开统计只含计数、版本与核验摘要。保留每个条件下相同的出发分母，不能把不同条件的成功路线合在一起。

## 从囚室接到村口

接上面的临时工作区，沿用同一批输入、原始编号、计时、人物和物品。每个运行目录必须新建。启动仍通过项目的物理核心、温控和内存保护。以下为保护程序内的命令，依次执行。中间分支未证明可继续时只记录至实际停点。

```bash
export WEST_LIGHT=restore WEST_PAUSE=actual WEST_TEND=individual WEST_POOL=on
export H6_POLICY=corners POOL_CONTROL=standard POOL_WAIT=off
python -B "$here/west_run.py" leave-den den_supply 0 572
H6_POLICY=request python -B "$here/west_run.py" leave-negotiation den_supply 0 572
python -B "$here/den_supply_check.py"
python -B "$here/den_rations.py"
python -B "$here/west_run.py" pools-standard den_pools 0 572
H6_POLICY=request python -B "$here/west_run.py" pools-talk den_pools 0 572
python -B "$here/den_pools_check.py"
POOL_CONTROL=far python -B "$here/west_run.py" pools-far den_pools 0 572
POOL_CONTROL=late python -B "$here/west_run.py" pools-late den_pools 0 572
python -B "$here/den_pools_check.py" --contrast
python -B "$here/west_run.py" stairSecure den_stairs 0 572
python -B "$here/den_stair_check.py" stairSecure pools-standard no
POOL_WAIT=on python -B "$here/west_run.py" stairWatch den_stairs 0 572
python -B "$here/den_stair_check.py" stairWatch pools-standard yes
H6_POLICY=request python -B "$here/west_run.py" stairTalk den_stairs 0 572
python -B "$here/den_stair_check.py" stairTalk pools-talk no
POOL_CONTROL=far python -B "$here/west_run.py" stairFar den_stairs 0 572
python -B "$here/den_stair_check.py" stairFar pools-far no
POOL_CONTROL=late POOL_WAIT=on python -B "$here/west_run.py" stairLater den_stairs 328 329
python -B "$here/den_stair_check.py" stairLater pools-late yes 328 329
RETURN_SOURCE=stairSecure python -B "$here/west_run.py" escortDirect den_escort 0 572
RETURN_SOURCE=stairWatch POOL_WAIT=on python -B "$here/west_run.py" escortWatch den_escort 0 572
RETURN_SOURCE=stairTalk H6_POLICY=request python -B "$here/west_run.py" escortTalk den_escort 0 572
RETURN_SOURCE=stairFar POOL_CONTROL=far python -B "$here/west_run.py" escortFar den_escort 0 572
python -B "$here/den_delivery.py" escortDirect stairSecure
python -B "$here/den_delivery.py" escortWatch stairWatch
python -B "$here/den_delivery.py" escortTalk stairTalk
python -B "$here/den_delivery.py" escortFar stairFar
python -B "$here/den_return_negative.py"
```

- `ranged` 和 `close` 从路口分工开始区分，两者均沿用 572 个开局。两批的所有组合逐一保留。每一个阶段的 SHA-256 都要能和先前结果对应，分组前先完成两套量距的回查。若固定五尺出现重大几何冲突，整组隔离，使用已经核实的交替量距。两者都有问题或交替未验收时先纠正，再重算。
- `pools-standard` 保留原始分工，`pools-talk` 接另一套囚室回应。`far` 只换将要送信的地精，沿用这名地精的身份。`late` 等实际攻击，单独重放下标 328 以检查敌方消息没有送到的情形。没有把这一个开局拼入其他组。允许安全守望的条件恢复稳定伤员，不跳过时钟，额外休息另付。
- `den_delivery.py` 从原始控制权重和人物的对应关系验玩家装备、所取物、治疗、交涉、离开洞穴、守夜、到村和伤亡。以玉蛙支付的路线才查到原终点。还价概率的对照只检查这一笔能否成交。沿用之前箱内零散物品 40 磅、凭证 12 磅的试算载重，在实际职业装备外留七磅取工具的位置。角色无法载走钱袋时，不把这笔钱用于赎金。受损记录、缺席者、未走完的其他入口和未处理的接应均不能直接填成正式评测分。
- `summary` 中的 `all` 是两批合计。`pairs` 按牧师队、普通替补队顺序记录两位标记。标记 `0` 表示没有在这条实走路径确认对应事件。别据此断言任务失败。为避免把版本、策略和现场不同的记录当作同一开局的多名队友，文件只在[工作笔记](../../docs/work-notes/2026-12-30-life-first.md#一级从囚室接到凡达林)中列独立结果。

## 官道战斗中的医药急救

先保留完整旧流程的目录和凭据。未设置 `LIFE_ROAD_AID` 时，官道路线维持原状。可选项只针对近战击昏到 1 HP 的人。与倒地至 0 HP 的稳定伤势不同。生命、昏迷状态、倒地、重新取得行动、再次受击、退出和后来同伴的施法要分开核对。策略仅读取公开可见的相对顺序，先前已支付的治疗照实保留。药水、法术位和圣疗次数并不会因为医药成功而补回来。

- `historical` 保留原先的施法和圣疗，战后已有的医药检查不动。`nearby` 只接触已经靠近的伤员。`reach` 允许走到能触及的位置。`next` 还要求醒来者能够先于下一名已知对手行动。先后未公开且尚无法判断时，不能照搬最后一条决策。近身与可达也不按未来伤害选人。
- 各组均在全新目录运行，前段不共享事后结果。`road_care_check.py` 从原有开局核对合法伤员、可见顺序、移动、付款、前后结果、重复行动和骰序。原版独立执行要求重现原有战斗记录、路口安排与首次签收。旧洞口的固定数字只验原条件，新策略用实际队伍重跑。没有用历史数字筛新结果。
- 以下在前文环境中运行，沿用温控、占用、内存与物理核限制。保留完整的两批、两套量距及两版敌人。下文 `AID` 为同步目录外的新工作目录。先生成四种官道结果，再接选择实际时点的试算。只运行前半部时不能发布整日分。

```bash
export LIFE_ROAD_BASE="$LC"
export AID="$(mktemp -d)"
for choice in historical next nearby reach; do
  python -B "$here/aid_replay.py" "$choice" "$AID/$choice"
  python -B "$here/road_care_check.py" "$AID" "$choice"
done
python -B "$here/road_care_negative.py" "$AID"
export LC="$AID/next" LIFE_ROAD_AID=next LIFE_FORK=ranged
export PHASE="$LC/history-first" WATCH_WORK="$LC/watch-results"
mkdir "$PHASE"
python -B "$here/aid_continue.py"
python -B "$here/acid_check.py"
python -B "$here/fork_replay.py" near-travel
python -B "$here/fork_pairs.py"
```

在新位置按上面从 `watch_run.py expiry` 至 `equal_check.py symmetric` 的命令顺序运行，再运行以下各项。西路取已经核实的原分工和近行两组，经过真实休整、个人自救、共用照明、等叶米克回应、桥哨和水池。克拉格房间只尝试之前的楼梯路线，按玉蛙能够换回人质的条件继续到村。旧组和新组都要经过全部复核。

```bash
python -B "$here/area_legs.py"
python -B "$here/road_to_post.py" "$AID/aid-arrival.json"
export LC="$LIFE_ROAD_BASE" LIFE_ROAD_AID=historical
export WATCH_WORK="$LC/watch-results"
python -B "$here/village_facts.py" "$AID/west-old" 0 572
python -B "$here/road_village_check.py" "$AID/west-old" historical "$LIFE_ROAD_BASE"
export LC="$AID/next" LIFE_ROAD_AID=next
export WATCH_WORK="$LC/watch-results"
python -B "$here/village_facts.py" "$AID/west-next" 0 572
python -B "$here/road_village_check.py" "$AID/west-next" next
python -B "$here/road_evidence.py" "$AID"
```

`road_to_village.mjs` 让同一支真实队伍带着剩余资源行动。保留每一处已到达的入口、战斗、救援和停止原因。历史组的各个已执行阶段还要和独立分段留存的回执逐一比对。没有接通的分支不会因为输出中缺了一条记录就自动得到零分。

## 岗哨有人实际放狼时的接续

本节从上文已验过的 `travel` 继续。勘查、第一轮和当时的防守记录全部相同。每个开局仍只有一个身份和分工，只重放在该处发生第一次解链的队伍。先验原先的行动和随机流，再接犬舍、实际来路、结局与交接。两轮从首次实际交锋算，警报、赶到、发现、出手和救回各自核对。作为局部对照，不改动默认已发布评分。

```bash
export HOUNDS="$(mktemp -d)"
export PACK_ADVANCE=on
export LC="$LIFE_ROAD_BASE" LIFE_ROAD_AID=historical
export WATCH_WORK="$LC/watch-results"
for rule in defend calm food;do
  python -B "$here/pack_run.py" "$HOUNDS/original-$rule" "$rule"
  python -B "$here/pack_check.py" "$HOUNDS/original-$rule"
done
python -B "$here/pack_evidence.py" "$AID/west-old" historical "$LC" "$HOUNDS/kennel-historical.json" "$HOUNDS/original-defend" "$HOUNDS/original-calm" "$HOUNDS/original-food"
export LC="$AID/next" LIFE_ROAD_AID=next
export WATCH_WORK="$LC/watch-results"
python -B "$here/pack_run.py" "$HOUNDS/throughstandNew" defend
python -B "$here/pack_run.py" "$HOUNDS/throughhandleNew" calm
python -B "$here/pack_run.py" "$HOUNDS/throughrationsNew" food
python -B "$here/pack_check.py" "$HOUNDS/throughstandNew" "$HOUNDS/throughhandleNew" "$HOUNDS/throughrationsNew"
python -B "$here/pack_negative.py" "$HOUNDS"
python -B "$here/pack_evidence.py" "$AID/west-next" next "$LC" "$HOUNDS/kennel-next.json" "$HOUNDS/throughstandNew" "$HOUNDS/throughhandleNew" "$HOUNDS/throughrationsNew"
```

- `defend` 保留原有的防守、保护伤员和撤回判断。`calm` 首次有行动、没有更紧迫的未稳定伤员且看见解链的狼时，可以尝试一次安抚。按敌对劣势。给狼食物的对照只用本人持有的口粮，预先留足此前五天至观察日的个人份额。试用一份时正常扣掉。安抚成功不取消先前已触发的调查。没有从文章热度猜测玩家采用率。
- 备用组保留两种量距、两版普通怪物和两种路口分工。旧驻守者真实调离后不在同一时刻驻守原地。交接必须从仍可移动的队伍重新行动。新程序只继续已确认能接上的部分，遇到尚未还原的去向保留对应停点。
- 回执的 `witnesses` 只包含确实有人解链的开局。`pack_evidence.py` 将这些事件与之前的 572 个出发位置一一对齐。只把原先没有的签收和真正护送到村的记录计入累计数，不把调查者到场或敌人倒下折为得分。每项试算独立保留分母，无人行动仍与全部死亡分开。

## 被劫后回村添置装备

沿用战中急救组的原始官道回执。逐一核对原车未签收且四人均被击昏的开局。两种分工已在这批记录上得到相同的路口结果，因此每个条件只运行一份。不要把已从路口分成两队的开局也算进来。

```bash
export LC="$AID/next" LIFE_ROAD_AID=next LIFE_FORK=ranged
export WATCH_WORK="$LC/watch-results" RIDGE="$LC/west-results"
export market="$(mktemp -d)/robbery"
python -B "$here/town_source.py" "$market"
python -B "$here/town_check.py" "$market"
python -B "$here/town_negative.py" "$market"
```

- 核对前两章的委托、商店、货物和 XPHB 价目后产生 `sites.json`。执行时按物理核分配独立开局。每份 `proof.json` 绑定这批输入和原始结果。读回后得到 `result.json`，再次核对会检查与原文件一致。
- `empty` 用旧的空库存路径，`worn` 留穿戴物，`bulky` 再留行囊和列明的笨重物件。`small` 和 `advance` 从无装备开始，团队分别最多可赊 10 和 40 金币。`mixed` 按 `bulky` 再给 40 金币上限。所有组均失去零钱。按铜币记实际债务，商店交付才获得用品。不要合并不同裁定的成绩。
- `dead` 是第一次岗哨原观察点的死亡人次。`packDead` 是发生解链那次继续观察到的死亡人次，含当时已有伤亡，不能相加。`inside` 与 `packInside` 对应未在首次解链处停下的路线与接续新增。整批从官道出发的分母和其中确实被劫的分母另列。见[整备对照](../../docs/work-notes/2026-12-30-life-first.md#一级被劫之后还能做什么)。

## 十三级两题，把队友配法和救援选项分别接回

以下运行参数接续本文件已有的 `bound.json`、逐级实体卡和两批开局。`source13` 是[先前复算的十三级签收目录](../adventure_increment/README.md)，`traces` 下要有同一次基线的 `fieldBase-data` 和 `fieldC-data`。缺档时应从同版本重建，不采用未签收的中间工作目录。每次使用空目录，以下命令均为受保护的物理核负载。

```bash
export PYTHONPATH="$here:$W/tools/adventure_increment:$W"
export LC="$ORIGINAL_LIFE_ROOT"
trial="$(mktemp -d)"
python -B "$here/support_trial.py" "$source13" "$LC" "$trial/reference" same --sample
python -B "$here/support_trial.py" "$source13" "$LC" "$trial/aligned" linked
python -B "$here/support_trial.py" "$source13" "$LC" "$trial/treated" care
python -B "$here/support_check.py" "$trial/aligned"
python -B "$here/support_check.py" "$trial/treated"
python -B "$here/support_negative.py" "$trial/treated"
python -B "$here/support_report.py" "$source13" "$LC" "$traces" "$trial/reference" "$trial/aligned" "$trial/treated" "$trial/summary"
```

`same` 只抽九个固定位置复查原打法的可重建性。完整旧结果另从既有整批原始记录读取，并对照此前登记的摘要。`linked` 和 `care` 均按两批 572 个开局、两种量距、两题、各八份牧师和生命领域配法以及一份替补实际执行。完整保留三方的角色来源、相同的同伴和逐角色资源。

`triage.json` 采用整数保存每套配法的份额，单位见 `unit`。每个条件的 `starts` 已含分母，`earned12` 除以 12 和该分母得到本题已确认份额。民团以救出一名民兵计一份，完成结盟交付计九份。巨像实际交付计十二份。`triage-pairs.json` 中每组两位标记依次为参评方、普通替补。具体事件只在有观测的地方解释，不能用停止点推定人物死亡或正式成绩。

## 巨像，核实取件前后的交接

从上节 `care` 导出的 572 份完整开局开始。每个开局只取巨像两种量距的 34 条轨迹。工作区仍在同步目录外，主程序与上节共用同一 `PYTHONPATH`、十三级来源和温控入口。

```bash
python -B "$here/shaft13.py" "$source13" "$LC" "$trial/treated" "$trial/exits"
python -B "$here/shaft_check.py" "$trial/treated" "$trial/exits" "$trial/verified"
python -B "$here/retry13.py" "$source13" "$LC" "$trial/treated" "$trial/exits" "$trial/again"
python -B "$here/retry_check.py" "$trial/treated" "$trial/exits" "$trial/again" "$trial/shaft-retry.json"
python -B "$here/shaft_negative.py" "$trial/exits" "$trial/verified" "$trial/again"
```

- 原先的 `triage.json` 在巨像取自 `volunteer_trios`，其中 `safe` 与 `confirmed` 只记录过门。`shaft-return.json` 和 `shaft-retry.json` 单独核了爆炸范围外的存活者、实际过门者和原队缺席者。后两份的 `safe` 为脱险，`crossed` 为过门。同伴数在各自的同一时点扣本人。
- 取件前遇阻时，`retry13.py` 只对含相应停点的开局重新建立现场。逐份比对原来的行动记录和角色，再允许原队实际救人、支付和重试。每套配法仍占原份额。另一次三环解除魔法在已承诺支付后枚举 20 面，只有这颗骰取精确条件期望，不能把各面当成 20 个开局。`scale` 已包含这一层分母。
- `sensitivity` 每行依次为量距、批次、对照、分母、确认差、仅让上层未决变化时的两端、再让其余未定后续变化时的两端。后三项各除以该行分母后乘 100 得百分点。只用于理解停点，不是正式区间或统计置信区间。

## 生命领域的余量、返回凭据和长休入口

[核对结果](../../docs/work-notes/2026-12-30-life-repair.md) · [本地单题更正的统计表](../../docs/work-notes/life-repair-20261230/triage.json) · [原始对照](../../docs/work-notes/life-20261230/triage.json)

使用规则已定的十三级两题和同一批人物。首次记录来自 `27de55ee` 的 `care`，下层接续来自 `cacb5b5b`。重建历史对照时按相应提交原样运行。本次重放读取原始签收目录，不使用后来重新生成的同名结果冒充旧证据。当前 `support13.shares` 默认补回可以用掉的余量，`initial_shares` 保留第一次分配。全新试跑应重新生成控制摘要。

下列命令接续本文件十三级的原角色库、同伴和开局。先核对 `source13` 和三份原始记录的指纹。按项目要求使用受监控的物理核，输出放在同步目录外。最后一组不需要重演冒险。

```bash
export PYTHONPATH="$here:$W/tools/adventure_increment:$W"
out=$(mktemp -d)
python -B "$here/shaft_check.py" "$trial/treated" "$trial/exits" "$out/exits"
python -B "$here/retry_check.py" "$trial/treated" "$trial/exits" "$trial/again" "$out/exits/shaft-retry.json"
python -B "$here/shaft_negative.py" "$trial/exits" "$out/exits" "$trial/again"
python -B "$here/shaft_cards.py" "$source13" "$LC" "$trial/treated" "$trial/exits" "$trial/again" "$out/cards.json"

python -B "$here/care_revision.py" "$source13" "$LC" "$trial/treated" "$out/revision"
python -B "$here/care_summary.py" "$trial/treated" "$trial/aligned" "$out/revision" "$out/summary"
python -B "$here/care_example.py" "$source13" "$LC" "$trial/treated" "$out/revision" "$out/example.json"

python -B "$here/intervention_compare.py" "$out/opening-history.json"
python -B -m unittest discover -s tests -p 'test_adventure_life_*.py'
```

- `shaft_check.outcome` 保留原先的费用、移动和搜索检查。额外按实际行动重建下层名单。独立的 `shaft_cards.py` 用签收卡查移动上限、医药保底、调整值和死亡豁免的光环来源。旧小样单看回执只能看见骰面与总值。两层核对不能互相代替。
- `care_revision.py` 先查全部已选对象的可用空间，意外发现其他任务受影响时终止，不按预设下标忽略新增问题。改动只触及分配动作，不改变准备和是否发起引导。回放包含该开局的其他配法和量距。先让旧方法在新代码中得到逐项相同的旧证据。新方法用单独的版本标记，记录原版与新版共同的出发条件、第一处分歧和后续整条结果。若程序、类型、装备或策略入口改变，应重新判断复用范围。
- `care_summary.py` 读取原版与对齐队友的全部开局，分别按配法原份额合回。先重建受影响的原组并核对旧表，随后只替换通过检查的记录。新两表沿用旧列名，`revision` 标明旧表、增量和既有组队分析中受影响的输入。没有改动旧表的版本或摘要。`care_example.py` 在首个确认交付变化的同一原局旁观受伤，确保角色、行动和结果与两份回放逐项一致。
- 神圣干预历史不明时，直接传入已经过的长休与从交接点逐步推进使用同一入口。已知上次使用而只缺冷却骰时仍按 16 种组合保留原骰面。
