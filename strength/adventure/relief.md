# 复算山路、税站、菌洞和工坊里的接应

[本轮判断](../../docs/work-notes/2026-12-19-relief.md) · [逐题核对表](../../docs/work-notes/relief-20261219/scope.csv) · [切换山路打法](../../docs/weight-preview/relief.html) · [输入清单](relief_sources.json) · [验收表](../../docs/work-notes/relief-20261219/audit.json)

## 输入和运行

本组试算沿用已有名单。没有在旧发布包里替换执行器。需要对应的公开资料子模块。缓存、派生运行包和逐场输出均在项目及同步目录外。并发上限取可用物理核心数与 16 的较小值。每次新跑建立空目录。

1. 按[税站输入](relay_trials.md#复算)准备 `run` 数组和体力资料。保存 `health="$w/health"`。按[税站时机复算](timely.md#复算)建立 `replay` 和 `fresh` 两组，保存 `control="$x"`。需要的旧整册读数已随项目封存。
2. 按[菌洞撤离](fungi_retreat.md#如何复算)准备原始二级小队与普通替补。按[交锋续接](adventure_followups.md#从二级队伍重新跑-1b)生成 `aftercare`，保存 `cave="$w/aftercare"`。
3. 按[工坊复算](shelter.md#如何复核)重建 `outer` 阶段。保存 `base="$source/all/bases/workshop_exit"`，保留同目录的底层战斗包。后面的派生程序用内容指纹另存，旧版仍可原样复算。

```bash
set -eu
export PYTHONPATH="$PWD:$PWD/tests" PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
v=$(mktemp -d /tmp/5r-relief.XXXXXXXX)
args=( "${run[@]}" "$health" )
python -B -m strength.adventure.relief_trials "${args[@]}" "$v/fight" "$workers"
python -B -m strength.adventure.relief_trace "${args[@]}" "$v/fight" "$v/story" "$workers"
python -B -m strength.adventure.relief_roster "${args[@]}" "$v/panels" "$workers"
python -B -m strength.adventure.relief_fungi "$cave" "$v/carry" "$workers"
python -B -m strength.adventure.relief_dice "$v/carry" "$v/rng" "$workers"
python -B -m strength.adventure.relief_workshop "$base" "$v/foundry" "$workers"
python -B -m strength.adventure.relief_repeat "$base" "$v/unseen" "$workers"
python -B -m strength.adventure.relief_pair "$base" "$v/duo" "$workers"
python -B -m strength.adventure.relief_road_trials "${args[@]}" "$v/ambush" "$workers"
python -B -m strength.adventure.relief_patrol "${args[@]}" "$v/ambush" "$v/guard" "$workers"
python -B -m strength.adventure.relief_muster "${args[@]}" "$v/guard" "$v/muster" "$workers"
python -B -m strength.adventure.relief_report "${args[@]}" "$control" "$v" "$v/results"
diff -qr "$v/results" docs/work-notes/relief-20261219
python -B -m unittest test_relief
node tests/adventure-relief.test.mjs
python -B -m strength.relief_view
python -B tools/build_review_skill_bundles.py --check
```

只验封存结果可以直接跑最后四行。上述计算以固定斜格五尺为主，交替五／十尺保留斜行进度。两种尺子分别检查实际路径、占地、可见格、作用范围和支付。若固定五尺内部出现可重现的严重矛盾，整组隔离，改读核验通过的交替量距。交替量距本身也不一致就停止。两种尺子得分不同不构成回退理由。若选路逻辑共同漏掉可见占格，要修正并重跑两组。菌洞沿用连续平面，不参与斜格裁定。

## 山路与税站的证据

- [山路](relief_road.py)和[后续战斗](relief_patrol.py)从第 4.1 图的低路、白天、立即公开介入开始。两批一组，原组 915211、915229，另组 932231、932239。每批枚举十三本职的全部 286 种三人搭档，待评席与卷轴持有人分开。原队已约好同一目的地，使用真实关联物和安全落点。仅在本试验里作此假设。卷轴按出发前已领取、合格者保管且能取用处理。照旧先用自备法术，缺少可支付的七环位才读卷。山路成功传送后仍按原顺序救治，不再去税站。
- `stay` 在山路继续打。其余做法都以实际视线、队员状态、是否能施法、走到施法位置的代价和再次核对乘客为限。`first` 见一人倒下就试，`last` 等到仅一人有正生命值。`standard` 见两人倒下，或一人倒下、另有站着的同伴至多半血且缺少有把握的及时接应时尝试。`reserve` 在山路把卷轴留给税站。此处各人仍沿用原来进攻时用法术位的规则。没有为返程自动保住七环位。
- `together` 要求三人都明确愿意且能同行，不改原有站位决策。`call` 和 `rally` 在不能马上带齐人时允许额外短声招呼。只有发话人清醒、能说话、能看见且三人都能行动，六十尺内共通语言可听清并且愿意配合，才给这个机会。六十尺是这组给定的通信条件。只在各自回合走近，先顾触手可及的垂危者。可能被拦时花动作撤离，否则必要时疾走。仍能攻击时正常攻击。发话人倒下或不再可见就停止向他靠拢。前者再按现场情况尝试全体传送，后者在同一次呼喊后留下打。没有用沟通假设跳过劝服不愿同行的人。
- 留下的民兵继续按下一名行动者接续，恶魔改选留在场上的目标。不将撤回的人重新列为援手。离开时结束战地专注，祝福术按原有效时长处理。追至威胁解除、余者都死亡或稳定且失去行动能力、或第六十轮。敌人仍在时，倒地稳定不等于确认安全。民兵获救观察到山路结束，原队观察至本次出击结束。撤回后再次出发、其他出入口和远距离搜救尚未计入。
- `road.csv` 按身份、样本、量距、打法列出原队、民兵、结盟和同一安排下的替补净增。`13` 是十三本职等份，共用搭档和开场，每种替补同场结果对照十三次。本人按一席、其他队员按三席、原队按四席、民兵按三席、委托按一场计算。`improved`、`worse`、`wasDead`、`wasOpen` 逐个比较同一人与山路坚持组的结局。`returns.csv.gz` 列出已传送、发过信号或接近被拦的经过。人物按 0 到 3 编号，民兵另按 0 到 2 编号，去向用对应位标记。
- [税站](relief_station.py)另行固定原山路策略。一次治疗后只有一名原队员从零恢复生命、救人者仍有主动作且已使用附赠动作时，查本回合剩余移动。最多试三步，走出眼前的敌人触及，保持对伤员的支援与原先十尺内队友的接近条件。`stay` 维持原行为，`break` 有路就付主动作撤离，`once` 只改变第一次，`injured` 仅半血及以下才考虑。`known` 还要伤员可行动且没有已见威胁或已知对方可以先动，`public` 仅对此处可见人员公开次序。不会用后续回合选择哪条路。
- `routes.csv.gz`、`batches.csv.gz` 统计整组，`overlap.csv.gz` 逐一核对得失。`moves.csv.gz` 只存有实际选择的全名册记录。将 `data` 按十六进制解为字节，按验收表的 `plans` 和 `fields` 排列。没有选择的开场，沿用[上一轮标准组](../../docs/work-notes/timely-20261219/seats.csv.gz)。六个开场全名册逐一从山路起跑，不复用同输入位置。另有 `contacts.csv`、`attacks.csv.gz` 和 `focus.csv.gz` 追到同一名伤员下回合开始之前。`ready` 不含死亡豁免掷出 20 后的自救。`changes.csv` 两条路线分别受过蛇魔攻击的角色可能有重叠。

## 菌洞和工坊如何接续

- [菌洞](relief_fungi.py)保留原有两批开场、排烟后的搬运策略、火蛇停手与继续攻击两组裁定。新机会只给没有搬运任务、当前有空手和主动作的人。试算走近一段、成功擒抱、两人一同后移一段，照常付移动和动作。不能接管已经拖动中的同伴。集合线仍有火蛇可能追来。`prior` 不抢接，`line` 要求一段能让两人过线，`step` 能挪一段就接，`guard` 另允许救人者有 6 HP 以上时接。六点仅为沿用的本题对照。
- `cave.csv` 读所有开场，`caveContacts.csv`、`caveTurns.csv.gz` 只看当时有机会的那一对。旧程序把同一回合末的状态附在整组事件上。核验到回合中间时改比上个完整回合和当事人此刻的实际视角。`dice.csv` 与 `diceTurns.csv.gz` 从首次有机会改派时换用[按事件取骰](relief_dice.py)，按种子、轮、行动者、用途及同一用途的出现序号分开。击中后的额外伤害不会推动下一次攻击骰。未出现机会的开场原样复用。`once` 只接手首次机会。换骰改变了原结果，检查各自同一骰序下的差异。
- [工坊](relief_workshop.py)沿用巨响、七只燃焰之颅聚在一起、画像已知和两路分工。每组各 64 场，固定与交替各跑一份。`together` 第三轮法师先入，`evade` 法师进门后先回避，`rear` 同伴第三轮进、法师第四轮进，`partner` 仅第二席提前到第二轮，`duo` 第二席和魔契师都提前到第二轮。后两种法师仍在第三轮进门。先攻、开门交互、进门十尺、留在门外时用回避和最早动手起算的五轮均逐项核对。
- `shop.csv` 和 `shopTurns.csv.gz` 分辨受击、专注中断、停柱、退路与威胁解除。墙中断只表示原来的保证失效。原来已完成且可核实的目标保留，其余留在上下界之间。只有两条都有后段时才比较 `common`。此表没有替新分工补发其他路线的以太化证明。`crossings.csv` 比较两种安排的净增差值范围。上下界表达缺失结果可能造成的影响。
- `history.csv` 接续以前所有比较。`opposite.csv.gz` 中 `both` 表示两批都出现同向的反转。山路和税站用人数或场数，菌洞为对齐配法与重复使用的替补，将两批各自换算到每 1,024 条记录。死亡和未决统计数量增加时不能当成收益增加。多个指标和多条配法会重复反映同一件事，不能由记录数估算桌风流行程度。
