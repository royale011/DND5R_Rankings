"""Cross-index printed feature bodies, paid sheet permissions and observed event implementations."""
from collections import Counter,defaultdict
from functools import cache
import hashlib
from library import HERE,ROOT,CORE,catalogue,plain,write
from characters import cards,active
from parity_profiles import FOCUS,REMOVED_PSION_MODES

# Each claim is independently classified. The final union of descriptive
# kinds is intentionally a separate column; merely finding it grants no credit.
RULES=defaultdict(dict)
def cover(cls,features,category,path,operation,limit=""):
    for n in features.split("|"):RULES[cls][n]=(category,path,operation,limit)
INPUT="真实卡／取得资格"
RUN="有具名事件入口"
TEST="定向正反例"
FIELD="独立岗位权限"
PART="部分门槛已测"
OLD="前批专项实测"
OPEN="本轮未证成完整兑现"

cover("Blood Hunter","Fighting Style|Dark Augmentation",TEST,"parity_profiles.apply_weapon / characters.speed / save_mod","持弓或剑盾是两种不同路线。2级Archery与10级速度、三项豁免另按人物卡结算。")
cover("Blood Hunter","Blood Maledict|Crimson Rite|Brand of Castigation|Rite of the Dawn|Brand of Sundering|Curse Specialist",TEST,
      "parity_blood.mjs / parity_checks.mjs","先付真实血咒或自损及附赠动作，再核血液、同一件武器、本人或近旁受击者。","血液未知时保守按放大所需代价处理。")
cover("Blood Hunter","Hunter's Bane|Grim Psychometry|Hardened Soul",FIELD,"parity_utility.field_options / parity_actions.saveEdge","特定被跟踪或回忆的生物、接触悲剧史物件或防魅惑恐惧。")
cover("Blood Hunter","Sanguine Mastery",RUN,"parity_blood.die / damage","每回合一次选择原骰或重掷。实际持祭武器暴击才归还血咒次数。")
cover("Blood Hunter","Brand of Tethering",PART,"parity_blood.teleport","具名平面移动门槛与4d6反击，有直接可调用方法。","一般行军或敌方未宣告传送时不给伤害；并非每种已出版敌人位移都带该回调。")
cover("Blood Hunter","Pact Magic|Revealed Arcana|Unsealed Arcana|Otherworldly Patron",INPUT,"casting_book.grant_rows / spell_growth / prepare.raw_profile","九位宗主分开开卡；7级专属法术实际契约位且1/长休，15级为独立1/长休。")
cover("Blood Hunter","Rite Focus|Mystic Frenzy|Brand of the Sapping Scar",PART,"source_actions_runtime.mjs / parity_blood.mjs / combat.mjs","具名宗主的主动治疗、速度、守势、暴击、附伤与降敌至零分别查实际命中、目标、资源。7级戏法后另付附赠攻击。","通用场的掩护、飞行、额外感知和恐惧传播只在有相应几何、目标或任务需求时有效。")
cover("Blood Hunter","Blood Curse of the Souleater|Blood Curse of the Howl",RUN,"parity_blood.soulOnZero / parity_field_control.fieldControl","宗主见到有资格的30尺内目标降零，或狼裔的嚎叫真实失败至少5，单一血咒池。")
cover("Blood Hunter","Hybrid Transformation|Advanced Transformation|Stalker's Prowess|Brand of the Voracious|Hybrid Transformation Mastery|Heightened Senses",PART,
      "parity_blood.shift / lycanStart / adjustWeapon / characters.speed","变形附赠启动、再生、最近的实际生物、速度与烙印命中优势分别处理。","强迫攻击有实体才结算；银制／魔法攻击需相应来源标志。")
cover("Blood Hunter","Mutagens|Mutagencraft|Formulas",RUN,"parity_profiles.build / parity_blood.drink / characters.stat","逐级已知与实际调制分开，冷启动逐次附赠饮用，已有简报可预用。不同属性、移速和豁免副作用有实际成本。")
cover("Blood Hunter","Aether Walk|Blood Curse of the Exorcist",FIELD,"parity_utility.field_options","实体穿越和净除已有魅惑、恐惧或附身单列，均需实际必要情形。")
cover("Blood Hunter","Rite Revival",RUN,"parity_blood.injured","确有活动血祭，非即时死亡才回到1 HP并终止全部血祭。")

