# 看见施法以后，谁能知道什么

[结论与对照](../../docs/work-notes/2026-12-17-spell-notice.md) · [重放目录](../../docs/work-notes/adventure-policy-evidence/signs-20261217/) · [离线预览](../../docs/weight-preview/index.html#disclosure)

本轮只处理 4D 工坊和 4A 冰冠的局部交战。工坊沿用[装备与反应](burden.md)里的真实装备、法师护甲、盾、空手、擒抱和行动支出。冰冠沿用[祈愿术救援](../../docs/work-notes/2026-12-15-rescue-window.md)的连续追赶，常规抵达时龙有 111 HP。原版执行包、正式权重、排名和生还口径保持原状。

## 反制窗口

1. 裁判核对施法是否已经开始、剩余成分、距离、视线、遮挡、施法能力、空手、反应、法术位和本回合的支付。采用 2024 [法术反制](https://www.dndbeyond.com/sources/dnd/br-2024/spell-descriptions#Counterspell)。见到 60 尺内的生物施展仍有言语、姿势、材料中至少一种成分的法术才可能触发。反制针对施法者。仅听见墙后的咒语不够。此处敌人可用手做姿势，两者间没有全身掩护。没有外推到其他怪物。
2. [观察与决定](casting_signs.mjs)和[裁判适配](signs_watch.js.inc)分开。正常反制策略的输入只有当前是否在守柱、眼前的施法是否紧接自己的命中、另一个可见敌人是否倒下或明显负伤、是否还有其他看起来有战斗力的敌人。受重伤按过半损伤的外观处理。动机可以使人愿意保留反应，这里允许敌人猜错。记录中的 `truth` 供事后复核，操作方只收到 `notice`。
3. [法术章](https://www.dndbeyond.com/sources/dnd/br-2024/spells)把目标能否察觉、施法所需姿势、辨识持续法术分开。法术没有统一要求施法者用手指向目标。特定能力或外在表现可以另给依据。2024 研究动作须在非立即法术仍持续时，根据能观察到的效果进行 DC 15 智力（奥秘）检定。解除魔法和医疗术都是立即法术。护盾术的屏障本身不可察觉。施法已结束后才拿到的线索，不能再拿去决定先前是否反制。
4. [《珊娜萨的万事指南》](https://www.dndbeyond.com/sources/dnd/xgte/dungeon-masters-tools#IdentifyingaSpell)第 85 页给了另一条可选规则。察觉施法时可以用反应辨识，也可以事后花动作据效果辨识。DC 是 15 加本次法术的环级。作为某职业的法术施展，辨识者也有该职业时具有优势。即使成功也只确认法术，辨识者花掉的反应不会恢复。代码覆盖成功、失败和动作消耗，两场主对照没有调用这项可选规则，也没有另给免费报信机会。

### 守柱时的选择

- `guard` 是常规候选。附身期间，挥剑命中后立刻见到对方施法，先保留反应。下一次符合条件的普通施法就尝试反制，不要求认出它。在这组动作中，命中后紧接着出现的是护盾术。换别的触发应重建时序，不能用法术名充当时序。
- `first` 有机会就尝试。继续出现新威胁时，反应可能已经用掉。
- `triage` 还会在看见明显伤者和其他仍有威胁的对手时猜测对方要救人，选择保留。三种判断都不读目标。灵体已经回到 11c 时，不再为法柱保留反应。
- `name` 和 `target` 是刻意告知法术名、或只告知目标是否法柱的两种诊断。它们用来检验程序有没有把两类信息混在一起。没有把哪一种当成免费能力。
- 攻击只报告命中为 `hit`。同时告知攻击总值与重击为 `announced`。后者只在 +5 AC 能挡下当前攻击时施展护盾术，不预看后续攻击和伤害。这个选择可能错过后续防护。两档均核对己方与敌方的反应和法术位。[预览取数](../signs_preview.py)只读新批次完整的三种敌人决策和两种信息条件。

[配对重放](signs_trials.py)先复算原 512 个开场，核实五个本职和普通替补在 `guard/hit` 下与原 `reserve` 一致。另在牧师队、前三轮、法师仍在原处且清醒重伤、牧师能合法选择三种做法的第一刻分支。事前状态、已结算反应、命令、队员位置和开场相同。可以选三环解除法柱、换成同环解除魔像身上的法术，或六环医疗术治疗法师。该局面魔像身上没有可解除的持续法术。对生物施法合法，不能因此取得柱上的特殊检定。见 [Sage Advice Compendium](https://www.dndbeyond.com/sources/dnd/sae/sage-advice-compendium) 关于解除非施法效果的说明和 [WDMM](https://www.dndbeyond.com/sources/dnd/wdotmm) 第 295 页的特例。

在 [alternatives.csv](../../docs/work-notes/adventure-policy-evidence/signs-20261217/alternatives.csv) 中，`eligible` 是同一反应策略内有机会分支的样本，`all` 把没有这个机会的开场按实际原路计入。每个策略独立确定能否取得机会。不得跨策略挑出条件成立的局部样本充当全体。成功截断会消耗施法者本次行动或反应，保留被截断的法术位。失败的解除检定仍消耗法术位。[逐动作校验](signs_audit.py)核对支出、触发、检定、治疗量与后续伤亡。

## 何时动手

新批次从 37268001 和 37792001 各取连续 64 个开场。第二个位置轮换牧师、圣武士、法师、战士、野蛮人和普通替补。另三人是固定法师、魔契师、游荡者。游荡者单独在 11c，其他人在 13 室。共用物资和原来的救助顺序。假定已经过外围、发现暗门、分队到位，不能据此推断到达的概率。

[检查符文](signs_study.py)的七个条件都让三人从西柱旁起步。原书允许检查细小符文并通过 DC 20 智力（奥秘）判断它在给魔像供能，未规定战斗中精确动作费用。本项目要求到柱边 5 尺内，花自己的研究动作。这个检定与辨识持续法术的 DC 15 无关。可直接从三柱嗡鸣、魔像站在其间猜测法柱有用，允许先试。到下一轮仍可在没有确证时尝试解除。临场救助优先，不能为等候压过已经发生的救助动作。

| 条件 | 法柱旁三人怎么做 |
| --- | --- |
| `hunch` | 按显眼的线索直接尝试。 |
| `cover`、`look` | 只有固定法师第一轮分别闪避、检查，其余人照原计划。 |
| `silent` | 各人第一轮自行检查，没有约好手势。成功者已经花掉动作，不能立刻再解除。 |
| `gesture` | 首轮检查成功的人在自己回合打约定手势。还没行动、同处一地且确实看见的人可省下检查，改用其他动作。[动作内沟通](https://www.dndbeyond.com/sources/dnd/br-2024/playing-the-game)不向隔壁房间广播。 |
| `wait`、`two` | 预先约好在法柱附近分别先闪避一轮、两轮。五轮时限照常。 |

[先攻对照](signs_lead.py)只改进入时已有的顺序。原顺序为固定法师、金属法师、普通魔像窗口、第二名队员、魔契师、游荡者。另一组把游荡者排到最前，其他人的相对位置相同。敌人依实际形态取得相应窗口。没有延后、交换或凭空增加回合。只重放直接尝试、手势、先闪避一轮和两轮。按轮次、行动者、用途与目标复核共用骰点，包括 11c 游荡者的偷袭、重击和本体醒转前后的受损。

[确认身份](signs_identity.py)复用[画像依据](inscription.py)。单独检验游荡者见过第 9 层带姓名的挂毯且现在看见本人，以及只听说过姓名的条件。这两组都约好须确认是本人才能攻击。只听说过名字时，游荡者在原先的工作窗口闪避，仍按时撤离。单纯苏醒不足以确认姓名。遇袭还手、俘虏和追查身份可以另作策略，本组只检查这一项指令。核实有画像的分支能逐场重现原有的直接尝试和先闪避一轮。未给隔壁的人附加消息。两种先攻和两种身份条件没有全交叉。

## 冰冠

[即时信号](signs_ice.py)只允许牧师在本人回合真正开始约好的群体医疗术时示意，必须有法师能在 60 尺内看见。信号只说明已经尝试，可能被截断。敌人仍只得到能否行动、是否启用反制、有无反应、能否看见符合条件的敌方施法。替补没有获得群体医疗术或代为发信的许可。

[顺序复核](signs_order.py)保留公开先攻、始终不确定和观察后推断三组。在本处顺序固定的战斗，最后一组只从第一轮目击的两名巫妖本人回合施法、牧师本人回合动作及法师自己回合建立顺序。未见齐相关行动时保持未知。不得用传奇动作或反应代替。巫妖能施展的动作在其他情境可能不同，此处只认实际观察到的那次主动施法。检查每次决定以前的证据、生命状态、宣言、九环支出、应激、解救和交付。两批开场均来自先前的冰冠试验，合计 128 个。

[量距回退](grid.md)仍然适用。4A 的两种量距都必须跑完。固定五尺发生路径、距离或范围冲突时，隔离该口径的整批记录，切换到通过核对的 5／10 交替。交替量距也错就停下来修。缺记录、丢动作等错误不能用更换量距来解决。工坊两段直线不涉及斜格。

## 复算

在已经取得固定资源的项目根目录执行。所有新建中间目录留在同步目录外。复核现有公开证据只需要第一行。

```bash
python -B -m strength.adventure.signs_report
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 UV_THREADPOOL_SIZE=1
root=$(mktemp -d /tmp/5r-signs.XXXXXXXX)
workers=4
python -B -m strength.adventure.signs_trials "$root/paired" --workers "$workers"
python -B -m strength.adventure.signs_trials "$root/extra" --extra --workers "$workers"
python -B -m strength.adventure.signs_study "$root/runes" --workers "$workers"
python -B -m strength.adventure.signs_study "$root/hold" --wait --workers "$workers"
python -B -m strength.adventure.signs_lead "$root/lead" --workers "$workers"
python -B -m strength.adventure.signs_identity "$root/id" --workers "$workers"
python -B -m strength.adventure.signs_ice "$root/ice" --workers 1
python -B -m strength.adventure.signs_ice "$root/learned" --learned --workers "$workers"
python -B -m strength.adventure.signs_report --root "$root" --out "$root/report"
```

[汇总器](signs_report.py)核对规则条目、程序、动作和报告摘要。[工坊核验](signs_workshop.py)逐场核对共同骰点和分路。[两批对照](signs_contrast.py)用当批相同队伍、相同先攻与相同身份条件的直接尝试作参照。表格 `*-teams.csv` 按实际队伍列出任务和资源，`*-net.csv` 对照普通替补，`*-pairs.csv` 保存开场配对。工坊三项分值为 42.5、42.5 和 15。仅计本次实际完成的路线，未额外补算其他路线能证明的退路。4A 的 `taskLow/High` 在队伍表是总分上下界，在净增表是逐场相减后取均值。未确定的结局保留范围。
