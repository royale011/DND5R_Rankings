# T4 无子职单体持续 DPR 实测（2026-11-27）

13 个官方底盘，17、18、19、20 级各算近距和远程，共 104 格。每格先比较同一条件下有效的攻击循环，再跨职业找最低值。主属性以 20 为起点，纳入正常可选的专长、旧版仍兼容的戏法、底盘自带的祈唤、复制物品和召唤。本次的最低值只描述这组测试。完整构筑空间还可能提高个别职业的结果。[百分比档线与目标表](2026-11-27-dpr-hp-bands.md)

## 结果与档线决策

- **常规持续循环**的最低值来自 20 级奇械师。近距三轮期望伤害依次为 23.625、63.650、63.650，平均 **50.31 / 468 = 10.75%**。远程为 23.625、53.965、52.325，平均 **43.31 / 468 = 9.25%**。放宽到每场另花两颗自制火球项链珠子，同一职业这两格升到 12.79% 和 11.29%，旧候选随即被排除。
- **所有已测试且能接连做两场的三轮方案**逐格取高后，最低变成近距 **20 级游侠，55.76 / 468 = 11.91%**，远程 **18 级武僧，33.77 / 333 = 10.14%**。两个值都落 A-。另设 60 尺硬距离后，18 级武僧的远程长弓参照为 **20.60 / 333 = 6.19%（C）**。20 尺与 60 尺是不同的投射能力。
- **E 与 E- 均未出现于有效路线筛选后的常规持续数据。** 例如 20 级、AC 22、攻击加值 +11 的裸火焰箭只有 12.10 / 468 = 2.59%，不带其他加成的轻弩克敌先击为 10.75 / 468 = 2.30%。具备这些选项的底盘都有更高的同格打法。一个普适的检验是让主施法属性 20 的角色用合格 1d8 武器施展克敌先击。仅计 1d8+5+3d6、命中与重击，17、18 级每轮分别为 12.75、11.75，已占 3.83%、3.53%。19、20 级若取英勇战斗之恩惠，每轮的这一下可达 20.75。三个回合的这条检验线即使全重击也打不空参考血池。
- **本轮建议保留各档百分比。** 104 格常规持续落在 B+ 1 格、A- 26 格、A 63 格、A+ 13 格、S- 1 格。包含追加资源后是 A- 12 格、A 55 格、A+ 23 格、S- 7 格、S 7 格。12.5% 的 A 线能区分常见的副手段与可靠主攻，16.7% 的 A+ 线也确有样本跨过。四个等级来自同一批职业，这些数量不构成总体频率。F、E-、E 保留零、低于 1%、1% 起的语义；C、D 也保留给有明显局限的真实打法。S+ 与 EX 留给专门构筑和实效验证。用持续打法换打高难目标只能检验爆发的保底，爆发中高档和 EX 沿用试拟值，等待真实爆发样本。

## 参照条件

| 等级 | 持续目标 CR / HP / AC | 高难目标 CR / HP / AC | 主要能力变化 |
|---|---|---|---|
| 17 | 20 / 332.5 / 20 | 22 / 402 / 21 | 熟练 +6，已有四阶戏法和各职 17 级能力 |
| 18 | 21 / 333 / 21 | 23 / 468 / 22 | 按本级职业表，目标 AC 和豁免独立更换 |
| 19 | 22 / 402 / 21 | 24 / 526.5 / 22 | 攻击型样本可取英勇战斗之恩惠，每回合至多一次把自己的失手改为普通命中 |
| 20 | 23 / 468 / 22 | 25 / 553 / 23 | 战士四打、野蛮人和武僧属性上升、猎人印记 d10、游荡者幸运一击等分别入账 |

主表从先攻开始，单一满血目标可达，近距打法需要本人进入 15 尺内，远程先验能在 20 尺工作，另测 60 尺。游荡者定点样本从已能攻击的位置开始。各 CR 取 XMM 基础 AC、HP、对应属性的豁免中位数，半点豁免在相邻整数间插值。目标无额外伤害抗性、免疫、传抗或外援，按能维持专注、同一目标可打满三轮的情境报告原始输出。测试攻击附带的控制用实际豁免概率。主动光环只计每轮一次，额外的敌方回合末触发、借机攻击、队友递送偷袭、被迫追逐的轰雷剑都需要附加条件。

常规持续允许一次启动、维持型增伤、常用职业资源及真实存在的职业造物。另算三轮内增加如潮、斩击、射线、消耗品等的较高方案。两场之间没有短休，两场都要付得起。全施法者示例中的八环持续效果可以在另一场用九环位复制，下限按八环计；八环启动加六、五环各一次的组合，第二场可用九、七、五环。奇械师的人工生命仆从为此前一天以五环位和价值 100 GP 的宝石造好的永久仆役，复现条件包括仆役存活。稀有物品仅纳入职业明确能复制的选项。独立算首轮时列出消耗一次九环位等真实手段。不同测试格可以选择不同的合法配置，判断完整角色时仍需锁定一套配置、法术和资源。

## 十三个职业的 T4 平均

单位均为目标 HP 的百分比。每级先除本级目标 HP，再对四级等权。同路线换高难目标时，重新计算每次攻击命中、重击、相关豁免与状态传递。后两列先在可连打两场的较高投入内逐格择优，再把选中的同一路线改打高难目标。两种资源口径都保留常规循环作为备选。

| 职业 | 常规持续近 / 远 | 同打法对高难近 / 远 | 允许追加资源后三轮持续近 / 远 | 追加后同打法对高难近 / 远 |
|---|---:|---:|---:|---:|
| 野蛮人 | 14.29 / 12.68 | 10.90 / 9.51 | 14.29 / 12.68 | 10.90 / 9.51 |
| 吟游诗人 | 15.27 / 15.03 | 11.44 / 11.31 | 26.24 / 18.42 | 19.09 / 13.79 |
| 牧师 | 15.30 / 14.65 | 11.17 / 10.68 | 15.30 / 16.00 | 11.17 / 11.74 |
| 德鲁伊 | 14.92 / 14.28 | 10.90 / 10.40 | 14.94 / 15.73 | 10.98 / 11.46 |
| 战士 | 13.85 / 11.65 | 10.60 / 8.87 | 17.55 / 15.26 | 13.41 / 11.59 |
| 武僧 | 15.75 / 10.73 | 11.62 / 8.00 | 15.75 / 10.73 | 11.62 / 8.00 |
| 圣武士 | 15.61 / 12.08 | 11.61 / 8.93 | 15.86 / 14.19 | 11.81 / 10.57 |
| 游侠 | 12.72 / 11.70 | 9.79 / 9.01 | 12.72 / 14.04 | 9.79 / 10.92 |
| 游荡者 | 16.19 / 15.32 | 12.52 / 11.84 | 16.19 / 15.32 | 12.52 / 11.84 |
| 术士 | 16.46 / 16.89 | 12.57 / 12.90 | 16.46 / 23.21 | 12.57 / 17.58 |
| 魔契师 | 18.90 / 13.67 | 14.00 / 10.20 | 21.37 / 16.15 | 15.92 / 12.12 |
| 法师 | 15.42 / 15.03 | 11.60 / 11.31 | 26.24 / 17.57 | 19.09 / 13.09 |
| 奇械师 | 12.00 / 10.35 | 8.86 / 7.65 | 14.20 / 12.33 | 10.68 / 9.32 |