cover("Illrigger","Baleful Interdict|Master of Hell|Infernal Conduit",TEST,"parity_illrigger.mjs / parity_checks.mjs","封印限次、30尺与他人真实伤害，火狱三模式范围、导管触及自损均有支付与负控。","成组额外命中要有真实阵形，未知分隔不复制整组。")
cover("Illrigger","Combat Mastery|Interdiction|Interdict Boons",INPUT,"parity_profiles.build / granted_boons","Lies与Inexorable择一；本职付费boons 1/2/3/4与契约额外boons分账。")
cover("Illrigger","Forked Tongue|Forked Tongue Improvement",FIELD,"parity_utility.field_options","口语、读写、实际交谈语言与意图洞察分别核对，换一门已知名称的语言须长休。")
cover("Illrigger","Blood Price|Terrorizing Force|Superior Interdict|Infernal Majesty",RUN,"parity_illrigger.saveBonus / weaponDamage / startMain","失败后付生命骰、命中每击附伤、忽略抗性、高等级附赠启动的10分钟形态。","死亡后在地狱重组身体属跨日剧情，现场不视为立即复活。")
cover("Illrigger","Invoke Hell|Enervating Spell|Spellblade|Honey-Sweet Blades|Turncoat|Grand Strategist|Punishment|Embolden Allies|Vitalize|Master of Disguise|No Escape",PART,"parity_illrigger.mjs / parity_field_control.mjs / parity_checks.mjs",
      "同一契约的两项共用一次短／长休。实际施法附弱化、法剑、蜂蜜之刃／叛变、受击反射、群疗／检定增益等按行动触发。","部分位移、伪装和契约独有交涉仍取决于实际地点或NPC。逐契约表详列。")
cover("Illrigger","Asmodeus's Interdiction|Moloch's Interdiction|Dispater's Interdiction|Sutekh's Interdiction|Belial's Interdiction",PART,"parity_profiles.granted_boons / parity_illrigger.mjs","7/13/18具名免费奖励独立于付费名额。","列在同一张卡不代表每项奖励均在既有战斗窗口实际触发。")
cover("Illrigger","Marked for Death|Strike from the Dark|Doomed to the Shadows|Deathstrike|Exsanguinate|Devastator|Quid Pro Quo|Umbral Killer",PART,
      "parity_illrigger.mjs / parity_field_control.fieldControl / characters.speed","检验印记、优势和光线，反应使攻击暴击或盟友执行实际一击；放逐可阻碍原地动作。","阴影返回、召来判官及某些条件状态并未一律折成额外伤害。")

cover("Pugilist","Fisticuffs|Haymaker|Bloodied But Unbowed|School of Hard Knocks|Moxie-Fueled Fists|Dirtier Tricks",TEST,"parity_pugilist.mjs / parity_checks.mjs",
      "17级使用完整2d6。Haymaker先付、命中退、击中时最大化本次伤害骰。Sucker Punch命中后才转3倍骰；附赠徒手不继承拳套加值。")
cover("Pugilist","Moxie|Dig Deep|Dig Deeper|Down But Not Out|Pugnacious|Fighting Spirit|Unbreakable|Shake It Off|Peak Physical Condition",PART,
      "parity_pugilist.mjs / parity_actions.mjs / physiology.scores","真实附赠、短休、长休、反应与已支出气概，降至0和主动承受力竭独立处理。","状态必须由场景实际提供，不能预设每场都会濒死或带力竭。")
cover("Pugilist","Iron Chin|Herculean|Heavy Hitter|Swagger Streak|Groundwork|Heavyweight|Clean Finish|Knock Out",PART,
      "physiology.armor / parity_field_control.fieldControl / parity_utility / source_actions_runtime.afterSkill","搬运与跳跃阈值、失败检定、真实擒抱/推撞或击昏均保留门槛。","先前回合结束已有擒抱才可用Clean Finish；普通限制移动不算阻断原地动作。")
