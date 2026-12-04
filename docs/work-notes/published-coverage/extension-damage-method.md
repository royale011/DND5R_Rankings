# 扩展职业的六项 DPR

> 本文记录当时的试评。标有“旧档”或“旧路径”的链接说明原材料的位置与留存状态，现行结果见[公开数值索引](../../../data/strength/score-tables/README.md)。

各职业沿用官方 `dpr-v2.3` 的逐级 High 遭遇、三目标范围题、手段作用距离、命中与豁免、按剩余 HP 截断、两场持续资源预算及动作机会成本。常态、本人的额外资源、其他构筑、物品、一名队友、多人支援与预部署可用性使用同一套分布。给正式评测查档的是各固定构筑份额加权后的有效削血百分比。原始伤害、实际已备选择、本人和部署的贡献保留到逐级分项，供综合权重调整。[官方定稿数值（旧档）](../damage-source-rebuild/historical-materials.md#archive-4f61dfa7b090) · [原版计算](../../../dpr/resource_matrix/engine.py) · [现行档线](../../../dpr/resource_matrix/rank_bands.py)

## 测量范围

23 个扩展本职和其出版子职、具名分支共 116 个身份。原书逐级有 12,480 格，开放关联书增加 2,040 格，秘法枪手单换 *Flawed Reconstruction* 增加 120 格。每一格均有近距或远程的持续、爆发、范围之一。中土六职及子职到 10 级，2015 UA 先发游侠及三条灵径到 5 级。TCE 协力者沿用实际合格的生物底稿、属性、武器和施法路线。每份角色卡在六项间共享已选的装备习惯、法术与能力。[角色来源](extension_damage_sources.py) · [同书范围](books.py)

远程单体区分二十尺与六十尺。投出实物后失去该实物上的加成，短射程、长距劣势和后备武器各自结算。近距单体爆发截止于本人的这个回合。魔卫、拟像、驯兽同伴、可被命令的盟友分别按自己的先攻、主人下令或队友反应进入实际窗口。一天一次的攻击手段在本人追加资源中可用，常态持续需在两场分别付得起预算。范围能力按对同一组敌人所放弃的主动作、附赠、单击或部署的原有攻击计价。额外伤害来自召唤或队友时保留其来源。

先发游侠必须实际掷先攻。这个角色原本会受突袭时仍可正常行动，但没有先制回合。中立压力测试暂用 85% 可先发、开战时 35% 有位置可藏。另测 0% 与 100% 先发作为边界。若选择先藏，按角色真实敏捷隐匿对 DC 15 的成功率，只给之后普通回合的第一击优势。5 级本职近距的普通回合为 15.1265 有效 HP，先发攻击的整个首轮为 30.2956，先藏后的普通回合为 15.6672。远程对应为 11.6693、23.3556、12.0564。分线、第二波与同一次追击是否再获先制，取决于是否开始了新的先攻顺序。[先发游侠四身份的首轮对照（旧档）](../damage-source-rebuild/historical-materials.md#archive-800828d26da7)

## 构筑与部署

血猎手锁定血术属性、弓术或决斗，渎魂圣约保留九个宗主。仪式依附实际武器，15 级的宗主赐术与契约位分别扣账。邪狱使按契约、战斗专精、封印和反应行动使用同一行动预算。20 级 *Master of Hell* 以主动作在 150 尺内放置半径 50 尺的区域，初段 10d10。燃烧的后续回合、实际敌人豁免和共享触发时点单独结算。

变种教团只获得实际配制的突变剂。Celerity 提升敏捷，第二瓶按血术属性是 Sagacity 或 Rapidity，15 级的 Cruelty 在本人采取攻击动作时可另花附赠打一击。已知名单上的 Precision 单独不构成 19 暴击。枪手的 Grazing Shot 仅在最终确实失手时用剩余 Risk，每回合最多一次，只有 Risk 骰和敏捷加值。18 级额外附赠只可使用机动。Pistolero 可用该附赠发动 Fan the Hammer，把普通附赠留给实际装填。瞬发推进、格挡、伤害与维持弹量各自付费。[实际突变剂](extension_damage_contracts.py) · [枪手机动](extension_damage_maneuvers.py)

拳斗士 17 级的徒手或拳斗士武器基础骰是完整的 2d6。Haymaker 先付一枚勇气，命中才回还，并按该击实际伤害骰的最大值结算。带加值的拳套只强化用该拳套打出的攻击。受击反应、猎犬的反应、同一目标上的追击和至多三个骰组的 Sucker Punch 均有独立触发条件。拳套费格森之爪的九命用于死亡豁免。碎骨拳套致残主要改变敌人后续防御或威胁。

惧手拳斗士选定 Eldritch Blast、Minor Illusion 与每日一次的 Hex。6 级后，拳套进攻卡以 Otherworldly Walk 接近目标，徒手守位卡选 Mask of Many Faces 潜入。擂台派选择 Athletics，实际擒抱仍用力量及熟练加值计出的 DC。灵能师子职 Metamorph 的十级 Mutable Form 是每次启动时的十分钟选择。控场、杀伤卡优先维持专注与有根据的伤害抗性，救援卡可取攀游与附赠疾走，调研卡可选穿窄缝或脱离束缚。这些能力主要改变进场与防御条件。

灵能师（Psion）采用十月更新，五张九环生涯分别选择预见术、心灵尖啸、律令医疗、律令死亡、形体变化。两枚旧草稿遗留的二级条目不进入人物。药剂师的五环以内常规位与具名的高等配方分别记数。19、20 级分别再学一个六、七环配方。中央读取每个配方的每日次数。已备化学、武器或支援理论受取得等级、当级理论数和升级时的替换额度限制。[心灵与契约](extension_damage_contracts.py) · [固定配方](apothecary_formulas.py) · [理论选择](extension_damage_conditions.py)

19、20 级压制路线同时掌握连锁闪电和解离术。两场持续题保留三种实际安排，分别是两战各用一种、只用连锁闪电和只用解离术。两份配方都可保留给以后，角色也可采用原有的普通动作。这些选择从本体到拟像、物品、其他支援的完整打法一起比较。正式表另给「同环共用每日一次」的相同角色、场合及资源对照。它只涉及药剂师本职及六个子职的高阶远程持续，共 14 个逐级分项。[两战的完整候选](official_apothecary_dpr.py) · [两种读法的测量](extension-damage-formula-budget.csv)

血族的 The Beast 在下个本人回合前给予所有 D20 检定优势。每次靠该能力而失手时要付血点平息饥渴，布鲁赫所需血点等于熟练加值。Bestial Fury 另耗两次 The Beast 才可重掷该击的武器本骰。拼接师的同伴在长休时为自己选定一个模块，作战、侦察与支援卡分别保留 Sirenshriek、Phosphoburst 与 Poison Web。病原学派的 15 级 Dystrophy 在远征和压制生涯占一个已学症状，Infect 初次造成伤害在敌人自己的回合开始。易伤仅施于一个得病的目标，所造成的额外物理伤害和付出反应或实际攻击的角色分别记账。[血族、病原及同伴动作](extension_damage_finish.py)

有额外出版物的枪手保留原书与完整关联两套构筑，秘法枪手另留只替换一道法术的构筑。枪械的伤害骰、射程、装填和专精按出版物游戏数据执行。文艺复兴器械可进入普通环境。工业器械在中央的出现机会为 20%，现代器械 3.5%，属于前者的子集。资源稀少、丰富与极限桌分别测算。不同物件上的同调、同武器至多一枚符、固有武器加值择高以及开启物品所花的动作各自扣除。[出版装备](extension_damage_gear.py)

D&D Beyond 来源 316 的军阀及八条 Presence 可用该包三专长、四旗与两法术，两条 ktwe 外册各按自己的书架。4 级起以 75% 走原属性提升、12.5% 选 Helping Hand、9.375% 选 Tactical Combatant、3.125% 选 Synchronized Combatant。四条互斥，人物卡直接记录实付后的六属性。Commander 与 Packleader 预投感知，Tactician 预投智力，沿用同一购点预算。协助专长替换实际一击，只计队友普通攻击因优势增加的伤害；作为军阀本人回合内的爆发，另须支付实际的即时授攻。三专长、两法术及四旗的授权按数字出版物记录。先前签出的基准配置在缺少旗物正文时按等价替代配发。12 月 2 日取得完整正文后，以同预算持旗和原卡另做成对复测。[四旗的动作与资源条件](warlord-banners.json)Frighten 与 Manipulate Earth 的直接伤害为零。[九项书架](warlord-pack-assets.json) · [卡片预配](warlord_pack.py) · [协助的成对骰对照](extension-damage-warlord-help.csv) · [出版方说明](https://www.dndbeyond.com/forums/d-d-beyond-general/release-issues-support/246819-the-warlord-class-kibblestasty-issues-and-support)

模拟中的部署可用率是项目假设。已在场的驯兽同伴中央占 50%，变种教团实际备好的突变剂占 65%，事先备齐形体变化材料及可见形态的机会占 70%，预警储备魔战士刻印占 40%。改变供给时重新按相同的投骰结果混合。跨日不能保证存在的拟像，需要符合本职原生、祈愿或恩惠资格，再有准备时间、材料并为副本保留真实法术位。设定集的额外资源须出现在该人物的书架。[部署及归属模型](extension_damage_engine.py) · [副本资源](extension_damage_projects.py)

## 依据及复核

候选粗筛用 256 次，入围路线用 8,192 次，沿用官方数值核心和种子。单份固定卡保留十种资源投影和所有实际得到的部署状态。名义相同的命中或法术在目标、动作、距离或资源条件不同时有不同签名。历史投骰只在输入相同，并能证明改动的状态在该任务中不能触发时复用。对照包括官方事件的逐值复演、分手持械、资源退款、自然与转化暴击和最高 HP 削减。[内核控制（旧档）](../damage-source-rebuild/historical-materials.md#archive-97d99128faf8) · [人物与法表选择（旧路径）](../damage-source-rebuild/historical-materials.md#archive-8dff620e04f7) · [完整机会证据（旧路径）](../damage-source-rebuild/historical-materials.md#archive-a5ba8a24f19a)

单次极限骰、依赖 DM 主动放弃免费检验的能力，以及某一具名目标的特定应对分别送验。普通分项按未舍入百分比查档。阶段 EX 还要求相应的满血目标、实际成功率、独立资源与同阶代表性。高等级枪手诈骰、满抗性的泰拉斯奎、两场连续的固定变形等可在具名表中查到对方策略改变后会发生什么。[具名挑战（旧档）](../damage-source-rebuild/historical-materials.md#archive-6fb0a9e53bfe) · [逐级数值（旧路径）](../damage-source-rebuild/historical-materials.md#archive-fdb213ff506c) · [阶段六栏（旧路径）](../damage-source-rebuild/historical-materials.md#archive-ea74c8b525d6)

逐级和阶段文件还显示各配置抽样标准误的加权保守界，单位为百分点。把中心值上下各移两倍此界可以看出哪些字母靠近档线。装备供应、队友选择、站位与桌面裁定的不确定性分别由条件投影反映。

## 复算入口

只调整职业、构筑或冒险权重时，从固定卡百分比、完整条件投影或逐级 N / own 直接重组。物理投影按大小分卷，索引列出每卷文件与任务数。独立复核命令使用发布的数值、项目职业目录和现行档线，不依赖临时投骰数据库。[固定卡分项（旧路径）](../damage-source-rebuild/historical-materials.md#archive-a665e766e466) · [投影分卷索引（旧路径）](../damage-source-rebuild/historical-materials.md#archive-192473929d20) · [校验及哈希（旧路径）](../damage-source-rebuild/historical-materials.md#archive-7a5c16d58ed8)

```powershell
py -3.12 -B -X utf8 docs/work-notes/published-coverage/extension_damage_checks_publish.py
```

新增出版内容或改变动作的规则前提时，可以对指定职业、身份、等级调用测量入口。目标、骰式、随机种子和机会条件相同的计算可以复用。测完后重新汇集并逐行核对。下例重建邪狱使 20 级，同时保留其他身份已有的测算。

```powershell
py -3.12 -B -X utf8 docs/work-notes/published-coverage/extension_damage_audit_queue.py --classes Illrigger --levels 20 --workers 1
py -3.12 -B -X utf8 docs/work-notes/published-coverage/official_damage_barbs_queue.py extension --classes Illrigger --levels 20 --workers 1
py -3.12 -B -X utf8 docs/work-notes/published-coverage/extension_damage.py --export
```

116 个受评扩展身份的既定生涯均没有为银光锐语付出一个本人准备格。正常与本人追加资源两项沿用其原生数值。完整资源另测试带有这道法术的真实队友，以及能持有已同调一环附法法杖的人。两种取得方式都占用相应的反应、资源或物品位置。只有原书、关联书与秘法枪手单换法术对照共 14,640 个逐级分项全部通过这两部分核对后，发布器才生成正式清单。[已选法术核查（旧档）](../damage-source-rebuild/historical-materials.md#archive-3382152f3205) · [支援和物品口径（旧档）](../damage-source-rebuild/historical-materials.md#archive-5c92cd0fa773)

用于综合分的个人终签还核对了全部 14,128 张实际固定配置的已选法术。独立提取 N 与 own 时，按相同的输入和费用取出已存的物理结果；需要进一步评估的候选沿用原有的粗筛、入围样本和先后顺序。23 个底盘和五个代表性子职的 336 个分项控制逐位复原了 1,344 个未舍入数。[个人终签（旧路径）](../damage-source-rebuild/historical-materials.md#archive-69a19101eb0f) · [逐卡控制（旧路径）](../damage-source-rebuild/historical-materials.md#archive-9f870374f238)