## 逐职业动作和资源

| 职业 | 本次实际比较的路线及关键限制 |
|---|---|
| 野蛮人 | 力量、狂暴、鲁莽攻击和两次攻击。近距用长柄武器大师、巨武器大师、大砍／柄击及擦伤，远程比较 30 尺标枪与 20 尺手斧、匕首 Nick、双持客。以一次优势换凶蛮打击 2d10，保留不换的对照。第一轮开狂暴占附赠动作。力量投掷可吃狂暴和鲁莽。力量 20 级增加 4。 |
| 吟游诗人 | 通过魔法奥秘选取召唤和攻击法术。近距比较八环天界召唤术＋本人橡棍轰雷剑、毕格比之手＋刀法及咒唤微元素群＋两轮灼热射线。远程比较龙灵、天界弓手、魔手配戏法或咒火闪焰。普通吟游诗人没有勇气学院的额外攻击。 |
| 牧师 | 取神圣打击（T4 每自己回合一次 2d8），持武器命中的戏法可触发。八环天界弓手每轮四次 2d6+10，开场当轮已行动，后两轮主人近身橡棍刀法或远程重弩克敌。保护者提供重弩熟练，敏捷满足重型前提。测试灵体卫士、天界光柱和额外重伤术／焰击术。 |
| 德鲁伊 | 八环巨虫术蜘蛛每轮四次蛛网弹，单次 1d10+11。后两轮本人可在近距打橡棍＋刀法，远处以卫士的军用武器熟练配重弩克敌；武器命中可触发一次 2d8 原力蛮击。对照咒唤林地卫士的单目标伤害和枯萎术。 |
| 战士 | 近距巨武器战斗、擦伤长柄与附赠柄击，远程箭术、巨武器大师与忽略装填的重弩。全部计究明攻击跨击、跨回合的失手优势。17–19 级三打、20 级四打。附赠柄击没有攻击动作专属的熟练伤害。追加资源方案每场用一次动作如潮。 |
| 武僧 | 匕首属于简易近战武器，投出去仍可用 d12 武艺骰并触发震慑拳。近距攻击动作两击＋Nick 一击＋疾风连击三击。远程 20 尺投四把（两次＋Nick＋双持附赠）。武器大师取得 Nick，战斗学徒取双武器战斗，精灵之准补敏捷并改善优势。能依次取得这三个专长和双持客，17 级敏捷 20、感知 16，震慑 DC 17，20 级随属性增长。一次每回合的震慑先要命中，豁免成功只给下一击优势，失败才惠及后续攻击。 |
| 圣武士 | 战斗风格双武器战斗、Vex／Nick、双持客。神恩与魂灵环绕分两轮开。光耀打击适用于以近战武器所作的攻击，投掷手斧也可触发。对照炽焰斩的首次命中、重击、灼烧与后续豁免；灼烧需等到敌人回合。19 级起还可在两场战斗各付一次五环天界召唤。 |
| 游侠 | 猎人印记与 17 级致命猎杀带来优势，精灵之准、近距轻武器和 Nick／双持客，或远程箭术／大武器重弩。首轮附赠动作给印记，双持后续可用刺剑补击。20 级印记升 d10。比较迅捷箭袋、林地卫士和命中后的棘雹术，逐轮确认专注与附赠动作。感知 16 的法术 DC 按 17。 |
| 游荡者 | 精灵之准＋稳定瞄准；近距刺剑轰雷剑，远程轻弩克敌先击。两种武器均符合偷袭；17–18 级为 9d6，19–20 级为 10d6，每回合只算一次。精灵贤者可从敏捷 15、智力 17 起，在 4／8／10／12／16 级用精灵之准与属性提升把两项补到 20。若必须先移动，首轮无法稳定瞄准。20 级幸运一击每次短休或长休恢复。 |
| 术士 | 天生术法提高自身术士法术攻击的命中。八环毕格比之手施放当轮即可打出 11d8，后续附赠动作再打，动作留给近战武器戏法或火焰箭。另测火焰刀、瞬发与远程咒火闪焰；贴身发射咒火路线支付法术狙击手。其他生物进行的攻击不继承术士的优势。 |
| 魔契师 | 近距渴血魔刃／灭世魔刃合计三次契刃攻击，配魂灵环绕、饮命者与长柄；远程比较四束苦痛魔能爆和强化契约武器变出的 +1 长弓，三打可配脆弱诅咒。癫狂巫咒的附赠伤害只在 30 尺内。追加一次魔能斩单独记账，两场各两枚契约位合计四枚。没有把战利品魔弓或赠送的武器精通算进来。 |
| 法师 | 八环龙类召唤术每轮四次撕扯加一次吐息，只打一名目标。近距加本人橡棍刀法，远程用火焰箭；另比较毕格比之手，以及 10–15 尺内的咒唤微元素群＋两轮灼热射线。仅一次九环位的灾厄之刃或流星爆列入独立首轮对照。 |
| 奇械师 | 自造仆役可持储法物品，首轮在主人之后用加速术并独立专注。主人可同时维持构装召唤术或毕格比之手。后两轮额外加速动作只作普通武器攻击。近距自制焰舌杖、轰雷剑；远程自制 +2 轻弩、克敌先击，普通弩击用敏捷 16。19–20 级的近距魔手方案以另一份稀有奇物计划取得丘陵巨人力量腰带，普通杖击用力量 21，持魔杖时杖以单手 d6 计。魔杖的 +2 只用于本人的魔手法术攻击。对照两个不同计划的风／土元素控制物品，主人亲自启动，每场一件。19–20 级两场可各付一次五环位，额外比较 +2 战法师魔杖对魔手的加成。仆役另用火球项链时支付自己的动作，每场两颗，复制一条最少有四颗；只记一名敌人的伤害。 |

魔法学徒（法师）给两个戏法。克敌先击使用所选施法属性作攻击和伤害，17 级额外 3d6；轰雷剑和翠炎剑的首目标都额外 3d8，通常沿用武器属性。橡棍术使棍杖可用施法属性，17 级武器骰 2d6。同一套不需要同时学三个法师戏法。单目标不计翠炎跳火，不默认敌人自愿移动。基础法表不足而确需两份起源专长时，用人类的额外起源专长分取不同列表。法师、牧师等的近战样本显式支付橡棍术的附赠动作。额外攻击要求攻击动作，单次施法动作没有自动附带额外攻击。以上名称以 XPHB／CHM 为准。[克敌先击与橡棍术](../../DND5e_chm/玩家手册2024/法术详述/0环.htm) · [魔法学徒](../../DND5e_chm/玩家手册2024/专长/起源专长.htm) · [两个武器戏法](../../5etools-src/data/spells/spells-tce.json)

