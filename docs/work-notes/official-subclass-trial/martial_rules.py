"""武职选择逐来源登记。条件不吻合的动作另留文字见证。"""
def register(d):
    c="Barbarian"
    d(c,"Elements","""Echo of the Elements|case=waterwalk|消耗一次狂暴才能施展水上行走或风墙；自己正维持狂暴时不能施法。
Primordial Bond|case=elementdef|寒冷、火焰与闪电抗性要狂暴已经开启；普通物理打击不重复计抗性。""",spells=((6,"Water Walk","free"),(6,"Wind Wall","free")))
    d(c,"Spiritual Guardian","""Spirit Shield|guard=2d6;guard:9=3d6;guard:16=4d6|狂暴中反应给三十尺内另一人减伤，骰数随狂暴伤害加值成长。
Consult the Spirits|case=divination|取得预言与鹰眼术的实际入口；以灵体为传感器，仍要施法时间。""",spells=((10,"Clairvoyance","free"),(10,"Augury","free")))
    d(c,"Wild Magic","""Bolstering Magic|teamhit=d3;teamcheck=3;skilldie=Persuasion,Perception,Investigation,Survival/3!|花动作触碰，十分钟内攻击与属性检定加d3；同次若用于回槽就没有这份增益。
Controlled Surge|case=surge|十四级在两次涌动结果中选其一，不能指定任意效果。""")
    d(c,"Battlerager","""Reckless Abandon|temp=con!|狂暴并鲁莽攻击才取得体质修正临时生命。
Battlerager Charge|dash=0!|狂暴中附赠疾走，绕过额外主动作，仍与开启狂暴争用附赠。""")
    d(c,"Beast","""Bestial Soul|terrain=climb|休息确定攀爬、游泳或跳跃；选攀爬的路线能沿墙行动，不能同场再获得游泳形态。
Call the Hunt|temp=15!|三名自愿同伴确实在三十尺内时给本人十五点临时生命。队友的额外伤害仍由队友命中兑现。""")
    d(c,"Berserker","""Mindless Rage|saveimmune=fear/|狂暴期间免疫恐慌与魅惑，已经附着的状态可被移除。
Intimidating Presence|case=fright|附赠威吓多人有感知豁免与恐慌免疫；恐慌本身不会使原地施法者失能。""")
    d(c,"Giant","""Mighty Impel|carry=adjacent/single/30;stop=ground/save!/1|狂暴时用附赠抛出可触及的一人三十尺，自愿目标无需力量豁免。
Demiurgic Colossus|case=size|高等级才放宽可投掷的体型；普通门洞不自动容纳巨型。""")
    d(c,"Storm Herald","""Storm Aura|guard=2@冻原;guard:5=3@冻原;guard:10=4@冻原;guard:15=5@冻原|冻原给近身盟友的临时生命不叠加，另两个环境获得不同效果。
Storm Soul|terrain=swim@海洋|海洋路径有游速与水下呼吸，固定环境按照三个成长选择分别测试。
Raging Storm|case=aurastorm|沙漠反击、海洋击倒和冻原定身有不同目标与反应限制。""",modes=("沙漠","海洋","冻原"))
    d(c,"Wild Heart","""Animal Speaker|case=animalritual|只以仪式与野兽交谈，须有十分钟施法窗口。
Rage of the Wilds|dash=0!@鹰;teamhit=melee@狼|狼使盟友攻击自己五尺内的敌人有优势，鹰在狂暴的附赠动作中疾走并撤离。
Nature Speaker|case=natureritual|问道自然受区域类型和事实种类限制，不可用于任意室内事件。
Power of the Wilds|flight=40!@鹰|无甲时可飞，本身的飞行不能带整队远传。""",modes=("熊","鹰","狼"),spells=((3,"Speak with Animals","ritual"),(10,"Commune with Nature","ritual")))
    d(c,"World Tree","""Vitality of the Tree|temp=level!;guard=2d6;guard:9=3d6;guard:16=4d6|发动狂暴给本人临时生命，随后每次自己回合开始才能给十尺内另一生物。
Branches of the Tree|stop=ground/save!/1;carry=remote/single/30|目标开始回合时本人要有反应并已狂暴；成功转移后可把速度降到零。
Battering Roots|stop=ground/slow/1|重型或两用武器命中后可另施推离或击倒精通，替换本来的一次命中。
Travel Along the Tree|teleport=60!;carry=adjacent/group/150|每次狂暴一次的一百五十尺传送可带身边六人；每回合六十尺自传是另一项额度。""")
    d(c,"Zealot","""Warrior of the Gods|temp=4d12!|预警回合可以自疗，实测只保本次受到攻击前的缺口；这是有限的治疗骰池。
Fanatical Focus|case=zealreroll|每次狂暴一次，失败后重掷并加狂暴伤害修正；没有把它按每次豁免使用。
Zealous Presence|teamhit=adv;teamsave=far/all/advantage|短促的全队攻击与豁免优势要附赠，长休或牺牲一次狂暴才恢复。
Rage of the Gods|flight=40!|神性形态的飞行取本人速度，关联这次狂暴和次数。""")
    c="Fighter"
    d(c,"Sorrow Knight","""Solemn Gaze|case=sorrow-read|三十尺内一次魔法动作与感知次数。只读出占主导的情绪，不能把它当作记忆或身份核验。
Despairing Strikes|case=sorrow-strike|每次武器命中最多一骰，Dread 只给下一次豁免劣势。
Dreaded Appearance|teleport:7=30!;case=sorrow-fear|回气的同一附赠替换移动，十尺恐惧与伤害另限每休一次。
Unsettled Strikes|case=sorrow-stop|命中后再过感知或魅力豁免，失能与定身时限各异。
Grim Constitution|case=sorrow-resist|暗蚀与心灵抗性，生命上限减损另验递增体质豁免。
Grieving Mantle|case=sorrow-mantle|实际使用如潮后一分内可用反应挡一次命中，失能会结束斗篷。""")
    d(c,"Arcane Archer","""Arcane Shot|stop=ground/hit-save!/1|固定选取束缚箭及放逐箭等相应选项；要以合格弓箭命中并付奥术射击次数。
Arcane Archer Lore|proficient=Arcana|奥秘或自然熟练择一；固定卡选奥秘。
Indomitable Teleport|case=resistjump|须以不屈重掷成功才能传送六十尺，平地赶路不预设这个触发。""")
    d(c,"Banneret","""Group Recovery|wake=30;treat=1/1d4+level|回气时可同步治疗三十尺内至少一位同伴，短休或长休恢复；用回气补检定时不触发。
Knightly Envoy|proficient=Persuasion|长休换最近接触过的语言，通晓语言只限仪式，保留临场限制。
Team Tactics|teamhit=adv;teamsave=near/all/advantage|只对这次集体复苏实际选中的队友生效。
Shared Resilience|case=banner-save|十五级起可以本人反应替同伴花不屈重掷，额外加战士等级。""",spells=((3,"Comprehend Languages","ritual"),))
    d(c,"Battle Master","""Combat Superiority|skilldie=Persuasion,Intimidation/maneuver;stop=ground/hit-save!/1|固定选指挥风采及推撞攻击，两处花同一个卓越骰池。达成率来自具体骰型。
Student of War|proficient=Insight|取得一种工匠工具及一项战士技能；卡上原有察觉，改选洞悉。
Relentless|case=maneuverfree|每回合一次以d8不用消耗卓越骰，仍须满足对应战技的命中或反应。""")
    d(c,"Cavalier","""Bonus Proficiency|proficient=Insight|固定选洞悉；坐骑本身没有无条件供应。
Warding Maneuver|physicalresist=0|受击后手持近战武器或盾，用反应加d8 AC，仍中才抗性；物理题至少实现减半。
Hold the Line|stop=ground/push/1|敌人在触及内移动时借机攻击命中才能使速度归零。反应只拦一人。""")
    d(c,"Champion","""Remarkable Athlete|skilladv=Athletics/1|力量运动与先攻优势属本人，不给三名盟友分别加先攻。
Heroic Warrior|case=heroic|战中自己回合开始且没有英雄激励才获得，可留给下一次失败检定。
Survivor|case=regen|十三级以后的高重击直接引用DPR；十八级浴血且有生命时的再生另测本人存活。""")
    d(c,"Echo Knight","""Manifest Echo|case=echo-swap|先以附赠召唤，另一次附赠并花十五尺移动交换。分身只有1HP且受三十尺限制。
Echo Avatar|case=echo-avatar|可离开一千尺，用其感官侦察最多十分钟；本体在此期间目盲耳聋。
Shadow Martyr|case=interpose|反应令攻击改中分身，有攻击掷骰与空位条件，不能代受所有范围伤害。
Legion of One|case=twoecho|双分身仍共享一份本体攻击动作和反应，分占两个位置的价值另留。""")
    third="Shield|Magic Missile|Find Familiar|Absorb Elements|Misty Step|Web|Mirror Image|Invisibility|Counterspell|Dispel Magic|Fireball|Fly|Dimension Door|Polymorph"
    d(c,"Eldritch Knight","""Spellcasting|case=third|使用真实三分之一施法位及固定法师选法；七、十三、十九级才分别有二、三、四环。
War Magic|case=warmagic|七级在攻击动作中换一道动作戏法；不会凭空腾出额外魔法动作。
Eldritch Strike|case=strikesave|目标先被武器命中，才在自己下一回合结束前对后续一道法术豁免劣势。
Arcane Charge|teleport=30!|动作如潮时可传送三十尺，和同一休息资源的另一个用途竞争。
Improved War Magic|case=swap-two|两击换一至二环合格法师法术，三环火球术不能走这个交换。""",third=third)
    d(c,"Psi Warrior","""Protective Field|reduce=1d6+int;guard=1d6+int;reduce:5=1d8+int;guard:5=1d8+int;reduce:11=1d10+int;guard:11=1d10+int;reduce:17=1d12+int;guard:17=1d12+int|庇护力场在可见的三十尺内以一次反应及一枚本职灵能骰减少伤害。3／5／11／17 级分别使用 d6／d8／d10／d12，另加智力修正，至少减 1 点。
Telekinetic Movement|carry=remote/single/30|花魔法动作移动一位三十尺内自愿盟友；同伴必须能被实际选取。
Psi-Powered Leap|flight=60!;terrain=flight|附赠取得两倍速度的飞速，仅到本回合末。
Guarded Mind|case=mind-save|自己回合开始后才可花骰解除魅惑或恐慌。
Bulwark of Force|reactarmor=2!|三十尺内少数目标受半身掩护，须先行启动。""")
    d(c,"Purple Dragon Knight (Banneret)","""Rallying Cry|treat=3/level|回气时让能看见或听见自己的同伴恢复生命；昏迷者的感知限制单列。
Royal Envoy|expert=Persuasion|游说熟练加值加倍，若已有熟练另获其他技能。
Inspiring Surge|case=allystrike|如潮时队友付反应作一次武器攻击；不能把它既算本人伤害又算队友行动。""")
    d(c,"Rune Knight","""Rune Carver|skilladv=Insight/1@石;stop=mind/save!/1@石;case=fire-rune|已知符文在出发前锁定。石符文帮助洞悉并可用反应魅惑失能；火符文依命中与力量豁免束缚。
Runic Shield|case=reroll-hit|六十尺内同伴被命中后迫使攻击者重掷，属于战士自己的有限反应。
Giant's Might|skilladv=Athletics/1!|先以附赠变大并取得力量检定优势，不能越过实际体型空间。""",modes=("石","火"))
    d(c,"Samurai","""Fighting Spirit|temp=5!;temp:10=10!;temp:15=15!|附赠取得本人的优势与临时生命，不能同时回气。
Elegant Courtier|skillmod=Persuasion/wis;saveprof=wis|武士才把感知修正加到魅力游说，并取得感知豁免熟练。
Strength before Death|case=lastturn|归零未直接死亡时以反应抢一个完整回合，可用回气；额外回合只在触发时出现。""")
    c="Monk"
    d(c,"Mercy","""Hand of Healing|wake=5;treat=level/1d6+wis;case=mercy|触及并花功力，或替换疾风连击的一击，恢复武艺骰加感知；全日骰池和次数有限。
Physician's Touch|restore=poison,paralysis,stun|治疗可连带解除列明的一项状态，部分高阶状态首次在这里出现入口。
Hand of Ultimate Mercy|case=mercyrevive|五点功力使二十四小时内的死者复活，每长休一次。高阶共同题的死亡期限更长。""")
    d(c,"Mystic Brews","""Drunken Technique|case=drunkenmove|付功力耐心防御的回合才加十尺并有一击，不与同次附赠疾走叠用。
Mystic Brew|case=drink|酒须自己饮用，准备时间与休息决定生效；不能把整队当饮用者。
Wizened Brewer|skilladv=Perception,Investigation,Survival,Persuasion,Intimidation,Stealth/1!@醉客;saveadv=all/!@醉客;case=brewinsight|选醉客奇缘且饮用一分钟，无现成英雄激励时可在作检定或豁免时取得，用后须接受重掷；其余饮品各自结算。""",modes=("醉客","其他饮品"))
    d(c,"Shadow","""Shadow Step|teleport=60!@昏暗|起点及可见终点均须昏暗或黑暗；两类地图在试评中分别保留。
Improved Shadow Step|teleport=60!|十一级付一点功力才能在明亮处沿用，并随这次附赠打一次徒手。
Cloak of Shadows|case=shadowinvis|启动需昏暗及功力，持续隐形与穿隙依照原文的终止条件。""",modes=("昏暗","明亮"))
    d(c,"Elements","""Elemental Attunement|stop=ground/hit-save!/1|付一点功力开元素协调，命中后才能用力量豁免推拉；并非无豁免定身。
Stride of the Elements|terrain=flight;flight=50!|协调期间取得等于自己速度的飞速和游速，本题测本人跨越。
Elemental Epitome|case=elementward|按当次选择的伤害类型取得抗性，不能同时覆盖所有伤害。""")
    d(c,"Mystic Arts","""Spellcasting|case=third|以感知施展本职业取得的术士法表法术，占用自己的武僧位。
Mystic Focus|case=slotfocus|法术位和功力转换有支付顺序，将一个资源用于转换后不再供原用途。
Focused Strike|case=stundown|先用震慑拳才给后续这一次豁免劣势；同一个动作能否施法另核。""",third="Shield|Magic Missile|Fog Cloud|Feather Fall|Misty Step|Web|Invisibility|Suggestion|Counterspell|Dispel Magic|Fireball|Fly|Dimension Door|Polymorph")
    d(c,"Open Hand","""Open Hand Technique|stop=ground/hit-save!/1|要疾风连击命中才可推离或绊倒；封借机反应不能阻止原地施法。
Wholeness of Body|temp=1d8+wis!|用附赠自疗，次数按感知修正，已有准备回合才计入挡住本次打击的血线。
Fleet Step|case=freestep|从十一级起别的附赠后可立即用疾步，同轮的移动与攻击出现真实并行。""")
    d(c,"Ascendant Dragon","""Draconic Disciple|skilladv=Persuasion,Intimidation/1|失败重掷，只在确实改成成功后耗尽日用；多步骤交涉另查剩余次数。
Wings Unfurled|terrain=flight;flight=50!|使用疾步时才展翼，飞速持续至本回合末，次数有限。
Aspect of the Wyrm|case=dragonfear|近距灵光的豁免与受益者范围限制威吓和抗性。""")
    d(c,"Astral Self","""Visage of the Astral Self|skilladv=Intimidation,Insight/1!|显现面容花功力，十分钟内洞悉及威吓有优势；照明门槛另计。
Awakened Astral Self|reactarmor=2!|付五点功力的完整星体才有额外AC与三次星体手臂攻击。""")
    d(c,"Kensei","""Agile Parry|reactarmor=2!|持剑圣武器并在攻击动作中做徒手攻击才多2AC，需在来袭前已行动。
Unerring Accuracy|case=weaponreroll|指定武器失手时每回合一次重掷，只在有合格攻击时改变输出。""")
    d(c,"Long Death","""Touch of Death|case=onkilltemp|要使五尺内另一生物归零才得到临时生命；单独受击前不预送击杀。
Hour of Reaping|case=fright|范围恐慌包含能见到的友军，恐慌本身不封锁所有动作。
Mastery of Death|negate=0|归零时花一点功力以1HP留下；有直接死亡例外、功力消耗和重复受击风险。""")
    d(c,"Sun Soul","""Radiant Sun Bolt|case=damage|三十尺攻击提供远距伤害，不会自动让本人携人越障、治疗或禁制施法。
Searing Sunburst|case=damage|范围爆发的体质豁免与掩护条件计入正式DPR。
Sun Shield|case=light|可照亮附近或用反应反击；现有调查题的关键障碍是证据与距离。""")