cover("Pugilist","Brawler's Best Friend|Mutt With Moxie|Coordinated Attack|Hound's Best Friend|Off the Chain",TEST,
      "parity_hound.mjs / companions.intercept / parity_checks.mjs","犬有独立HP、坐标、盔甲与反应。协调打击是主人命中附伤，犬自己的咬噬另记部署。","恢复死犬需要1分钟与两点气概，后续长休可重新结契。")
cover("Pugilist","Dread Hand|Grotesque Growth|Fountain of Viscera|Salty Salute|Dirty Tricks|Channel Divinity|Lay On Hands|Ravaged But Resolute|Hallowed Hands|Bare Knuckle Boxer|Cross Counter|Combo Maker|Combo Breaker",PART,
      "parity_pugilist.mjs / typed_actions.healChoice","已实现的满骰、重掷、拦截、血池、触及处决或共享引导须实际支付。","具名选择都有原文；未在中央战术采纳的替代选项单独记录。")

cover("Psion","Attack Mode|Defense Mode","旧版孤条，不取得","parity_profiles.REMOVED_PSION_MODES / characters.active","WotC 2025-10-02明确移除旧模式。Sharpened Mind中同名段落仍属于一项付费训法。")
cover("Psion","Psionic Discipline|Psionic Discipline Options|Psionic Power|Psionic Restoration",TEST,"parity_profiles.PSION / parity_psion.mjs / parity_checks.mjs","11项选出实际2–6种；同回合竞争，失败未转成功的适用骰同规则退款。1分钟冥想另有每日唯一成本。")
cover("Psion","Spellcasting",TEST,"spell_growth.history / parity_profiles.PSION / parity_checks.mjs","五张固定毕业卡各付一个不同九环名额，均按真实职业环位与逐级替换，昂贵材料仍保留。")
cover("Psion","Subtle Telekinesis|Telepathic Connection|Telekinetic Propel|Psionic Surge|Psionic Reserves|Enkindled Life Force",PART,"parity_utility.field_options / parity_psion.mjs / parity_field_control.mjs",
      "可见目标、技能动作、真实能量骰与生命骰池，先攻只有低于4枚才补足。免费推5尺有实际反例。","念动力操纵对象、投掷物、主观知情等任务门槛不从技能成功率反推。")
cover("Psion","Bone Blade|Flesh Maul|Viscera Launcher|Organic Weapons|Mutable Form|Extra Attack|Flesh Weaver|Life-Bending Weapons|Telekinetic Techniques|Stronger Telekinesis|Telepathic Distraction|Telepathic Bolstering|Bulwark Mind|Scramble Minds|Mass Teleportation",PART,
      "parity_psion.mjs / parity_actions.move / parity_field_control.mjs / combat.physical","固有肢体、位移敌人或队友、伤害与医疗分开结算。反应/能量随实际结果支付。","固定冒险之外的特殊变身、密语及混乱行为需具名对象。")

cover("Magus","Spellcasting|Weapon Mastery|Fighting Style|Archmagus",INPUT,"spell_growth.history / characters.weapon_sheet / physiology.scores","本职取得、武器权益、主副属性与20级永久成长。")
cover("Magus","Esoteric Eye|Magical Recovery|Mystic Mark|Rite of Return|Sigil Surge|Sword and Sorcery|Spell Surge|Sorcerous Shielding",PART,
      "parity_other_actions.mjs / combat.mjs / parity_actions.afterSpell","印记先占用实际槽位，附赠释放、近战和戏法、最高六环日能力与返还槽位有不同费用。","当前预案在Aegis/Enspell间选择；没有把同时维持二印的上界直接计入。")