## 17–20 级明细

每格依次为 **持续目标上的三轮平均 DPR / 占持续目标 HP 的百分比 / 同路线重算后占高难目标 HP 的百分比**。后两项单位均为 %。

| 职业与距离 | 17 级 | 18 级 | 19 级 | 20 级 |
|---|---:|---:|---:|---:|
| 野蛮人 · 近 | 49.08 / 14.76 / 11.68 | 46.95 / 14.10 / 9.55 | 58.33 / 14.51 / 10.86 | 64.61 / 13.80 / 11.51 |
| 野蛮人 · 远 | 42.89 / 12.90 / 10.04 | 40.35 / 12.12 / 8.04 | 51.61 / 12.84 / 9.42 | 60.19 / 12.86 / 10.55 |
| 吟游诗人 · 近 | 53.08 / 15.96 / 12.15 | 48.83 / 14.66 / 9.53 | 66.22 / 16.47 / 12.42 | 65.41 / 13.98 / 11.67 |
| 吟游诗人 · 远 | 52.84 / 15.89 / 12.12 | 48.54 / 14.58 / 9.63 | 64.41 / 16.02 / 12.10 | 63.71 / 13.61 / 11.38 |
| 牧师 · 近 | 56.98 / 17.14 / 13.04 | 52.43 / 15.75 / 10.23 | 62.78 / 15.62 / 11.28 | 59.38 / 12.69 / 10.12 |
| 牧师 · 远 | 55.03 / 16.55 / 12.60 | 50.63 / 15.21 / 9.88 | 59.63 / 14.83 / 10.68 | 56.23 / 12.02 / 9.55 |
| 德鲁伊 · 近 | 55.48 / 16.69 / 12.69 | 51.03 / 15.33 / 9.95 | 61.38 / 15.27 / 11.03 | 58.08 / 12.41 / 9.91 |
| 德鲁伊 · 远 | 53.53 / 16.10 / 12.25 | 49.23 / 14.78 / 9.60 | 58.23 / 14.49 / 10.43 | 54.93 / 11.74 / 9.34 |
| 战士 · 近 | 47.37 / 14.25 / 11.41 | 45.88 / 13.78 / 9.48 | 53.79 / 13.38 / 9.99 | 65.57 / 14.01 / 11.52 |
| 战士 · 远 | 38.71 / 11.64 / 9.23 | 37.10 / 11.14 / 7.59 | 45.96 / 11.43 / 8.52 | 57.87 / 12.37 / 10.13 |
| 武僧 · 近 | 54.13 / 16.28 / 12.59 | 51.38 / 15.43 / 9.77 | 61.81 / 15.38 / 11.11 | 74.49 / 15.92 / 13.01 |
| 武僧 · 远 | 35.81 / 10.77 / 8.32 | 33.77 / 10.14 / 6.50 | 43.67 / 10.86 / 7.98 | 52.15 / 11.14 / 9.20 |
| 圣武士 · 近 | 47.96 / 14.42 / 11.04 | 44.36 / 13.32 / 8.68 | 76.21 / 18.96 / 13.98 | 73.62 / 15.73 / 12.76 |
| 圣武士 · 远 | 41.92 / 12.61 / 9.65 | 38.78 / 11.64 / 7.58 | 52.95 / 13.17 / 9.68 | 50.98 / 10.89 / 8.80 |
| 游侠 · 近 | 45.56 / 13.70 / 11.03 | 44.35 / 13.32 / 9.15 | 47.94 / 11.92 / 9.03 | 55.76 / 11.91 / 9.95 |
| 游侠 · 远 | 41.49 / 12.48 / 10.16 | 40.85 / 12.27 / 8.55 | 48.29 / 12.01 / 8.83 | 47.05 / 10.05 / 8.49 |
| 游荡者 · 近 | 58.07 / 17.47 / 14.08 | 56.59 / 17.00 / 11.70 | 65.56 / 16.31 / 12.45 | 65.56 / 14.01 / 11.86 |
| 游荡者 · 远 | 54.84 / 16.49 / 13.29 | 53.44 / 16.05 / 11.05 | 62.13 / 15.46 / 11.80 | 62.13 / 13.28 / 11.24 |
| 术士 · 近 | 58.58 / 17.62 / 13.91 | 55.91 / 16.79 / 11.31 | 68.09 / 16.94 / 12.88 | 67.80 / 14.49 / 12.19 |
| 术士 · 远 | 60.16 / 18.09 / 14.29 | 57.43 / 17.25 / 11.62 | 69.82 / 17.37 / 13.20 | 69.51 / 14.85 / 12.49 |
| 魔契师 · 近 | 65.56 / 19.72 / 15.17 | 60.97 / 18.31 / 12.04 | 82.80 / 20.60 / 15.08 | 79.41 / 16.97 / 13.71 |
| 魔契师 · 远 | 47.14 / 14.18 / 10.97 | 44.08 / 13.24 / 8.76 | 59.89 / 14.90 / 10.99 | 57.88 / 12.37 / 10.07 |
| 法师 · 近 | 54.19 / 16.30 / 12.43 | 49.77 / 14.95 / 9.87 | 66.22 / 16.47 / 12.42 | 65.41 / 13.98 / 11.67 |
| 法师 · 远 | 52.84 / 15.89 / 12.12 | 48.54 / 14.58 / 9.63 | 64.41 / 16.02 / 12.10 | 63.71 / 13.61 / 11.38 |
| 奇械师 · 近 | 42.34 / 12.73 / 9.61 | 38.65 / 11.61 / 7.47 | 51.92 / 12.92 / 9.56 | 50.31 / 10.75 / 8.79 |
| 奇械师 · 远 | 36.65 / 11.02 / 8.32 | 33.45 / 10.05 / 6.46 | 44.60 / 11.09 / 8.23 | 43.31 / 9.25 / 7.58 |

### 高难目标上的实际首轮对照

下表各格为 **近距 / 远程**，单位为高难目标 HP 的百分比。每格取本次另行验证过的较高首轮入口，包含可用的每日资源和受控生物在首个战斗轮的合法行动。首轮榜仅用于对照，仍有未纳入的专门爆发构筑。最后一轮的延迟伤害不能提前借给首轮。

