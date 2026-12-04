def register(d):
    c="Sorcerer"
    d(c,"Aberrant","""Telepathic Speech|case=shared-language|附赠建立一对一心灵联络，需双方使用都懂的语言，不能凭此读懂陌生证词。
Psychic Defenses|saveadv=fear/|对抗魅惑或恐慌有优势，心灵抗性不抵挡普通物理攻击。
Psionic Sorcery|case=psionic|只对灵能法术表可用等环术法点支付及省下特定成分；有价或消耗材料另查。
Revelation in Flesh|flight=30!;terrain=flight!|附赠花术法点选飞行或其他变异，按这一次实际投入的点数。""")
    d(c,"Clockwork","""Restore Balance|case=balance|只能把一次已经有优势或劣势的d20恢复普通，不能给原本的普通投掷凭空造优。
Bastion of Law|ward=5d8!;guard=5d8|用魔法动作预付一至五点术法点成护盾，五骰是关键一击可选择的总库存。
Trance of Order|skillfloor=Investigation,Perception,Persuasion,Survival,Stealth/10!;savefloor=all/10!|进入一分钟秩序状态才有本人d20保底。连续文件要检查持续时间与再次付点。
Clockwork Cavalcade|craft=repair;case=clockheal;case=clockdispel|三十尺立方体内可分配一百点真实治疗、修物、终止不超过六环的指定生物物件法术。""")
    d(c,"Divine Soul","""Divine Magic|case=divine-list|可用牧师表替换平时选择的术士法术，按实际升级名额换入；不同亲和的免费法术互斥。
Favored by the Gods|case=favored|一次失败豁免或攻击可补2d4，短休恢复；它不是每次技能检定都加。
Empowered Healing|case=healreroll|附近治疗掷骰时花术法点重掷指定骰，用新结果；不能把治疗量翻倍。
Otherworldly Wings|flight=30!;terrain=flight!|十四级起附赠长出翼，自身飞行不自动运送整队。""",picks=((3,"Healing Word"),(5,"Revivify"),(9,"Greater Restoration"),(13,"Plane Shift"),(17,"Mass Heal")))
    d(c,"Draconic","""Draconic Resilience|hp=level;armor=draconic|三级加三点生命，随后每级再加一；不穿甲时AC为10加敏捷与魅力。
Dragon Wings|flight=60!;terrain=flight!|十四级起附赠展翼一小时，再次启动需要相应资源。
Dragon Companion|case=dragonally|召龙免材料，日用免槽及免专注按实际版本区分；龙的出手时间独立。""")
    d(c,"Lunar","""Lunar Embodiment|case=lunarphase|月相法术与免费施放受当天月相和次数约束，不能给三个相位同时免费。
Lunar Empowerment|case=lunaremp|十四级只有当前月相的赋权生效，变相会改变防护与隐匿。
Lunar Phenomenon|case=lunarfinal|十八级才有与当前月相对应的治疗、传送或损伤选项。""")
    d(c,"Shadow","""Power of Shadow|case=shadow-zero|归零未直接死亡作DC等于5加所受伤害的魅力豁免，成功才保命。黑暗视觉与盲视有明确射程。
Beasts of Ill Omen|case=hound|三点术法点、附赠与实际召唤位置决定能否对目标施压。
Shadow Walk|teleport=120!@昏暗|起止都须昏暗或黑暗才可附赠传送一百二十尺。
Umbral Form|physicalresist=0!;case=phase-walk|先天术法期间启用暗影形态才享受相应抗性与穿行。""",modes=("昏暗","明亮"))
    d(c,"Spellfire","""Spellfire Burst|guard=1d4+cha|自己的回合用魔法动作或附赠实际消耗术法点，才可给一名目标临时生命；伤害选项与之互斥。
Honed Spellfire|guard=1d4+level+cha|十四级额外加入本职等级。
Crown of Spellfire|case=spellfirecrown|与使用先天术法的同一时段结合，再按实际花费、持续和相应威胁判。""")
    d(c,"Storm","""Tempestuous Magic|case=stormmove|须在本人施有环法术前后用附赠飞十尺，不触发借机；无位时不能假设一直飞。
Storm's Fury|case=stormpush|被近战攻击命中才可用反应反击并尝试推离，不能提前阻止已造成的伤害。
Wind Soul|flight=60;terrain=flight;case=windteam|十八级有飞速并可牺牲部分自身飞速赋多名盟友飞行，人员和持续需另计。""")
    d(c,"Wild Magic","""Tides of Chaos|case=adv-own|投骰前让一次本人D20检定有优势，须真正花术士位施法或休息才能恢复。
Bend Luck|teamhit=d4;teamsave=far/all/d4;teamcheck=4|看见另一生物的骰后，用反应和一点术法点加减d4，连续同轮的多个目标只影响一个。
Controlled Chaos|case=surge|涌动表掷两次选一，不等于任选。
Tamed Surge|case=wildchoice|十八级花真实位施术士法术后才可在表上选一个合格结果；不能无成本反复重置整表。""")
    c="Warlock"
    d(c,"Archfey","""Steps of the Fey|teleport=30!|可按魅力次数免费迷踪步，另选当次附带效果。
Misty Escape|case=feyreaction|受伤后才用反应传送，不能撤销触发伤害。
Beguiling Defenses|case=charmequal|免疫魅惑；反伤／减伤另受反应与恢复资源限制。""")
    for src in ("XPHB","XGE"):
        note="从秘法回流或所列休息取缓冲；十四级死豁时能救本人或六十尺内盟友。" if src=="XPHB" else "旧版长休或短休取缓冲；十四级死豁的炽热复仇只救自己。"
        d(c,"Celestial@"+src,"Healing Light|wake=60;treat=level/1d6|附赠、六十尺可见，骰池等于一加职业等级，每次不超过魅力修正，恢复真实生命。\nCelestial Resilience|temp=level+cha;guard=half+cha|"+note+"\nSearing Vengeance|case=celestial-death|在应作死亡豁免的时点触发，不是每次归零都立刻复起。",picks=((3,"Cure Wounds"),(5,"Revivify"),(9,"Greater Restoration")) if src=="XGE" else ())
    d(c,"Fiend","""Dark One's Blessing|case=onkilltemp|规定距离内敌人被击倒才给临时生命，同一次临时生命不能不断累加。
Dark One's Own Luck|savedie=all/10!;skilldie=Persuasion,Perception,Investigation,Survival/10|属性检定或豁免加d10，每轮有限次数、长休恢复。
Fiendish Resilience|case=chosenresist|短休或长休选一种非力场伤害抗性，对已知敌种和无预警任务价值不同。
Hurl Through Hell|stop=mind/hit-save!/1|先命中，并通过异常位移的豁免才能移出目标，日用或按原文补用。""")
    d(c,"Great Old One","""Awakened Mind|case=shared-language|看见对象后建立双向心灵联结，须双方有共同语言。
Clairvoyant Combatant|case=goo-duel|联结特定目标且失败豁免才改变两者间攻防，不等于全队造优。
Eldritch Hex|case=hexsave|维持脆弱诅咒才使选中属性的豁免劣势，专注不能再交给占专注的控制。
Create Thrall|case=goosummon|免专注召唤异怪的持续缩为一分钟，须先实际施放。""")
    d(c,"Fathomless","""Gift of the Sea|terrain=swim|取得游速与水下呼吸，只解决本人水路。
Guardian Coil|reduce=1d8;guard=1d8;guard:10=2d8|受护者须在已存在的触手十尺内，以本人的反应减伤。
Grasping Tentacles|case=focusfree|伤害不会打断这一特定黑触手的专注，不能保护其他法术。
Fathomless Plunge|case=waterport|可带三十尺内五名自愿者，到一英里内自己见过的池塘级水体；不满足长途或位面中转。""",picks=((3,"Silence"),(5,"Lightning Bolt")))
    d(c,"Genie","""Elemental Gift|flight=30!;terrain=flight!|六级起附赠获得三十尺悬浮飞速，日用次数有限。
Sanctuary Vessel|case=genierest|容器中最多五名自愿同伴可缩短短休；进入、持物与安全仍有限制。
Limited Wish|case=limitedwish|十四级可请求至多六环、原施法时间一个动作的法术效果，间隔1d4长休。十七级投资路线以祈愿替换九环秘奥预见术，非投资路线保留预见术。""",picks=((3,"Spike Growth"),(5,"Fireball"),(5,"Wind Wall"),(9,"Creation")))
    d(c,"Hexblade","""Hex Warrior|armor=medium-shield|中甲、盾、武器训练提升本人防御，允许以魅力使用的武器仍按实际选取。
Armor of Hexes|case=hexmiss|十级起仅被自己诅咒的目标命中时可用反应，d6达到4才改为失手。
Accursed Specter|case=corpse|须本人击杀类人生物才可能得到幽魂；未预置尸体的场景没有免费身体。""",picks=((3,"Shield"),))
    d(c,"Undying","""Among the Dead|case=undeadward|对亡灵的防护需要攻击者和豁免资格，普通目标不触发。
Undying Nature|case=selfsupply|本人不需食物和水，整队需求只免去本人一份。
Indestructible Life|temp=1d8+level!|以附赠自行治疗，每休一次，肢体重接要有肢体。""",picks=((5,"Silence"),(7,"Death Ward"),(9,"Legend Lore")))
    d(c,"Undead","""Form of Dread|temp=1d10+level!;saveimmune=fear/|以附赠开启惧形，取得临时生命与恐慌免疫，需处于该形态。
Necrotic Husk|case=undead-zero|归零触发的拒死与反击有间隔；不能用来无消耗循环存活。
Superior Dread|case=undeadform|十四级把新增效果加入惧形，同一形态有持续时间。""")
    d(c,"Vestige","""Vestige Companion|teamhit=adv;case=vestige|出发时选定伙伴种类及领域表。伙伴的行动、生命与法表的准备机会分别收费。
Vestige Power|case=vestigepower|伙伴神力随短休、长休或秘法回流恢复，不能当成魔契师本人额外的任意槽。
Vestige Recovery|case=vestigerecover|伙伴归零时用本人反应并付契约位保护它，不能把被花掉的位再用于其他岗位。""")
    c="Wizard"
    d(c,"Abjurer","""Arcane Ward|ward=ward!|用位施防护术建立独立护罩，最大值两倍法师等级加智力，补充与护罩的剩余HP分账。
Projected Ward|guard=ward|六级起三十尺内可见生物受伤时可用反应让自己尚存的护罩承受。
Spell Breaker|dispel=prof|常备反制与解除，解除可用附赠，解除时的属性检定加熟练。
Spell Resistance|case=spellresist|对法术豁免有优势且抗法术伤害；普通武器攻击没有这层防护。""",savant=((3,"Arcane Lock"),(5,"Counterspell"),(7,"Banishment"),(9,"Circle of Power"),(11,"Globe of Invulnerability")))
    d(c,"Bladesinger","""Bladesong|reactarmor=int!;savebonus=focus/int!;case=bladespeed|FRHoF剑歌要不穿甲不持盾，以附赠启动；专注加值与智力AC在其持续内并行。
Extra Attack|extraattack=2|攻击动作两击，可用一道法师动作戏法换一击。
Song of Defense|case=songward|维持剑歌、受伤后付反应及真实法术位，每环减少五点伤害。
Song of Victory|case=spellswing|十四级动作法术后打一次附赠武器攻击，不能同时用附赠再开剑歌。""")
    d(c,"Chronurgy","""Chronal Shift|skilladv=Investigation,Perception,Persuasion,Survival/1;saveadv=all/!|三十尺内的有限反应要求重掷，用新结果，不能把同一次失败反复重掷。
Momentary Stasis|stop=mind/save!/1|魔法动作令不超过大型的一名生物作体质豁免，受伤会终止停滞。
Arcane Abeyance|case=ward-copy|四环以下有环法术存为一小时珠，由另一个人支付动作及专注。
Convergent Future|case=convfuture|十四级反应决定临界骰值，本体承受力竭；拟像／免疫力竭的条件另附既有实证。""")
    d(c,"Conjurer","""Benign Transposition|teleport=30!;case=swapally|附赠自传或与愿意者交换位置，不是把远处一人任送第三处。
Distant Transposition|teleport=60!|六级距离上升至六十尺，用三环以上位才额外恢复一次。
Focused Conjuration|case=focusfree|受伤不能中断自己的咒法专注，其他学派照常。
Splintered Summons|case=twosummon|十四级法术描述含精魂数据卡的咒法召唤可分体；两具身体另记录。""",savant=((3,"Web"),(5,"Sleet Storm"),(7,"Dimension Door"),(9,"Teleportation Circle"),(13,"Teleport")))
    d(c,"Diviner","""Portent|case=portent|每天预掷两枚，见到目标且在该次掷骰前决定是否替代。高骰与低骰分别只有一个库存。
Expert Divination|case=divinationrefund|实际用二环以上位施预言法术才回一个更低且不超过五环的位，免费物品施法不触发。
Greater Portent|case=portent|十四级起三颗预兆骰；不能把同一颗好骰同时交给不同房间。""",savant=((3,"Detect Thoughts"),(5,"Clairvoyance"),(7,"Arcane Eye"),(9,"Scrying"),(13,"True Seeing"),(17,"Hindsight")))
    d(c,"Enchanter","""Enchanting Conversationalist|proficient=Persuasion;skillmod=Persuasion/int|选游说，获得熟练且把智力修正加到这项检定；没有把魅力属性替掉。
Hypnotic Presence|stop=mind/save!/1|以规定动作与距离暂时迷住目标；免魅惑或受伤会改变兑现。
Split Enchantment|case=splitenchant|两个合格目标不等于对同一目标重掷两次，须同一法术可合法扩为两个。
Alter Memories|case=memory|记忆修改和对方是否知晓魅惑属于事后追索题，不能抹除其他目击者。""",savant=((3,"Suggestion"),(5,"Hold Person"),(7,"Charm Monster"),(9,"Hold Monster")))
    d(c,"Evoker","""Potent Cantrip|case=damage|失败也造成部分伤害的戏法对逐击削血有增量，直接读取正式DPR。
Evocation Savant|case=savant|塑能法术入书增加可准备范围；书中存在与现场已备分开。
Overchannel|case=overchannel|有限环阶法术伤害取满，重复使用会付自损。""",savant=((3,"Shatter"),(5,"Fireball"),(7,"Vitriolic Sphere"),(9,"Wall of Force")))
    d(c,"Graviturgy","""Adjust Density|case=density|动作及专注改变一个目标重量，变轻加移动与跳距、变重有不同收益；移动收益会占用法师专注。
Gravity Well|case=gravitywell|施法命中、豁免失败或愿意的目标才可被移动五尺；不会直接停住余量十尺的跑者。
Event Horizon|stop=ground/safe!/3|十四级花动作与专注，原地三十尺内敌人失败速度归零，豁免成功每尺仍多花两尺。""")
    d(c,"Illusionist","""Improved Illusions|case=subtleillusion|施幻术可省言语成分与增加范围，目标是否看见真实证据仍须按桌面裁定。
Phantasmal Creatures|case=illusionsummon|免费幻影造物有次数、类型与生命限制。
Illusory Self|negate=0|被命中后用反应使该次攻击自动失手，每休恢复或用二环以上位补用。
Illusory Reality|case=illusionbridge|十四级有环幻术中的非魔法无生命物可用附赠实体化一分钟；临时桥梁明确可行，不能由此直接造成伤害或施加状态。""",savant=((3,"Silent Image"),(5,"Hypnotic Pattern"),(7,"Greater Invisibility"),(9,"Seeming")))
    d(c,"Necromancer","""Necromancy Spellbook|case=necrobook|死灵法术书的免材或额外法术需看具体条文，不能一概给所有复生权限。
Undead Thralls|case=undeadcrew|加固自己用法术创造或控制的亡灵，额外身体的动作不属于本体。
Harvest Undead|case=necroheal|本人已浴血但未归零的实际触发与已拥有的亡灵决定恢复量。
Death's Master|case=deathburst|亡灵归零才有爆裂与封反应，非自控亡灵还需本人反应及五环以上位。""",savant=((3,"False Life"),(5,"Animate Dead"),(7,"Blight"),(9,"Enervation")))
    d(c,"Scribes","""Awakened Spellbook|case=fastritual|可按书中仪式正常施法时间施展一次，须携书并有合格仪式；伤害替换受同环书内法术限。
Manifest Mind|case=scribesmind|书灵可在有限距离内侦察或作为施法起点，仍使用本人的动作与相应次数。
Master Scrivener|case=scrollfast|每长休制作一份合格的低环专用卷轴，不能把这份准备算成所有法术同时就绪。
One with the Word|negate=0!|书灵在场且书有足够法术环数时才能以反应令这次伤害为零，暂时遗失法术是实在代价。""")
    d(c,"Transmuter","""Transmuter's Stone|saveprof=con;speed=10@速度|固定为本人持石才有体质豁免熟练，额外效果当日选速度或元素抗性。
Shape-Shifter|case=transmuteform|十级常备变形并日用一次，受变形规则及专注约束。
Master Transmuter|case=stoneheal;restore=poison|十四级消耗石中储备可复活、解除诅咒／中毒／石化或清空力竭；只选一项。""",modes=("速度","抗性"),savant=((3,"Alter Self"),(5,"Fly"),(7,"Polymorph"),(9,"Passwall")))
    d(c,"War","""Arcane Deflection|reactarmor=2;savebonus=all/4!|反应在命中或失败豁免时给2AC或4豁免，随后法术受到只能用戏法的限制。
Durable Magic|case=durable|维持专注时AC与豁免各加2；失去专注则同时消失。
Tactical Wit|case=owninit|本人先攻加智力，不给全队同样优势。""")