cover("Magus","Arcane Ability|All-Seeing Eye",FIELD,"source_actions_runtime.afterSkill / parity_other_fields.options","失败才加INT和最高未耗环位；真视消耗附赠、眼的次数和长休唯一权。")
cover("Mystic","Psionics|Psionic Disciplines and Talents|Using a Discipline|Psionic Mastery (1/Day)|Psionic Mastery (2/Day)|Psionic Mastery (3/Day)|Psionic Mastery (4/Day)",PART,"source_actions_psionics.sheet / body_pools.class_pack / typed_actions.mjs","两个固定训法组合、普通灵能点上限与特殊灵能点池分别结算。","仅具体已接的攻击、支援、心灵恢复能进入模拟；不把整页训法全部算作可执行。")
cover("Mystic","Telepathy|Mystical Recovery",FIELD,"parity_other_fields.options","可见且懂一门语言才传意。自疗必须已经花灵能点，再花附赠。")
cover("Mystic","Potent Psionics (1d8)|Potent Psionics (2d8)|Psionic Body",PART,"parity_other_actions.weaponRider / incoming","自己回合实际武器命中与个人防御可计。","死亡后离散、同位面数日后归来不能算现场救醒。")
cover("Warlord","Battlefield Presence|Leadership Dice|Warlord's Expertise|Extra Attack|Prepare for Battle|Press the Attack|Warlord's Intuition|Shift the Field|Unbreakable Will|Tireless Leader",OLD,
      "warlord_rules.py / warlord_runtime.mjs / warlord_fields.mjs / warlord-field-controls.csv","作者印本的真实盟友、攻击、反应、先攻与支援骰；独立岗位另有既有专项。")
cover("Gunslinger","Fighting Style|Weapon Mastery|Critical Shot|Extra Attack|Overkill",INPUT,"characters.weapon_sheet / physiology.weapon_attacks","按枪型区分初始加值、暴击阈值、11级武器骰。")
cover("Gunslinger","Risk|Quick Draw|Gut Shot|Cheat Death|Dire Gambit|Headshot",PART,"parity_other_actions.mjs / typed_actions.bonusSwings","命中、暴击、预算与零生命触发。","不是每个风险动作都有独立几何场景；实用骰型随印本进阶。")
cover("Monster Hunter","Monster Grimoire|Improved Monster Grimoire|Expert Strike|Weapon Mastery|Fighting Style|Extra Attack",INPUT,"parity_careers.career / characters.weapon_sheet / parity_other_actions.crit","两类起步、6级第三类、13级第四类；命中与伤害上的INT按真实武器结算。")
cover("Monster Hunter","Studied Response|Slayer's Aid|Knowledgeable Defense|Lair Sense|Grave Strike",PART,"source_actions_runtime.incomingAttack / parity_other_fields.options / parity_other_actions.finishHit","可见来袭前的实际单击、盟友的反应与已研究类型。处决DC按实受伤害并封顶30。","区域/巢穴/传奇动作只有在给出来源时获得相应免伤。")
cover("Kindred","Blood Potency|Feed|Kindred Biology|The Beast|Bestial Fury|Kindred Feat|Vampiric Will|Efficient Feeding|Ancient Awakening",PART,
      "parity_careers.career / parity_kindred.mjs / parity_checks.mjs / physiology.scores","固定取得的专长、真正捐血者或可进食目标、日晒和血点持久消耗。","所选所有专长的附带召唤、优势变现或感官范围并非任意场景都会触发。")
cover("Apothecary","Apothecary Magic|Greater Formula (6th)|Greater Formula (7th)|Greater Formula (8th)|Greater Formula (9th)|Additional Greater Formula (6th)|Additional Greater Formula (7th)|Miraculous Recovery",PART,
      "actors.preparedFormulas / character_spells.py / body_pools.class_pack","本轮主线独立整合正式常备表、具名高环配方、实际恢复窗口。","核对同一长休不得复制多个同环公式；主线收据对应该入口。")
cover("Tamer","Monster Trainer|Pocket Familiar|Soul Bond|Tame Creature|Tamer Companion Summary|Bolster|Psychic Bond|Spellcasting|Pocket Family I|Pocket Family II|Pocket Family III|Pocket Family IV|Pocket Family V|Multiattack|Alpha Strike|Wilful Blows|Switcheroo|Summon the Horde",OLD,
      "source_actions_companions.py / tamer_commands.mjs / commanded_turn.mjs / companion-evidence.md","具名契约、实际拥有的器皿、指令、成体、伤害归属、生命/反应、冷启动等均有原专项控制。","三伙伴为已真实取得第三份契约的条件线路。")