| 职业 | 17 级 | 18 级 | 19 级 | 20 级 |
|---|---:|---:|---:|---:|
| 野蛮人 | 9.53 / 8.38 | 7.74 / 6.70 | 9.51 / 8.20 | 9.94 / 9.09 |
| 吟游诗人 | 15.11 / 26.09 | 12.02 / 23.16 | 16.14 / 19.92 | 14.81 / 18.96 |
| 牧师 | 10.23 / 9.65 | 8.19 / 7.56 | 7.55 / 6.72 | 6.93 / 6.18 |
| 德鲁伊 | 9.30 / 10.88 | 7.29 / 8.72 | 6.83 / 8.03 | 6.51 / 7.38 |
| 战士 | 20.91 / 18.36 | 17.33 / 15.08 | 17.14 / 15.59 | 20.13 / 18.44 |
| 武僧 | 12.59 / 8.32 | 9.77 / 6.50 | 11.11 / 7.98 | 13.01 / 9.20 |
| 圣武士 | 9.16 / 7.89 | 7.20 / 6.20 | 12.00 / 8.22 | 11.01 / 7.54 |
| 游侠 | 8.88 / 10.16 | 7.37 / 8.55 | 7.30 / 8.83 | 8.09 / 8.49 |
| 游荡者 | 14.08 / 13.29 | 11.70 / 11.05 | 12.45 / 11.80 | 13.45 / 12.74 |
| 术士 | 15.11 / 26.96 | 12.02 / 23.91 | 16.14 / 20.59 | 14.81 / 19.60 |
| 魔契师 | 20.10 / 16.95 | 16.27 / 13.77 | 19.00 / 15.75 | 17.57 / 14.60 |
| 法师 | 15.11 / 26.09 | 12.02 / 23.16 | 16.14 / 19.92 | 14.81 / 18.96 |
| 奇械师 | 8.90 / 8.23 | 7.48 / 6.98 | 9.36 / 7.74 | 8.91 / 7.37 |

20 级游荡者近距常规攻击在高难目标上是 65.56 / 553 = 11.86%。原本失手时，英勇战斗之恩惠能改为普通命中，改用幸运一击才带来重击的增量。计入失败概率后，该次首轮为 **74.38 / 553 = 13.45%**。远程同理，从 11.24% 到 12.74%。17–19 级这条定点路线的已测首轮与同路线高难三轮均值一致。20 级战士近距的对应值则从 **11.52% 到 20.13%**（如潮）。因此爆发栏应同时记同目标上的实际首轮和额外爆发能增加多少。

## 敏感性和复核

- 加严到 **持续保持 60 尺**，替换 20 尺投掷、30 尺巫咒等不够远的部分。武僧另选学武器、箭术和巨武器大师的长弓配置，不能给长弓加 d12 武艺骰或以弓打震慑拳。17／18／19／20 级为 **6.66／6.19／7.35／7.24%**。这组是独立的射程对照，同一角色不能临场改专长。
- 把攻击型角色的 19 级恩惠改成不直接增加伤害的选择，沿用其他动作和装备，常规样本中 20 级的最低值变为近距 **7.47%**、远程 **6.46%**。敌人对震慑免疫、用传抗改豁免成功、强制游荡者移动、打破专注，均需另算。对元素、召唤或武器伤害的具体抗性也应在实名目标上复测。
- 还独立用逐骰模拟复核了四个关键格，每格 60,000 次三轮交战，另算逐结果截断过杀。奇械师近／远两格的解析 DPR 为 50.31／43.31，模拟为 50.35／43.35；游侠、武僧的追加资源最低样本解析为 55.76／33.77，模拟为 55.75／33.76。四格在本次抽样中都没有因血量截断改变档位。另对炮台式微元素群射线每级模拟 60,000 场，17–20 级截断过杀后约为 27.60%、25.80%、26.95%、22.07%，对应 S、S、S、S-。命中传播、重击、后续震慑优势及恩惠触发均按攻击顺序计算。

本次依据 5etools-src 的 XPHB、EFA、TCE、XGE、FRHoF、XDMG、XMM 数据核实底盘、法术、祈唤、物品和目标，资源基线为 `2512db75e`。牧师和游侠等样本中的「一次命中」「豁免后伤害」均有具体触发窗口。召唤物用自己的行动，主人恩惠只修正主人掷的攻击。天界和龙灵的构筑分别需要 500 GP 对应材料，构装需要 400 GP 对应材料，均可重复使用。[职业资料](../../5etools-src/data/class) · [EFA 奇械师](../../DND5e_chm/艾伯伦：奇械锻炉/第一章/奇械师.htm) · [游荡者原文](../../DND5e_chm/玩家手册2024/角色职业/游荡者/游荡者.htm) · [传奇恩惠专长](../../DND5e_chm/玩家手册2024/专长/传奇恩惠专长.htm) · [修订法术](../../5etools-src/data/spells/spells-xphb.json) · [咒火与灾厄之刃](../../5etools-src/data/spells/spells-frhof.json) · [召唤物数据卡](../../5etools-src/data/bestiary/bestiary-xphb.json)

<details>
<summary>展开可复算的 Python 底稿</summary>

从仓库根目录运行下方代码。它仅读取本地 XMM 与项目的命中／豁免计算函数，按行输出等级、职业、距离、常规路线、DPR、持续占比、同路高难占比、加码持续占比、加码同路高难占比、已测首轮占比及所选路线。

