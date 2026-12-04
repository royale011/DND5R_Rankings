def register(d):
    c="Cleric"
    d(c,"Arcana","""Fortifying Spell|guard=2d8+level|施法并付引导神力给一个目标临时生命，不能和顽强法术同付这一次引导。
Tenacious Spell|case=tenacious|看见目标豁免成功后用引导减d6，可改变本次失败概率。
Dispelling Recovery|case=dispelheal|以槽治疗或解除状态才可接解除魔法；额外的解除按自身射程与目标条文施展，原文未要求与治疗同一目标。
Magical Mastery|case=arcana-top|十七级起每个六至九环各选一道，卡上选连锁闪电、传送、迷宫、祈愿；改变八环选择会挤掉迷宫。""",spells=((17,"Chain Lightning","always"),(17,"Teleport","always"),(17,"Maze","always"),(17,"Wish","always")))
    d(c,"Death","""Reaper|case=twintouch|一项死灵戏法同时选第二个紧邻目标，伤害按正式六项，不能据此加倍引导或所有治疗。
Improved Reaper|case=twintouch|十七级仅一至五环、原本单目标的死灵法术可再选一人，耗材按目标备足。""")
    d(c,"Discipline","""Holy Bolt|case=holyb|先付引导、附赠并命中才能使另一名六十尺内目标恢复1d10加感知。
Luminous Barrier|case=atonementward|先用一环以上法术给实际受疗者赎罪，再花附赠及引导；仍持本来源临时生命才抗全部伤害。
Ultimate Penitence|teleport=30!|十七级随神圣箭先移三十尺；追加箭仍花槽，不能同时留给护送后段。""")
    d(c,"Forge","""Blessing of the Forge|ac=1|固定给普通护甲+1，不能再提高已经是魔法的同一件护甲或同时强化武器。
Soul of the Forge|armor=heavy-shield;ac:6=1|重甲路线再加1AC；另有火抗，不默认抵全部法术。
Channel Divinity: Artisan's Blessing|case=forgecraft|一小时造含金属的非魔法物，价值至多100GP且须等值金属；不凭空制造材料。
Saint of Forge and Fire|physicalresist=0|十七级穿重甲抗非魔法的钝穿砍；本题普通武器满足条件。""")
    d(c,"Grave","""Sentinel at Death's Door|physicalresist=0|本人或六十尺内可见的浴血生物被命中才可用反应减半；重击另有改判。
Path to the Grave|case=grave|只给下一次实际命中的指定攻击易伤。攻击者机会与本人的附赠及引导均须实付。
Divine Reaper|case=deathheal|有敌人于六十尺内死亡时才能恢复两倍职业等级，战间没有可凭空刷新的目标。""")
    d(c,"Knowledge","""Blessings of Knowledge|expert=Arcana,Nature|定选奥秘和自然专精，在实地察觉或调查上不会自动加倍。
Mind Magic|case=knowledge|引导以魔法动作施放已备的领域预言法术并免成分；材料与长施法时间可在适用题产生实值。
Unfettered Mind|saveprof=int;tongues=two|六十尺与多名合格对象心灵感应，守卫接受心灵作答才适用。
Divine Foreknowledge|case=foreknowledge|十七级的提前洞察仍需按原文施放与取得预警。""")
    d(c,"Life","""Disciple of Life|healingmod=3|以一环槽治疗的本轮低位路线额外2加环阶；非槽储法不能套用。
Preserve Life|wake=30;case=preserve|按五倍牧师等级分配，只给浴血者，封顶至其半血。和神圣火花共用同一引导池。
Supreme Healing|case=maxheal|十七级将法术及引导的治疗骰取满，逐个患者抑制过量。""")
    d(c,"Light","""Warding Flare|attackdisadv=0|三十尺内可见攻击者出手时用反应干扰，免疫目盲等应按本版条文判断。
Improved Warding Flare|guard=2d6+wis|改善守护闪光的恢复与临时生命，受护人仍须是被攻击的目标。
Corona of Light|case=firelight|特定光照范围与火焰或光耀法术才改变敌人的豁免。""")
    d(c,"Nature","""Bonus Proficiency|armor=heavy-shield|重甲训练是实际提升；本职已有中甲盾。
Acolyte of Nature|proficient=Nature|在自然、求生等合格选项内选自然，不把熟练推广到所有情报。
Dampen Elements|case=elementreaction|以反应令三十尺内目标抵挡一次酸寒火电雷伤；普通物理打击不合格。""")
    d(c,"Order","""Bonus Proficiencies|proficient=Intimidation;armor=heavy-shield|选威吓与重甲，保留原有游说。
Voice of Authority|case=voice|用一环以上位选中队友才触发队友的武器攻击；只能选一名且要对方反应。
Embodiment of the Law|case=bonuscast|已付费的动作惑控法术改附赠，次数有限，仍须遵守每回合花一枚位的限制。""")
    d(c,"Peace","""Emboldening Bond|teamhit=d4;teamcheck=4;teamsave=far/all/d4|出发前建立联结，受益者须在另一联结者三十尺内，每回合一次，联结不占专注。
Channel Divinity: Balm of Peace|wake=30;treat=2/2d6+wis|引导的移动途中掠过队友才能治疗，绕路与三十尺速度限制实际覆盖。
Protective Bond|case=bondswap|一名联结者的反应接走另一人的伤害，保持团队生命总损失在账上。
Expansive Bond|case=bondresist|十七级扩到六十尺，代受者再获得对该伤害的抗性。""")
    d(c,"Shadow","""Dispersion|physicalresist=0|攻击命中后的反应给包括触发伤害的抗性，同时检查直到下回合结束的行动限制。
Devouring Plague|case=enemyfailheal|另一生物先失败豁免才可吸取生命，不能当作无需目标的战间疗法。
Vampiric Embrace|case=shadowheal|维持暗影形态时掷出的特定额外伤害骰才转为治疗。""")
    d(c,"Tempest","""Thunderbolt Strike|stop=ground/slow/1|要造成闪电伤害且目标不大于大型才可推十尺，只有短移动余量会因此错过目标。
Stormborn|flight=30@露天;terrain=flight@露天|仅不在室内或地下时可飞；两张地图分别检验。
Channel Divinity: Destructive Wrath|case=damage|雷鸣或闪电伤害取满，沿用已测伤害格。""",modes=("露天","室内"))
    d(c,"Trickery","""Blessing of the Trickster|stealth=adv|魔法动作给自己或一名自愿者隐匿优势，只有一人能同时持有祝福。
Invoke Duplicity|case=dupe-help|幻象须与本人和目标满足距离才能造优；以幻象为施法原点仍占本人的动作与感官。
Trickster's Transposition|teleport=30!|创造或移动幻象的同一个附赠可与之换位；不另加第二次附赠。
Improved Duplicity|teamhit=adv|队友攻击幻象五尺内的生物可得优势，不必本人跟在敌人身边。""")
    d(c,"Twilight","""Vigilant Blessing|initiative=1/adv|只给一名受益者的下一次先攻优势，遇到另一份优势不叠加。
Channel Divinity: Twilight Sanctuary|temp=1d6+level!;guard=1d6+level;case=twilight-conditions|持续一分钟、三十尺内各生物的回合结束时，可分别选临时生命或结束魅惑／恐慌。没有把十轮缓冲加到同一条血上。
Steps of Night|terrain=flight!;flight=30!|昏暗或黑暗中花附赠起飞；自己的暮光庇护可提供昏暗，须已有引导和动作。
Twilight Shroud|reactarmor=2!|十七级起位在庇护内才有半身掩护；失能会令庇护结束。""")
    d(c,"War","""Guided Strike|teamhit=10|三十尺内攻击失手后花引导加10；自然1仍失手。
War Priest|case=warbonus|独立的附赠攻击次数允许魔法动作后再攻，不满足轻型副手的前置也可用。
War God's Blessing|reactarmor=2!|以引导施虔诚护盾或灵体武器时免专注，二者各要合法启动。反应护盾仍另算。
Avatar of Battle|physicalresist=0|十七级直接获得钝穿砍抗性，本题物理攻击可稳定受益。""")
    c="Druid"
    d(c,"Dreams","""Balm of the Summer Court|wake=120;treat=level/1d6|一百二十尺附赠治疗有独立d6池，每次最多花半个职业等级的骰。
Hidden Paths|teleport=60!;carry=adjacent/single/30|附赠自传六十尺或以动作把触及盟友送三十尺；两种用途分别付费。
Walker in Dreams|case=dreamwalk|短休结束时才能免槽施梦境、探知或限定目的地的传送法阵。""")
    d(c,"Spores","""Symbiotic Entity|temp=4xlevel!|以动作花变形次数取得四倍德鲁伊等级的临时生命，和同一变形资源竞争。
Fungal Infestation|case=corpse|要视野内有合格尸体并用反应，不能给每场白送长存伙伴。
Fungal Body|saveimmune=fear/;case=nocrit|免恐并可在规定条件下把重击变普通命中；不自动免疫一切心智效应。""")
    d(c,"Wildfire","""Summon Wildfire Spirit|carry=adjacent/group/15;case=spiritjump|精魂须先出现，带自身五尺内愿意的乘员瞬移十五尺；指挥占附赠，承受攻击和一小时时限。
Enhanced Bond|case=wildheal|精魂已召时火焰或治疗法术的一次骰加d8，从精魂位置施法仍由本体支付。
Blazing Revival|negate=0!|精魂已在一百二十尺内、本体归零失去意识时，牺牲精魂救回自己。""")
    d(c,"Land","""Land's Aid|wake=60;treat=2/2d6|变形次数可换六十尺内的真实治疗，与随区域变化的目标伤害分别归账。
Natural Recovery|case=landslot|每天一次免位施一项已备的环阶土地法术；短休回槽另计。
Nature's Sanctuary|case=landcover|区域特性在预先指定的地面生效，改变地貌和掩护；长休后的地貌法表四选一。""")
    d(c,"Moon","""Circle Forms|temp=wild!|普通兽形的临时生命提高到三倍职业等级，AC还有独立保底；变形花附赠。
Improved Circle Forms|savebonus=focus/wis!|在兽形中才给体质豁免加感知，仍需维持已有专注。
Moonlight Step|teleport=30!|附赠闪步自传，和临场变形竞争。
Lunar Form|carry=adjacent/single/30|十四级闪步才可同时带十尺内一名自愿者。""")
    d(c,"Sea","""Wrath of the Sea|stop=ground/save!/1|变形次数建立喷雾，近距失败体质豁免的适当体型目标被推开。
Aquatic Affinity|terrain=swim|近距喷雾增大并获得游泳速度，只有本人直接受益。
Stormborn|flight=30!;terrain=flight!|仅喷雾激活时飞行及抗性生效。
Oceanic Gift|case=seaally|十四级可把喷雾给一名盟友，若要双方同时带喷雾须额外支付变形次数。""")
    d(c,"Shepherd","""Speech of the Woods|witness=1/1|能与野兽互通简单意思，访问知情且愿作证的动物不要求团队再花法术。
Spirit Totem|temp=5+level!@熊;guard=5+level@熊;teamhit=adv@鹰;case=unicorn@独角兽|熊、鹰、独角兽同次召唤互斥；鹰以反应给一次攻击优势，独角兽治疗要求另外用槽。
Faithful Summons|case=oldsummon|旧文指定的召唤动物须按实际选用版本核对；不可直接把新版灵群当旧版四具身体。""",modes=("熊","鹰","独角兽"))
    d(c,"Stars","""Dragon|skillfloor=Investigation,Perception,Survival/10!@龙;savefloor=focus/10@龙|龙形只保底智力、感知检定及维持专注的体质豁免。
Chalice|case=chalice@杯|杯形要以真正法术位施治疗法术才给自己或三十尺内另一人额外治疗。
Twinkling Constellations|flight=20!@龙|十级起龙形悬浮飞行，也能在回合开始换星形；固定路径不同时享受三种加值。
Full of Stars|physicalresist=0!|星形中获得钝穿砍抗性。""",modes=("龙","杯","弓"))
    c="Paladin"
    d(c,"Conquest","""Aura of Conquest|stop=ground/save!/3|先让生物恐慌且留在灵光中才能将速度降为零；传奇抗力或免恐可改变结果。
Invincible Conqueror|physicalresist=0!|二十级预先花动作化身才能抗所有伤害并增加攻击。""")
    d(c,"Devotion","""Aura of Devotion|restore=charm|灵光内免疫魅惑，既有魅惑在灵光内被压制；离开灵光另测。
Smite of Protection|reactarmor=2!|先合法命中并施展至圣斩，才在灵光内提供半身掩护。
Sacred Weapon|case=damage|神圣武器增强攻击命中，仍需引导；对全队一般技能无加值。""")
    d(c,"Glory","""Peerless Athlete|skilladv=Athletics,Acrobatics/1!|附赠用引导使运动、体操有优势，持续一小时。
Aura of Alacrity|speed=10|本人速度增加，队友需在当轮进入或起始于灵光内。
Inspiring Smite|guard=2d8+level|至圣斩后消耗引导，将一池临时生命分配给三十尺内目标。
Glorious Defense|reactarmor=cha|本人或十尺内盟友被命中时用反应提高AC，再打的反击依触及判。""")
    d(c,"Redemption","""Emissary of Peace|case=emissary|附赠花引导后十分钟游说加5；临场骰出后不能补开。
Aura of the Guardian|guard=1000|近身替队友承担整次伤害，反应与本人血线是价格；不能减少转换到自己身上的伤害。
Protective Spirit|temp=1d6+half!|浴血且未失能时，本回合结束获得治疗。""")
    d(c,"Ebon Blade","""Runeforging|case=runeforge|预先选一条符文路径，各符文能力不能同时取得，又要满足相应武器。
Aura of Deathly Endurance|case=ebonaura|保护灵光里自己与盟友抗寒冷、黯蚀与心灵，普通武器不能触发。
Runic Power|case=runic|命中、符能与附赠斩击的前后约束照实支付。""")
    d(c,"Holy","""Beacon of Light|case=beaconheal|魔法动作与引导选定六十尺内一名盟友，其后治疗别人才把实际治疗额的一半给信标目标。
Lightbringer's Aura|case=holyheal|只有在灵光内浴血的受治疗者多1d6。
Infusion of Light|case=layrefresh|施放造成光耀伤害的法术才能按实际掷值补回圣疗池，上限五倍等级，保留施法本身的成本。
Holy Deliverance|case=dawnaura|二十级开启后的灵光按盟友自己回合开始与浴血条件结算。""")
    d(c,"Vengeance","""Vow of Enmity|case=damage|对标记目标的优势不是全队的常驻优势；换目标按原文办理。
Relentless Avenger|case=opportunitymove|七级额外移动依赖命中的借机攻击，没有敌方触发时不能拿来赶路。
Avenging Angel|flight=60!;terrain=flight!|二十级翼形带来飞速，惧阻的目标仍有豁免。""")
    d(c,"Ancients","""Nature's Wrath|stop=ground/save!/3|近距范围束缚受力量豁免和覆盖人数限制。
Aura of Warding|case=ancientward|本版灵光抗黯蚀、心灵与光耀，不按旧版所有法术伤害结算。
Undying Sentinel|negate=0|归零未直接死亡时保住1并恢复三倍等级HP，每长休一次。""")
    d(c,"Crown","""Turn the Tide|treat=2/1d6+cha|引导治疗半血以下且能听见的生物；昏迷并不能自动满足听见。
Divine Allegiance|guard=1000|反应转接五尺内队友的伤害，价格是本人等额失血。
Unyielding Spirit|saveadv=stun,paralysis/|限定麻痹与震慑的豁免优势，普通感知检定与恐慌均不用。""")
    d(c,"Noble Genies","""Genie's Splendor|proficient=Intimidation|在列举技能中获得一项，选择威吓。
Dao's Crush|stop=ground/push!/1|至圣斩命中后耗引导才能擒抱并束缚；命中资格、附赠与槽都记在圣武士处。
Djinni's Escape|case=djinni|命中并使用元素斩后的自传不能预支到还够不到敌人时。
Elemental Rebuke|physicalresist=0|十五级受攻击命中以反应使当次伤害减半。
Noble Scion|case=genieflight|终局化身的飞行和防御仅在启动后的持续时间内。""")
    d(c,"Watchers","""Watcher's Will|teamsave=near/fear/advantage;saveadv=wis/|引导给予实选多人智力、感知、魅力豁免优势，非精神豁免仍只用灵光。
Aura of the Sentinel|initiative=3/pb|灵光内所选盟友先攻加熟练加值，属于无额外动作的团队改判。
Abjure the Extraplanar|case=creaturegate|驱退只对原文列举的异界生物，不按任意普通类人。""")
    d(c,"Oathbreaker","""Control Undead|case=undeadcontrol|目标须为合格低挑战等级亡灵，失败豁免后才提供额外行动者。
Aura of Hate|case=enemyalso|灵光也可提高敌对邪魔和亡灵的近战武器伤害。
Supernatural Resistance|physicalresist=0|十五级抗普通非魔法武器造成的钝穿砍。""")