cover("Expert Sidekick","Bonus Proficiencies|Expertise|Reliable Talent|Sharp Mind",INPUT,"physiology.side_template / native_skills / save_profs / characters.rules","真模板、训练技能、是否加熟练及最低骰面。")
cover("Expert Sidekick","Helpful|Inspiring Help|Inspiring Help Improvement|Coordinated Strike",PART,"source_actions_runtime.beforeSkill / parity_other_fields.options","队友协助与激励帮助需要真实合格受益者；11/20级加1d6/2d6。","同一目标的协同打击不是通用每击2d6。")
cover("Warrior Sidekick","Martial Role|Bonus Proficiencies|Extra Attack|Extra Attack Improvement|Improved Critical|Improved Defense",INPUT,"physiology.side_weapon / armor / weapon_attacks","模板与攻击/防御岗位分别固定。","守护路线给近侧敌人劣势需要旁边有实际被攻击的另一人。")
cover("Warrior Sidekick","Battle Readiness|Second Wind|Second Wind Improvement|Indomitable|Indomitable Improvement",RUN,"parity_other_actions.initiativeEdge / prepare / failedSave","战备、受伤后的附赠与真实短/长休次数。")
cover("Spellcaster Sidekick","Bonus Proficiencies|Spellcasting|Potent Cantrips|Empowered Spells|Focused Casting",PART,"sidekick_options.py / prepare.py / combat.readyCombat / Actor.hit","出身模板与职业法表分开，20级伤害不打断专注。","选定学派的实际环法伤害/治疗需要与不可升环的模板能力分别检查。")
cover("Captain","Fighting Style|Extra Attack|Valiant",RUN,"characters.weapon_sheet / parity_other_actions.failedSave","单手武器和未计熟练的豁免有独立数值。")
cover("Captain","Leadership|Aura of Valour|Aura of Courage",PART,"parity_other_fields.options / parity_other_actions.weaponRider","同一实在场的30尺友方临时生命、10尺近战命中或抗恐惧。","不免掉冒险阶段的Dread Shadow。")
cover("Champion","Fighting Style|Extra Attack|Extra Attack (2)",INPUT,"characters.weapon_sheet / physiology.weapon_attacks","10级三击，弓手的具体主属性及武器。")
cover("Champion","Surge of Vigour|Indomitable",FIELD,"parity_other_fields.options","短休一次附赠选择攻击、移动、闪避或恢复，以及9级免两种状态。")
cover("Messenger","Folk-Lore|Tireless and Swift|Errand Runner|Uncanny Dodge",PART,"parity_other_fields.options / characters.speed / parity_other_actions.incoming","中土传统习俗、旅途疲劳、真实速度、可见来袭的反应。")
cover("Messenger","Sneak Attack|Unarmoured Defence",INPUT,"body_pools.class_pack / physiology.armor / typed_actions.extraDamage","正确身体和敏捷武器上才有潜袭。")
cover("Scholar","Unarmoured Defence|Expertise",INPUT,"physiology.armor / extra_exp","无甲防御和实际两组专精。")
cover("Scholar","Rhymes of Lore|Rhymes of Lore (d8)|Rhymes of Lore (d10)|Unending Rhymes|Unfailing Rhymes|Cunning Mind|Hands of a Healer|Hands of a Healer (d8)",PART,
      "source_actions_runtime.beforeSkill / afterSkill / parity_other_fields.options","1分钟内有真实听者、奖励骰不叠加，治疗只乘实际休息中花掉的HD。")