```python
"""Replays the November 2026 T4 single-target case study from the repository root."""
from collections import defaultdict
from dataclasses import dataclass, replace
from functools import lru_cache
import json
from pathlib import Path
from statistics import median
import sys
sys.path.insert(0, str(Path.cwd()))
from dpr.core.calculator import hit_and_crit_chance, save_fail_chance
from dpr.core.model import AttackEvent
from dpr.core.reference import LEVEL_REFERENCES


def targets():
    monsters = json.loads(Path('5etools-src/data/bestiary/bestiary-xmm.json').read_text(encoding='utf-8'))['monster']
    groups = defaultdict(list)
    for m in monsters:
        if m.get('source') == 'XMM':
            cr = m['cr']
            groups[cr['cr'] if isinstance(cr,dict) else cr].append(m)
    out = {}
    for lv in range(17,21):
        ref = LEVEL_REFERENCES[lv]
        for mode, cr in [('S',ref.close_sustained_cr),('H',ref.close_burst_cr)]:
            g = groups[cr]
            armor = [m['ac'][0] for m in g]
            out[lv,mode] = (median(m['hp']['average'] for m in g),
                median(a if isinstance(a,int) else a['ac'] for a in armor),
                {k:median(int(m.get('save',{}).get(k,(m[k]-10)//2)) for m in g)
                 for k in ('str','dex','con','int','wis','cha')})
    return out


TARGET = targets()


@lru_cache(None)
def chances(ac, bonus, edge, crit=20):
    event = AttackEvent(name='single roll', count=1, attack_bonus=bonus, target_ac=ac, crit_min=crit)
    hit, critical = hit_and_crit_chance(event)
    return 1-(1-hit)**edge, 1-(1-critical)**edge


@dataclass(frozen=True)
class Atk:
    dice: float
    flat: float = 0
    bonus: int = 11
    advantage: bool = False
    mastery: str = ''
    graze: float = 0
    crit: int = 20
    sneak: float = 0
    stun: bool = False
    no_adv: bool = False
    hew: float = 0


@dataclass
class Round:
    attacks: list
    other: float = 0


def routine(turns, ac, *, boon=False, elf=False, stun_fail=0):
    # State between turns retains only Vex/Studied Attacks on this same target.
    carry = {False:1.0}
    output = []
    for turn in turns:
        states = {(v,boon,False,False,False,False):p for v,p in carry.items()}
        damage = turn.other
        for a in turn.attacks:
            nxt = defaultdict(float)
            for (token, available, attempted, stunned, next_stun_adv, crit_seen), p in states.items():
                edge = 1 if a.no_adv or not (a.advantage or token or stunned or next_stun_adv) else (3 if elf else 2)
                hit, critical = chances(ac,a.bonus,edge,a.crit)
                dice = a.dice + (a.hew if crit_seen else 0)
                for chance, landed, iscrit, spend in (
                    (critical,True,True,False),(hit-critical,True,False,False),
                    (1-hit,available,False,available)):
                    if chance <= 0: continue
                    amount = (dice+a.sneak)*(1+iscrit)+a.flat if landed else a.graze
                    w = p*chance
                    damage += w*amount
                    new_token = (a.mastery=='vex' and landed) or (a.mastery=='studied' and not landed)
                    base = new_token, available and not spend
                    if a.stun and landed and not attempted:
                        nxt[(*base,True,True,False,iscrit)] += w*stun_fail
                        nxt[(*base,True,False,True,iscrit)] += w*(1-stun_fail)
                    else:
                        nxt[(*base,attempted,stunned,False,iscrit)] += w
            states = nxt
        carry = defaultdict(float)
        for state,p in states.items(): carry[state[0]] += p
        assert abs(sum(carry.values())-1)<1e-9
        output.append(damage)
    return tuple(output)


def cases(lv, mode, combat_boon=True):
    hp, ac, saves = TARGET[lv,mode]
    epic = lv >= 19 and combat_boon
    cases = defaultdict(dict)
    two = lv >= 19
    def put(cls,side,name,turns,*,elf=False,stun_dc=None):
        cases[cls,side][name] = routine(turns,ac,boon=epic,elf=elf,
            stun_fail=save_fail_chance(stun_dc,saves['con']) if stun_dc else 0)
    def atk(d,f=0,b=11,**kw): return Atk(d,f,b,**kw)
    def companion(d,f,b=11,n=1):
        h,c=chances(ac,b,1)
        return n*(h*(d+f)+c*d)
    def save(d,ability,dc=19,half=True):
        p=save_fail_chance(dc,saves[ability])
        return p*d+(1-p)*(d/2-.25) if half else p*d
    def triple(seq): return [Round(list(seq)) for _ in range(3)]
    # Primary scores are 20; the Barbarian and Monk increase to 24/25 at 20.
    physical = 7 if lv==20 else 5
    # Barbarian uses Reckless, Rage, GWM/PAM, and in the throw configuration
    # the Light attack, Nick, Dual Wielder and the TCE Two-Weapon Fighting style.
    for side in ['近','远']:
        base=atk(5.5 if side=='近' else 3.5,physical+4+(6 if side=='近' else 0),
                 6+physical,advantage=True,graze=physical if side=='近' else 0)
        for use_brutal in [False,True]:
            turns=[]
            for i in range(3):
                seq=[base]*2
                if side=='近':
                    if i: seq.append(atk(2.5,physical+4,6+physical,advantage=True,
                                          graze=physical,hew=3))
                else:
                    seq.append(replace(base,dice=2.5))
                    if i: seq.append(base)
                if use_brutal: seq[-1]=replace(seq[-1],dice=seq[-1].dice+11,no_adv=True)
                turns.append(Round(seq))
            name=('怒长柄' if side=='近' else '怒投四轻')+('蛮击' if use_brutal else '')
            put('野蛮人',side,name,turns)
    jav=atk(3.5,physical+4,6+physical,advantage=True)
    put('野蛮人','远','30尺标枪',triple([jav,replace(jav,dice=14.5,no_adv=True)]))
    # Warrior. Studied is carried after a final miss. Heavy weapon mastery
    # adds PB to Attack-action hits; PAM/Hew BA receives no PB.
    for side in ['近','远']:
        n=4 if lv==20 else 3
        base=atk(5.8 if side=='近' else 5.5,11,11 if side=='近' else 13,
                 mastery='studied',graze=5 if side=='近' else 0)
        for surge in [0,1]:
            turns=[]
            for i in range(3):
                seq=[base]*(n*(2 if surge and i==0 else 1))
                if side=='近':seq.append(atk(3.25,5,mastery='studied',graze=5,hew=2.55))
                turns.append(Round(seq))
            put('战士',side,('长柄' if side=='近' else '重弩')+('如潮' if surge else '常态'),turns,elf=side=='远')
    # Monk: Nick dagger uses a d12, Flurry gives three unarmed strikes.
    # On a successful stun save only the next attack gets advantage.
    for side in ['近','远']:
        n=6 if side=='近' else 4
        hit=atk(6.5,physical,6+physical,stun=True)
        put('武僧',side,'匕震连击' if side=='近' else '投匕震慑',triple([hit]*n),
            elf=True, stun_dc=8+6+(5 if lv==20 else 3))
        put('武僧',side,'无震慑',triple([replace(hit,stun=False)]*n))
    # Ranger: mark grants Advantage from level 17. R1 BA is already used.
    mark=5.5 if lv==20 else 3.5
    for side in ['近','远']:
        turns=[]
        for i in range(3):
            if side=='近':
                seq=[atk(3.5+mark,5,advantage=True)]*3
                if i:seq.append(atk(4.5+mark,5,advantage=True))
            else: seq=[atk(5.5+mark,11,13,advantage=True)]*2
            turns.append(Round(seq))
        put('游侠',side,'印记双持' if side=='近' else '印记重弩',turns,elf=True)
    # Paladin: two masteries, one TWF style, two weapons, separate BAs.
    # At 17/18 there is one level-5 slot a day; two repeated fights can
    # both afford Spirit Shroud at 3; at 19/20 both can afford level 5.
    for side in ['近','远']:
        for shroud in ([False,True] if side=='近' else [False]):
            turns=[]
            for i in range(3):
                ss=4.5*(2 if two else 1) if shroud else 0
                favor=2.5 if (not shroud or i>=1) else 0
                main=atk(3.5+4.5+ss+favor,5,mastery='vex')
                nickel=replace(main,dice=main.dice-(1 if side=='远' else 0),mastery='')
                seq=[main,main,nickel]
                if i>=(2 if shroud else 1):seq.append(main)
                turns.append(Round(seq))
            put('圣武士',side,('环绕神恩' if shroud else '神恩')+('双持' if side=='近' else '投掷'),turns)
    # Rogue: one spell weapon attack with Steady Aim. Elf, Dexterity
    # and Intelligence both 20; no purchased advantage or second Sneak.
    sa=3.5*(10 if lv>=19 else 9)
    for side,d in [('近',4.5+13.5),('远',4.5+10.5)]:
        put('游荡者',side,'稳瞄轰雷' if side=='近' else '稳瞄克敌',
            triple([atk(d,5,advantage=True,sneak=sa)]),elf=True)

    # One pre-existing EFA homunculus (100 gp, created with a 5th slot on a
    # previous day); today's spell-storing item holds Haste. R1 ally Hastes
    # owner after their turn; R2/3 ally has its own Force Strike. These
    # attacks are not the owner's rolls and do not receive the owner's boon.
    pet=companion(3.5,5)
    construct=companion(4.5,8,n=2)
    for side in ['近','远']:
        if side=='近':
            # R1 light Flame Tongue quarterstaff, R2 Shillelagh as BA.
            blade=atk(7+7+13.5,5)
            haste_weapon=atk(7+7,5)
        else:
            blade=atk(4.5+10.5,7,13)
            haste_weapon=atk(4.5,5,11) # Dex 16 and +2 crossbow
        put('奇械师',side,'构装造物加速',[
            Round([],construct),
            Round([blade,haste_weapon],construct+pet),Round([blade,haste_weapon],construct+pet)])
        if two:
            # Bigby's attack is the caster's. Belt of Hill Giant Strength
            # makes STR +5 even when there is no free BA for Shillelagh.
            spellhand=atk(22.5)
            if side=='近': blade,haste_weapon=atk(4.5+7+13.5,5),atk(4.5+7,5)
            put('奇械师',side,'魔手造物加速',[Round([spellhand]),
                Round([spellhand,blade,haste_weapon],pet),Round([spellhand,blade,haste_weapon],pet)])

    # Reach-sensitive cantrip witnesses. MI (Wizard): True Strike uses its
    # spell stat; BB/GFB use weapon stat or the legal Shillelagh substitution.
    # No optional movement damage or second GFB target is credited.
    for cls in ['吟游诗人','牧师','德鲁伊','术士','法师','奇械师']:
        rider=9 if cls in ('牧师','德鲁伊') else 0
        put(cls,'近','橡棍刀法',triple([atk(7+13.5+rider,5)]))
        put(cls,'远','克敌弩',triple([atk((5.5 if rider else 4.5)+10.5+rider,5)]))
        if cls in ('法师','术士','奇械师'):
            put(cls,'远','火焰箭',triple([atk(22)]))

    # Active concentration + ordinary cantrip, and optional two extra
    # slotted attacks. Each full caster can fund 8th + 6th + 5th twice
    # in a day via the 9th/7th higher slots on the other encounter.
    for cls in ['吟游诗人','法师']:
        rays5=[atk(7+27)]*6
        rays6=[atk(7+27)]*7
        put(cls,'近','微元素射线',[Round([]),Round(rays6),Round(rays5)])
    for cls in ['吟游诗人','牧师','德鲁伊']:
        near_dice=40.5 if cls!='牧师' else 36
        tick=save(near_dice,'wis')
        weapon=atk(7+13.5+(9 if cls!='吟游诗人' else 0),5)
        put(cls,'近','近身光环刀法',[Round([],tick),Round([weapon],tick),Round([weapon],tick)])
        if cls=='德鲁伊':
            blast6=save(45,'con');blast5=save(40.5,'con')
        elif cls=='牧师':
            blast6=save(49,'con');blast5=save(35,'dex')
        else:
            blast6=save(49,'con');blast5=save(35,'dex')
        # Harm separately reduces the target's HP maximum (minimum 1); only
        # the actual damage is included here. No plant vulnerability assumed.
        put(cls,'近','近身光环法术',[Round([],tick),Round([],tick+blast6),Round([],tick+blast5)])
        if cls!='德鲁伊':
            light=save(45.5,'dex')  # level 8, 7d12, one delivery each round
            put(cls,'远','天界光柱法术',[Round([],light),Round([],light+blast6),Round([],light+blast5)])
            ranged=atk((5.5 if cls=='牧师' else 4.5)+10.5+(9 if cls=='牧师' else 0),5)
            put(cls,'远','天界光柱克敌',[Round([],light),Round([ranged],light),Round([ranged],light)])
        else:
            web=companion(5.5,11,n=4)
            put(cls,'远','巨虫法术',[Round([],web),Round([],web+blast6),Round([],web+blast5)])
            put(cls,'远','巨虫克敌',[Round([],web),Round([atk(5.5+10.5+9,5)],web),Round([atk(5.5+10.5+9,5)],web)])
    for cls in ['法师','术士','吟游诗人']:
        innate=cls=='术士'
        fist=atk(49.5,advantage=innate)
        put(cls,'远','魔手咒火',[Round([fist]),Round([fist]+[atk(11,advantage=innate)]*6),
                                  Round([fist]+[atk(11,advantage=innate)]*5)])
        put(cls,'远','魔手火箭',[Round([fist]),Round([fist,atk(22,advantage=innate)]),
                                Round([fist,atk(22,advantage=innate)])])
    # R1 BA Flame Blade; R2/R3 quicken a ranged spell with Spell Sniper.
    # R1 primary and subsequent attacks are ongoing Magic actions, not casts.
    fb=atk(31.5,5)
    put('术士','近','火焰刀瞬发',[Round([fb]),Round([fb]+[atk(11)]*6),Round([fb]+[atk(11)]*5)])
    put('术士','近','火焰刀天生术法',[Round([fb]),Round([replace(fb,advantage=True)]),
                             Round([replace(fb,advantage=True)]+[atk(11,advantage=True)]*6)])
    # Warlock: four pact slots per short rest; one ongoing spell and at
    # most one Eldritch Smite per fight. Consumers don't mix Hex and Shroud.
    for side in ['近','远']:
        rider=9 if side=='近' else 3.5
        put('魔契师',side,'环绕魔能爆' if side=='近' else '脆弱魔能爆',
            triple([atk(5.5+rider,5)]*4))
    # Expend one pact slot per combat to cast a spell; keep the others as
    # finite resource pressure or separate impact. Agonizing EB is always available.
    put('魔契师','远','苦痛魔能爆',triple([atk(5.5,5)]*4))

    # The necklace has at least four beads (1d6+3). A separate rare Artificer
    # plan provides it without a loot assumption. A homunculus with hands can
    # use one bead each R2/R3 in each of two encounters while it maintains Haste.
    for side in ['近','远']:
        bead=save(28,'dex',15)
        for name,values in list(cases['奇械师',side].items()):
            if '造物加速' in name:
                cases['奇械师',side][name+'火球珠']=(values[0],values[1]-pet+bead,values[2]-pet+bead)

    # For the close-side summoner the hero really needs 5 feet for their
    # own BB weapon sequence. R1 is spent on summoning plus BA Shillelagh.
    for cls in ['牧师','吟游诗人','德鲁伊','法师']:
        dragon = cls=='法师'
        servant = (companion(3.5,12,n=4)+save(7,'dex') if dragon else
                   companion(5.5,11,n=4) if cls=='德鲁伊' else companion(7,10,n=4))
        body_rider=9 if cls in ('牧师','德鲁伊') else 0
        blade=atk(7+13.5+body_rider,5)
        put(cls,'近','龙灵刀法' if dragon else '巨虫刀法' if cls=='德鲁伊' else '天使刀法',
            [Round([],servant),Round([blade],servant),Round([blade],servant)])
        if cls in ('牧师','吟游诗人'):
            put(cls,'远','天使法术',[Round([],servant),Round([],servant+save(49,'con')),
                                   Round([],servant+save(35,'dex'))])
            bow=atk((5.5 if body_rider else 4.5)+10.5+body_rider,5)
            put(cls,'远','天使克敌',[Round([],servant),Round([bow],servant),Round([bow],servant)])
    # Warlock's Maddening Hex spends BA while the victim remains within 30 ft.
    hex3=cases['魔契师','远']['脆弱魔能爆']
    cases['魔契师','远']['癫狂咒缚']=(hex3[0],hex3[1]+5,hex3[2]+5)
    # Pact blade (Thirsting + Devouring Blade) with a pre-bonded +1 glaive,
    # +6 GWM only on Attack-action hits. Lifedrinker and optional Smite
    # trigger on first hit; crit doubles the rider. No free prone assumed.
    for smite in [False,True]:
        turns=[]
        for i in range(3):
            main=atk(5.5+9,12,12)
            seq=[main]*3
            if i: seq.append(atk(2.5+9,6,12,hew=3))
            turns.append(Round(seq))
        base_seq=routine(turns,ac,boon=epic)
        final=[]
        for i,(v,turn) in enumerate(zip(base_seq,turns)):
            h,c=chances(ac,12,1); n=len(turn.attacks)
            # Boon converts the first miss; all initial attacks are same accuracy.
            triggered=1 if epic else 1-(1-h)**n
            first_crit=c if epic else triggered*c/h
            rider=3.5+(27 if smite and i==0 else 0)
            final.append(v+(triggered+first_crit)*rider)
        cases['魔契师','近']['契刃环绕'+('斩' if smite else '')]=tuple(final)
    # Rangers can cast this 5th-level spell twice per LR at 19+, with no
    # Hunter's Mark concentration. Its BA attacks don't receive GWM's PB.
    if two:
        main=atk(5.5,11,13); extra=atk(5.5,5,13)
        put('游侠','远','迅捷箭袋',triple([main,main,extra,extra]),elf=True)
    # Woodland Beings uses one moving aura contact per round, not two guaranteed ticks.
    tick=save(27 if two else 22.5,'wis',17)  # Dex 20, Wisdom 16; DC 17
    rmain=atk(3.5,5,mastery='vex'); rnick=replace(rmain,mastery='')
    put('游侠','近','林地双持',[Round([],tick),Round([rmain,rmain,rnick,rmain],tick),
                          Round([rmain,rmain,rnick,rmain],tick)],elf=True)
    # A Paladin's radiant rider applies to thrown Melee weapons, and so does
    # Searing Smite. Cast once, on R2's first hit. R1 Divine Favor, R3 BA
    # is available for Dual Wielder. Budget is one 4th (5th at 19+) and one 1st.
    # A new turn of the burning target takes damage before the CON save.
    for side in ['近','远']:
        turns=[]
        main=atk(3.5+4.5+2.5,5,mastery='vex')
        nick=replace(main,dice=main.dice-(1 if side=='远' else 0),mastery='')
        for i in range(3):
            turns.append(Round([main,main,nick]+([main] if i==2 else [])))
        # Exact first-hit chance/crit, conditioning R2 on the Vex state left by R1.
        # Accumulate the hit rider by differencing a copy of the same exact chain.
        # R1 ends with Nick, so it leaves no Vex. Before the first hit
        # in R2 there is no Vex either; the first miss is converted at 19+.
        h,c=chances(ac,11,1)
        trig=1 if epic else 1-(1-h)**3
        crit=c if epic else trig*c/h
        raw=routine(turns,ac,boon=epic)
        die=3.5*(5 if two else 4)
        q=save_fail_chance(17,saves['con']) # Charisma 16, Paladin DC 17
        cases['圣武士',side]['灼斩神恩'+('双持' if side=='近' else '飞斧')]=(
            raw[0],raw[1]+(2*trig+crit)*die,raw[2]+trig*q*die)
    # Improved Pact Weapon (XGE) conjures a +1 longbow. No external
    # enchanted bow; no prone from ranged Smite. Four pact slots fund
    # two identical Hex + one-Smited fights. Hex can be cast with one
    # slot the same turn as Eldritch Smite: the latter does not cast a spell.
    for smite in [False,True]:
        arrows=[atk(4.5+3.5,12,12)]*3
        base=routine(triple(arrows),ac,boon=epic)
        h,c=chances(ac,12,1)
        trig=1 if epic else 1-(1-h)**3
        firstcrit=c if epic else trig*c/h
        cases['魔契师','远']['强化契弓'+('斩' if smite else '')]=tuple(
            v+(trig+firstcrit)*(3.5+(27 if smite and r==0 else 0))+(5 if r else 0)
            for r,v in enumerate(base))
    # Thorns trigger only after a successful hit. On R1 the BA marks;
    # a 4th/3rd slot (5th/4th at 19+) funds R2/R3. Normal hits retain
    # HM and GWM; the separate save/damage dice never crit.
    aim=cases['游侠','远']['印记重弩']
    h,_=chances(ac,13,3)
    trigger=1.0 if epic else 1-(1-h)**2
    counts=(5,4) if two else (4,3)
    cases['游侠','远']['印记棘雹']=(
        aim[0],aim[1]+trigger*save(counts[0]*5.5,'dex',17),
        aim[2]+trigger*save(counts[1]*5.5,'dex',17))
    # At 19 and 20 there are two level-5 slots for two celestial summons.
    # At other levels a same-hour second encounter is a conditional comparison.
    if two:
        bowpet=companion(7,7,b=9,n=2) # Cha 16, 2d6+2+5
        for side in ['近','远']:
            main=atk(3.5+4.5+2.5,5,mastery='vex')
            nickel=replace(main,dice=main.dice-(1 if side=='远' else 0),mastery='')
            put('圣武士',side,'天使神恩',[Round([],bowpet),
                 Round([main,main,nickel],bowpet),Round([main,main,nickel,main],bowpet)])
    # Extra ongoing sorcerer options. The weapon used for True Strike is a
    # real staff rather than the summoned Flame Blade. A staff in the other
    # hand is one-handed during Flame Blade; no extra Bonus Action exists.
    for cls in ['法师','术士','吟游诗人']:
        innate=cls=='术士'
        fist=atk(49.5,advantage=innate)
        blade=atk(4.5+10.5,5,advantage=True) if innate else atk(7+13.5,5)
        put(cls,'近','魔手近身刀法',[Round([fist]),Round([fist,blade]),Round([fist,blade])])
    put('术士','近','火焰刀常续',[Round([fb]),Round([replace(fb,advantage=True)]),
                         Round([replace(fb,advantage=True),atk(3.5+10.5,5,advantage=True)])])
    # No speech from the homunculus is needed for the elemental: the owner
    # activates the Earth stone or Air censer, one plan in each fight.
    # Both XMM stat blocks can make two +8 attacks for 2d8+5, without concentration.
    elem=companion(9,5,b=8,n=2)
    for side in ['近','远']:
        true=atk(7+7+13.5,5) if side=='近' else atk(4.5+10.5,7,13)
        swift=atk(7+7,5) if side=='近' else atk(4.5,5,11)
        put('奇械师',side,'元素构装加速',[
            Round([],elem),Round([swift],elem+construct+pet),
            Round([true,swift],elem+construct+pet)])
        if two:
            fist=atk(22.5)
            put('奇械师',side,'元素魔手加速',[
                Round([],elem),Round([fist,swift],elem+pet),
                Round([fist,true,swift],elem+pet)])
    for cls in ['法师','吟游诗人']:
        dragon=companion(3.5,12,n=4)+save(7,'dex')
        put(cls,'远','龙灵火箭',[Round([],dragon),Round([atk(22)],dragon),Round([atk(22)],dragon)])
    # Class-made +2 Wand of the War Mage applies only to the caster's fist.
    # Melee has a one-handed Flame Tongue staff when holding the wand. At
    # range fire the crossbow after stowing the wand on R2, before drawing
    # it on R3. Consequently the R3 BA fist follows both ranged attacks.
    if two:
        fist=atk(22.5,0,13)
        for side in ['近','远']:
            if side=='近':
                blade,swift=atk(3.5+7+13.5,5),atk(3.5+7,5)
                withwand=[Round([fist]),Round([blade,swift,fist],pet),Round([blade,swift,fist],pet)]
            else:
                blade,swift=atk(4.5+10.5,7,13),atk(4.5,5,11)
                withwand=[Round([fist]),Round([fist,blade,swift],pet),Round([blade,swift,fist],pet)]
            put('奇械师',side,'战法师魔杖加速',withwand)
            bead=save(28,'dex',15)
            a=cases['奇械师',side]['战法师魔杖加速']
            cases['奇械师',side]['战法师魔杖加速火球珠']=(a[0],a[1]-pet+bead,a[2]-pet+bead)
    return cases




# Per encounter the sustained loop can pay for a persistent spell and/or
# repeatedly usable class resources. Two fights fit the same long-rest pool.
# Rows below additionally spend one-shot resources in a three-round window.
SHORT_WINDOW = {
    '长柄如潮','重弩如潮','微元素射线','近身光环法术','天界光柱法术','天使法术','巨虫法术',
    '魔手咒火','火焰刀瞬发','火焰刀天生术法','契刃环绕斩','强化契弓斩','印记棘雹',
    '灼斩神恩双持','灼斩神恩飞斧','构装造物加速火球珠','魔手造物加速火球珠','战法师魔杖加速火球珠'
}


def cold_witness(cls,side,lv,baseline,name):
    """First-round witnesses on the High target; no claim of nova optimization."""
    hp,ac,saves=TARGET[lv,'H']
    epic=lv>=19
    options={name:baseline}
    def shot(seq,flat=0,elf=False):
        return routine([Round(seq,flat)],ac,boon=epic,elf=elf)[0]
    def half(d,ability,dc=19):
        p=save_fail_chance(dc,saves[ability]);return p*d+(1-p)*(d/2-.25)
    if cls=='游荡者' and lv==20:
        h,c=chances(ac,11,3)
        # A failed roll would otherwise become a regular hit via Combat Prowess.
        options['幸运一击']=baseline+(1-h)*((18 if side=='近' else 15)+35)
    if cls in ('吟游诗人','法师','术士','魔契师'):
        if side=='远' and cls!='魔契师':
            options['流星爆一目标']=half(140,'dex',20 if cls=='术士' else 19)
        if side=='近':
            seq=[Atk(35,crit=18)]*2+[Atk(15,5)]
            options['灾厄之刃加克敌']=shot(seq)
    if cls=='奇械师':
        bead=half(28,'dex',15)
        seq=[Atk(4.5+7+13.5,5)] if side=='近' else [Atk(4.5+10.5,7,13)]
        options['亲攻加火球珠']=shot(seq,bead)
    if cls=='牧师' and side=='近':
        options['近身致伤术']=half(55,'con')
    if cls in ('牧师','德鲁伊') and side=='远':
        options['重伤术' if cls=='牧师' else '枯萎术']=half(49 if cls=='牧师' else 58.5,'con')
    best=max(options,key=options.get)
    return options[best],best


def at_sixty(lv,mode,primary):
    """Replace the 20/30-ft delivery for the four sides that lose it."""
    hp,ac,saves=TARGET[lv,mode];epic=lv>=19;mod=7 if lv==20 else 5
    allr=cases(lv,mode)
    # Other ranged test routes function at 60 ft (companions can advance).
    vals={cls:sum(allr[cls,'远'][name])/3 for cls,name in primary.items()}
    # Daggers and handaxes have disadvantage at 60; Reckless cancels it.
    # No Brutal Strike on long-range throws. No Vex is carried as a new
    # source of Advantage when that advantage already cancels Disadvantage.
    axe=Atk(3.5,mod+4,6+mod);dag=replace(axe,dice=2.5)
    vals['野蛮人']=sum(routine([Round([axe,axe,dag]),Round([axe,axe,dag,axe]),
        Round([axe,axe,dag,axe])],ac,boon=epic))/3
    # Separate martial bow build: Martial Weapon Training, Archery via
    # Fighting Initiate, GWM, Dex 20; no Monk die or Stun with the bow.
    bow=Atk(4.5,mod+6,8+mod)
    vals['武僧']=sum(routine([Round([bow]*2) for _ in range(3)],ac,boon=epic))/3
    # Paladin: Archery, GWM and Divine Favor; no Radiant Strikes on a Longbow.
    bow=Atk(4.5+2.5,11,13)
    vals['圣武士']=sum(routine([Round([bow]*2) for _ in range(3)],ac,boon=epic))/3
    if lv>=19:
        spirit=sum(chances(ac,9,1)[i]*v for i,v in [(0,28),(1,14)])
        combo=routine([Round([],spirit),Round([bow]*2,spirit),Round([bow]*2,spirit)],ac,boon=epic)
        vals['圣武士']=max(vals['圣武士'],sum(combo)/3)
    # Hex continues; Maddening Hex requires the cursed target within 30 feet.
    vals['魔契师']=sum(allr['魔契师','远']['强化契弓'])/3-10/3
    return vals

if __name__ == '__main__':
    from statistics import mean
    for level in range(17,21):
        moderate,hard=cases(level,'S'),cases(level,'H')
        for (cls,side),options in sorted(moderate.items()):
            eligible=[n for n in options if n not in SHORT_WINDOW]
            name=max(eligible,key=lambda n:mean(options[n]))
            extra=max(options,key=lambda n:mean(options[n]))
            high=hard[cls,side]
            first_name=max(high,key=lambda n:high[n][0])
            first,first_name=cold_witness(cls,side,level,high[first_name][0],first_name)
            hp=TARGET[level,'S'][0]; high_hp=TARGET[level,'H'][0]
            value=mean(options[name])
            print(level,cls,side,name,*(f'{v:.4f}' for v in (value,100*value/hp,
                  100*mean(high[name])/high_hp,100*mean(options[extra])/hp,
                  100*mean(high[extra])/high_hp,100*first/high_hp)),
                  extra,first_name,sep='\t')
```

</details>
