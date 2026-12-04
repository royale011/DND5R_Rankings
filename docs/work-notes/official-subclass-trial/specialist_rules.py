def register(d):
    c="Bard"
    d(c,"Creation","""Performance of Creation|craft=tools;case=creation|创造一件有承托面的普通物品，前期受二十倍等级GP与大小限制，按熟练加值小时消失。
Animating Performance|case=objectally|舞动物品要自己的身体、命令和时间，不能把本人的常规动作也分给它。
Creative Crescendo|case=creationmaterials|十四级取消价值门槛，仍受件数、持续时间与最大体积约束。昂贵材料另列战役条件。""")
    d(c,"Dance","""Unarmored Defense|armor=dance|不穿甲不持盾时AC等于10加敏捷与魅力修正。
Tandem Footwork|initiative=3/bard|先攻时花一颗激励，三十尺内看见或听见的队友共享该骰。
Leading Evasion|case=shared-evasion|十四级本人和五尺内同作敏捷半伤豁免者一起受反射闪避，须未失能。""")
    d(c,"Eloquence","""Silver Tongue|skillfloor=Persuasion,Deception/10|只有魅力游说和欺瞒保底10，主动使用它的两步游说也能连续受益。
Unsettling Words|case=unsettling|附赠花激励，减目标下一次豁免；与当轮发队友激励竞争。
Universal Speech|tongues=one|选定听者能理解诗人一小时，此条未保证诗人能听懂对方。
Unfailing Inspiration|case=inspiration-save|队友掷激励仍未成功时可保留骰，不能把这一次失败改成成功。""")
    d(c,"Glamour","""Mantle of Inspiration|case=glamourguard;carry=adjacent/single/30|给魅力修正数量队友两倍激励骰临时生命，各自用反应移动其速度，不能穿越隔台。
Beguiling Magic|case=charmafter|指定学派的有环法术后产生魅惑或恐慌，豁免和免疫另算。
Mantle of Majesty|stop=ground/save!/1|付专注的威仪期间可用附赠反复命令；被本人魅惑才自动失败。""")
    d(c,"Lore","""Bonus Proficiencies|proficient=Survival,Insight,Arcana|选三项尚未熟练的技能，按实际普通属性与次数使用。
Cutting Words|case=cutting|反应花激励减一次敌方攻击、属性检定或伤害骰；不能减豁免。
Magical Discoveries|case=loresecrets|六级的两个真实额外准备名额固定选反制与复生，不能同时把所有职业表当作日备。
Peerless Skill|skilldie=Persuasion,Investigation,Perception,Survival/bard|自己的失败检定可用激励救回，仍失败不耗骰。""",spells=((6,"Counterspell","always"),(6,"Revivify","always")))
    d(c,"Spirits","""Spirits from Beyond|case=spirits|随机灵体与以附赠指定灵体另列；需要的灵体序号决定可否用当前激励骰选到。
Channeler|case=spiritfocus|灵体法器和相应的施法入口扩大情报选择。
Empowered Channeling|case=spiritpower|增强指定或随机灵体的收益要看当日骰型及目标；同一颗激励不能重复投资。""")
    d(c,"Swords","""Blade Flourish|case=bladeflourish|采取攻击动作后当回合加十尺，仅命中后付激励骰发动一种剑舞。
Defensive Flourish|case=defensiveflourish|防御剑舞把该骰加到AC至下回合开始，须先命中并有自己的行动。
Extra Attack|extraattack=2|六级两击提高命中与逐击破专注机会，施法动作仍独立。
Master's Flourish|case=flourishfree|十四级可改用免费d6，不能同时再花一颗高骰叠同一击。""")
    d(c,"Valor","""Martial Training|armor=medium-shield|中甲和盾改善本人防线。
Combat Inspiration|case=valorprotect|已获激励的盟友被命中时付反应提高AC，或用于命中后的伤害，二选一。
Extra Attack|extraattack=2|攻击动作中可用动作戏法替换一击；不能把同一动作再施普通环法。
Battle Magic|case=valorba|十四级施动作法术后才可用附赠武器攻击。""")
    d(c,"Whispers","""Words of Terror|case=privatefear|与类人独处交谈一分钟后才有豁免与恐慌，公开听证和短促战斗不自动取得。
Mantle of Whispers|case=identity|附近类人死亡后捕捉影子才可冒充，能取用外人会分享的知识，不能读取秘密。
Shadow Lore|case=shadoworder|要听见、能理解并在豁免失败后才受恐吓控制。""")
    d(c,"Moon","""Moon's Inspiration|teleport=30!;case=moonheal|分发激励的同一附赠可隐身并传送三十尺；治疗法术另花激励的效果独立计。
Primal Lore|proficient=Survival|固定选择求生并取得德鲁伊戏法，额外戏法不占本职业名额。
Blessing of Moonlight|case=moonbeamheal|须以强化的月华之光使目标豁免失败，方可给另一目标治疗。""")
    c="Ranger"
    d(c,"Beast Master","""Primal Companion|teamhit=adv;case=beastrole|原初伙伴自己的回合可由游侠附赠或替一击指挥协助，不能既用同一行动协助又攻击。
Exceptional Training|case=beastaction|七级指挥后才扩展伙伴的附赠行动，移动属于伙伴。
Bestial Fury|case=beastmark|双击与标记附伤按伙伴实际触发，不是把两个行动者的专注都给游侠。""")
    d(c,"Demon Hunter","""Double Jump|case=souljump|以灵魂碎片免槽施落羽或跃动；两战需要有实际碎片来源。
Disrupt|interrupt=components|十一级可用两片回应反制法术的真实触发，不应额外花正常三环位。
Spectral Sight|case=blindsight|十尺盲视不提供千里外的证词或洞悉未来。
Soul Fragments|case=soul-replace|变体资源的实际取得和替换按WoW职业正文核对，不能与同次机会的重复来源相加。""",spells=((3,"Jump","free"),(3,"Feather Fall","free")))
    d(c,"Drakewarden","""Drake Companion|teamhit=adv;case=drake|幼龙是独立行动者，指挥占附赠，给盟友附伤还要幼龙反应。
Bond of Fang and Scale|case=grounddrake|七级可骑中型幼龙，但驮着主人时仍不能用这项飞速。
Perfected Bond|terrain=flight;flight=40!;physicalresist=0|十五级才可骑龙飞行，三十尺内受伤用游侠反应减半，使用次数有限。""")
    d(c,"Fey Wanderer","""Otherworldly Glamour|proficient=Persuasion;skillmod=Persuasion,Intimidation,Deception/wis|魅力检定额外加感知，固定额外熟练游说。
Beguiling Twist|saveadv=fear/;case=feytwist|豁免魅惑或恐慌的优势属本人，近处有人成功抵抗才可能把效果转给另一个目标。
Misty Wanderer|carry=adjacent/single/30|十五级自己的迷踪步才可携相邻同伴；免槽次数取感知。""")
    d(c,"Gloom Stalker","""Dread Ambusher|case=firstmove|首轮才增加速度及先攻，不能给连续三处的每一段都加十尺。
Umbral Sight|case=umbral|须在黑暗中且对方依靠黑暗视觉，明亮广场没有这份隐形。
Iron Mind|saveprof=wis|七级额外感知豁免熟练；若原已具备须改选其他合格豁免。
Shadowy Dodge|attackdisadv=0|反应使来袭攻击劣势，附带位移按新版时点。""")
    d(c,"Hollow Warden","""Wrath of the Wild|reactarmor=1!;reactarmor:11=2!;case=wildcompetition|花宿敌次数和附赠变形，抢的是免费印记次数与开场附赠。形态本身免专注，可以与已在维持的行动无踪并存。
Hungering Might|savebonus=con/wis;case=hollowmark|体质豁免直接加感知。另在形态中浴血且命中时每回合可自疗1d10加感知，未要求目标已被标记。
Ancient Might|negate=0!;case=hollowcap|形态中归零且未直接死亡可改为两倍等级HP，每长休一次或用四环位恢复。另获永久力竭免疫。""")
    d(c,"Horizon Walker","""Detect Portal|case=localportal|一次动作侦测一英里内最近位面传送门的距离方向，不直接把全队送过门。
Ethereal Step|case=etherealstep|七级附赠进入以太，直到本回合结束；本人穿障与带人投送分开。
Spectral Defense|physicalresist=0|受到命中时可用反应抵抗当次攻击的所有伤害。""")
    d(c,"Hunter","""Hunter's Lore|case=hunter-sense|标记目标才取得其免疫、抗性和易伤；这可帮助选法，不能替代远地侦察。
Defensive Tactics|case=hunterdef|多重攻击防御与其他选项依休息选择，要先承受指定攻击的触发。
Superior Hunter's Defense|physicalresist=0|十五级受伤时先用反应，对相应伤害类型取得条文规定的抗性。""")
    d(c,"Monster Slayer","""Hunter's Sense|case=hunter-sense|一个动作选可见生物获知抗性等，神性侦测屏蔽会阻止。
Magic-User's Nemesis|interrupt=cast|十一等级反应阻止看见的施法或传送，目标作感知豁免，每休一次；不宣称能看见无从察觉的施法。
Supernatural Defense|case=markedsave|指定猎物迫使豁免或擒抱时才加d6，换对象没有效果。""")
    d(c,"Swarmkeeper","""Gathered Swarm|stop=ground/hit-save/1|命中后选推十五尺，力量豁免失败才移动；与额外附伤或自己移位二选一。
Writhing Tide|flight=10!;terrain=flight!|附赠获得十尺飞速悬浮一分钟，次数有限；慢速飞行不能在一个动作内飞过任意距离。
Swarming Dispersal|physicalresist=0|十五级受伤用反应抵抗并传送，有熟练加值次数约束。""")
    d(c,"Winter Walker","""Hunter's Rime|temp=1d10+level!|亲自施猎人印记才有临时生命并禁止该猎物撤离；不等于速度零。
Fortifying Soul|treat=2/1d10+level;teamsave=far/fear/advantage|日用魔法动作可治疗数名可见盟友并给一小时抗恐优势；人数按感知修正。
Frozen Haunt|case=phase-walk|随印记启用的半虚体在持续时间内改变通路，与潜行或其他专注互斥。""")
    c="Rogue"
    d(c,"Arcane Trickster","""Spellcasting|case=third|三分之一法师位、固定所学及实际智力决定能用的解法。
Mage Hand Legerdemain|case=handlock|隐形法师之手以附赠作巧手检定，能在本人未接近锁时操作，仍要真实骰值。
Magical Ambush|case=hidden-save|施法时对目标隐形才使相应豁免劣势，未隐匿时用普通DC。
Spell Thief|case=spellthief|十七级只消去法术对本人的效果；夺取知识另受能施展的环级限制。""",third="Shield|Find Familiar|Disguise Self|Silent Image|Misty Step|Invisibility|Knock|Suggestion|Dispel Magic|Hypnotic Pattern|Counterspell|Fly|Dimension Door|Greater Invisibility")
    d(c,"Assassin","""Assassinate|case=firststrike|本人先攻有优势，先于目标出手的窗口另测；不能给整队先攻同样加值。
Assassin's Tools|case=tools-disguise|有伪装和毒药工具，可处理需要身份掩护的任务；公开官员同意不是伪装熟练检定。
Infiltration Expertise|case=mimic|九级先研究一小时，才可准确模仿言语或笔迹；稳定瞄准不再将自己的速度降为零。
Death Strike|case=damage|十七级须首轮合法偷袭并通过目标的体质门槛，正式爆发已单独核算。""")
    d(c,"Inquisitive","""Ear for Deceit|skillfloor=Insight/8|鉴谎的感知洞悉最低8，不能替代说服守卫给许可。
Steady Eye|skilladv=Perception,Investigation/1|当回合不走过半速才给察觉和调查优势，查文件可以停下来。
Unerring Eye|case=illusioneye|以动作感知欺骗感官的魔法存在；未必看清全部真相或施术者身份。""")
    d(c,"Mastermind","""Master of Intrigue|case=mimicaccent|听过合格对象后可模仿口音，工具与额外语言提供身份入口，不能当成任意语言双向传译。
Master of Tactics|teamhit=adv|附赠协助，三十尺内能看见或听见自己的攻击目标才符合，主动作可留给自己的工作。
Misdirection|case=redirect|须附近确有生物提供掩护才能用反应改变命中对象，普通独行防御没有肉盾。
Soul of Deceit|case=mindguard|保护自己的思想与测谎属于被审问者职责，不能用于逼迫另一个证人说真话。""")
    d(c,"Phantom","""Whispers of the Dead|proficient=Insight|休息时选一项原来不会的技能或工具；普通路线选择洞悉，后续不能同时拥有每项缺失熟练。
Voice of Death|witness=3/1|一休一次与死者交谈，灵魂饰品可替代该人的尸体；回答仍受真实知识限制。
Ghost Walk|terrain=flight!;case=phase-walk|附赠开幽灵形态穿行，通过实体仍按相应伤害及终止条件。""",spells=((9,"Speak with Dead","free"),))
    d(c,"Scion of the Three","""Dread Allegiance|case=deathgod|依预先选择的死三神派系取得各自能力，不把彼此专属的奖励叠成同一张卡。
Strike Fear|case=fright|命中后以原文的偷袭与使用限制威吓，恐慌不禁止敌人静止施法。
Dread Incarnate|case=scionform|高阶化身的路线按选定信仰和启动窗口单列。""")
    d(c,"Scout","""Survivalist|expert=Survival,Nature|求生与自然熟练加值翻倍，不能再与同技能的底盘专精叠加。
Superior Mobility|speed=10|步速加十尺，已有攀爬或游泳速度时同样改变。
Skirmisher|case=skirmish|敌人回合结束在五尺内才能用反应走半速，不能用于本人任意时点赶路。
Ambush Master|case=firstallyhit|先攻优势属于本人，首轮命中后的对集火目标优势能帮助同伴。""")
    d(c,"Soulknife","""Psi-Bolstered Knack|case=skill-psychic|仅在自己熟练的技能或工具失败后掷灵能骰，仍失败不耗骰；真实骰型和可靠才能一并比较。
Psychic Whispers|tongues=two|联结前须看见受益者。合格语言生物可在一英里内双向沟通，时限按灵能骰小时。
Psychic Teleportation|case=psijump|附赠投刃的位移为灵能骰结果十倍尺，达标率不能直接按最大距离。
Rend Mind|stop=mind/hit-save!/1|命中并交付偷袭才可能以感知豁免使目标震慑，仍会逐回合重豁免。""")
    d(c,"Swashbuckler","""Fancy Footwork|case=fancy|本回合攻击过的敌人不能对本人作借机攻击，不会让未攻击的所有敌人都失去反应。
Rakish Audacity|case=duel|额外单挑偷袭条件与自身先攻修正独立，另一名盟友无需在敌侧。
Panache|case=panache|WoW版本是付偷袭骰的挑衅或魅惑，没有沿用旧版游说检定。
Dashing Strikes|case=swashbuff|命中后扣两枚偷袭骰，实际选定的队友到下回合结束攻击与豁免加d6。""")
    d(c,"Thief","""Fast Hands|case=thief-item|附赠可使用要求魔法动作激活的物品或利用动作；先核对物品及自己的资格。
Second-Story Work|terrain=climb|获得等于步速的攀爬速度，跳距可改用敏捷。
Use Magic Device|case=thief-item|十三等级第四个同调位置，物品充能六分之一免耗；高环卷轴要按智力奥秘鉴定。
Thief's Reflexes|case=thiefturn|首轮有两个完整回合，分别位于本人先攻与先攻减十；不能把第二回合提前到第一回合内。""")