cover("Treasure Hunter","Expertise|Reliable Talent|Unarmoured Defence|Sneak Attack",INPUT,"physiology.extra_exp / characters.rules / body_pools.class_pack","熟练、最低10骰、合格潜袭伤害。")
cover("Treasure Hunter","Cunning Action|Uncanny Dodge",PART,"parity_other_fields.options / parity_other_actions.incoming","附赠机动和受击反应有独立时机。")
cover("Warden","Shadow-Lore|Warded Lands|Rumour of the Earth|Warded Lands improvement|Shadow-Lore improvement|Long Stride",PART,"parity_other_fields.options / setting_days.mjs / characters.speed / parity_other_actions.weaponRider","真实选择地域、种类、足迹/方向与人数的不同权限；选定本地以外的标准题不凭名称给分。")
cover("Ranger (Revised)","Fighting Style|Favored Enemy|Greater Favored Enemy|Natural Explorer|Primeval Awareness|Spellcasting",PART,"characters.weapon_sheet / parity_careers.career / parity_other_actions / parity_other_fields.options","选定类别、一次真实先攻/敌人是否行动、1小时旅程或1分钟集中感知的条件分开。","搜索报告的方位人数不等于完整侦察或提交证据。")
cover("Ranger (Ambuscade)","Fighting Style|Natural Explorer|Primeval Awareness|Extra Attack",PART,"characters.weapon_sheet / parity_other_fields.options","雷达的扩展半径须为自选地形，且需真实游侠法术位。","具名原初警觉不保证此短篇试验职业有可付的环位。")
cover("Ranger (Ambuscade)","Ambuscade",TEST,"ambuscade_turn.py / ambuscade-turn-rules.csv / ambuscade-turn-receipts.csv","1–5级，在所有常规先攻回合之前结一次独立Attack或Hide。已受突袭、同场延续、没有射程或掩护分别检验。")
cover("Captain","Valiant",TEST,"parity_joint_skills.passive_save_bonus / parity-joint-skill-checks.csv","3–10级的实际未熟练豁免加半数熟练向下取整。已熟练、不足3级与无对应检定分别保留原值。")
cover("Pugilist","Unbreakable",TEST,"parity_actions.afterSave / parity_joint_skills.paid_save_reroll","14级，力敏体天然优势。失败后每次实际消耗一份Moxie，中央判读只重投一颗d20。","将重投视为重做整个有优势的豁免，会使单骰成功率1/2的结果从7/8提高到15/16，敏感性例单列。")
cover("Blood Hunter","Blood Maledict Improvement|Crimson Rite Improvement",INPUT,"body_pools.class_pack / parity_profiles.build / parity_blood.mjs","逐级可知血咒和血祭、同一血咒次数、取得的血术骰面。实际命中与启动仍从事件入口支付。")
cover("Blood Hunter","Blood Curse of Corrosion",PART,"parity_profiles.build / extension_damage_contracts","15级变异教团取得该特定血咒，和其他血咒使用同一池。","固定名单取得不等于五日中所有中毒、重复豁免与放大已见证。")
cover("Illrigger","Infernal Conduit Improvement",PART,"parity_illrigger.mjs / parity_field_control.mjs","导管真实目标、剩余骰数、自损与救醒已实测。","11级改进的力竭要求实际使用Devour且目标体质豁免失败。")
cover("Psion","Metamorph Spells|Psi Warper Spells|Psykinetic Spells|Telepath Spells",INPUT,"casting_book.grant_rows / spell_growth / prepare.raw_profile","各子职固定授予与普通准备分账。施法仍需本身的动作、环位及材料。")
cover("Psion","Potent Thoughts|Destructive Trance",PART,"extension_damage_contracts / parity_psion.mjs","有具名法术路线的正式伤害分别处理术法额外骰和法术加值。","正式DPR命中不能替代每个非伤岗位的达成证据。")
cover("Apothecary","Esoteric Theories",PART,"extension_damage_conditions.theories / source_actions_chassis.py","逐级买入满足先决条件的所选理论，固定专业之间不共享全部理论。","武器、法术伤害与独立题只采已实施的单项。")
cover("Kindred","Improved Feed",PART,"parity_kindred.feed / source_actions_chassis.py","实际可供血生物、血量上限、有限血点、手可及的实际目标。","门槛满足后才发生附赠进食；没有捐血者的场合分开。")
cover("Messenger","Tireless and Swift improvement",FIELD,"parity_other_fields.options","10级真实完成短休可去一层力竭；旅途豁免才加相应数值。")
cover("Warden","Fighting Style",PART,"characters.weapon_sheet / parent source table","确有该武器与对应路线的命中、属性与战斗风格。","所选风格以具体人物卡为准。")
cover("Ranger (Revised)","Foe Slayer",PART,"extension_damage_tactics / parity_other_actions","终阶与所选宿敌对应的真实命中/附伤。本职只有在获印刷等级才能入场。")
for family in ("Expert Sidekick","Gunslinger"):
    cover(family,"Evasion",PART,"source_actions_first.py / source_actions_chassis.py / parity_other_fields.options","真实免伤须面对允许DEX成功减半的来袭，固定协力者模板保留。","独立题和所有事件着弹处未逐一证成。")

def classification(s,lv,r,declared):
    n=r["name"]
    if s.cls=="Psion" and n in REMOVED_PSION_MODES:return RULES["Psion"][n]
    if n in ("Ability Score Improvement","Epic Boon","Virtue"):return INPUT,"physiology.scores","逐级属性及预先固定提升。","文化专长的其他可选效果不自动兑换为各岗位成功。"
    if n==s.name or n.lower().endswith((" feature"," subclass"," tradition"," order"," path"," way"," oath"," title"," speciality"," specialization")) or n in ("Sidekick Class","Diabolic Contract","Training Paradigm","Occult Practice","Ranger Conclave","Craft or Virtue","Crafts"):
        return "结构或选择入口","原文具名下属特性","进入实际所选子职或模板，具体能力在对应行。",""
    if n in RULES[s.cls]:return RULES[s.cls][n]
    if n=="Extra Attack":return INPUT,"physiology.weapon_attacks / characters.attacks","真实Attack动作的次数。","不会凭反应或一次附赠获得全部次数。"
    if n=="Spellcasting":return INPUT,"character_spells / spell_growth / prepare.spellmetadata","真实法表、环位、准备及可换断点。","技能题和战斗需分别核施放限制。"
    return OPEN,"原文对象及单项声明",("已有描述型操作："+", ".join(declared)) if declared else "已定位源文，没有通过本轮具名执行对照。","不按源文关键词、描述行数或0分代替实际效果。"

def run():
    ss=catalogue()[0];rows=[];subject=defaultdict(Counter);isbase={}
    for s in ss.values():
        if s.cls in CORE or s.group in ("旧中文档案对照","同书本职配对对照") or not s.base and s.cls not in FOCUS:continue
        sources={}
        for _,c in cards(s.key,s.limit):
            for e in c.effects:sources.setdefault(e["name"],set()).add(e["kind"])
        for level,r in s.features:
            if level>s.limit:continue
            n=r["name"];kinds=sorted(sources.get(n,()))
            status,path,desc,limit=classification(s,level,r,kinds)
            text=plain(r.get("entries",[]));sha=hashlib.sha256(text.encode()).hexdigest()
            rows.append((s.key,s.cls,"本职" if s.base else "子职",s.source,level,n,status," / ".join(kinds),path,desc,limit,str(s.path.relative_to(ROOT)),sha))
            subject[s.key][status]+=1;isbase[s.key]=s.base
    write("parity-source-features.csv.gz",["真实身份","本职","层","版本","等级","具名原文","执行证据状态","已有声明种类","对应入口或收据","兑现门槛","仍需注意","原件","特性原文SHA256"],rows)
    used=sorted({r[6] for r in rows})
    write("parity-source-coverage.csv",["身份","层","原文行数",*used],[(k,"本职" if isbase[k] else "子职",sum(groups.values()),*(groups[x] for x in used)) for k,groups in sorted(subject.items())])
    print(len(subject),"real identities,",sum(isbase.values()),"base chassis,",len(rows),"printed feature/level records",Counter(r[6] for r in rows))
if __name__=="__main__":run()
