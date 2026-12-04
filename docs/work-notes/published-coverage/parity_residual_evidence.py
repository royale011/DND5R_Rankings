"""Disposition of each previously unwitnessed printed rule and actual event receipts."""
from collections import Counter
from library import HERE,read,write

W={}
def same(names,kind,where,condition):
    for n in names.split('|'):W[n]=(kind,where,condition)

same('Cunning Action|Fleet of Foot','实际回合／位移','residual_choices.payDash','本人在现有回合可用附赠，真实旅程距离超出普通移动＋主动作疾走，但不超过再加一次速度。没有附赠机会的多人转移不能领它。')
same('Strength of Mind','人物卡与受控题','parity_residual_choices.defense_save、Actor.constructor','支援卡只在真的获得短休或长休后把感知熟练改为体质，同时失去感知加值。临场或战斗卡不调换。')
same('Consumptive Power','实际付费','residual_choices.rationPsi','普通/专用灵能点已用尽时，可每长休一次一次性用HP付整道训法。当前与最大HP同时减少。健康不足时继续保留生命。')
same('Improved Mutable Form|Stony Epidermis|Superior Stride|Unnatural Flexibility','一次启动三选一','residual_psion.mutable','10级后真付附赠和1枚灵能骰。控场／杀伤走已知伤害类型的抗性与专注；救援可选无甲疾走、攀游；调查可弯身。每次变形锁其一。')
same('Teleportation|Teleporter Combat','真实取得／支付','residual_psion.offer、payment、teleportStrike','先用原本免费迷踪步，再用一枚灵能骰刷新。附赠传送后限本人已备主动作灵能戏法，目的地必须可见、空闲且真正改善位置。')
same('Warp Propel','真实搬移与小组交付','residual_mobility.warp／field、parity_residual_final_checks.install','大型以下的可见自愿盟友，施者花附赠，落点须可见、未占用且与本人水平相距不超过30尺。T1水面单人交付可履约；适合的三人水平投送一回合只交付其中一人。水下还须先满足呼吸条件，原地失能题另衡量。')
same('Warp Space','真实范围和支付','residual_psion.shatter','只在实际施放粉碎音波、能指认10尺球以外而在20尺球内的新目标时花一枚灵能骰。没有第二个已知目标不追加。')
same('Duplicitous Target','真实攻击目标','residual_psion.swap','受击本人有反应，有愿意、可见、30尺内未失能替身才换位；对单人职责无可替换的演员。')
same('Rebounding Field|Enhanced Telekinetic Crush|Heightened Telekinesis','专项实掷','residual_psion.rebound、crush、offer','护盾实际把一次原命中转成失手才交一骰反弹，实际力场伤害同时成为临时HP。碾压和念动各用自己的施法/能量与持续条件。')
same('Mind Infiltrator','真实施法与专注','residual_psion.subtleThought、trial/scenes.mjs','确有侦测思想且身上已维持其他法术或有明示监视才花骰免专注/成分。读心无法签发本人自愿证词。')
same('Black Magic|Deal with the Devil','实际法术卡','parity_residual_choices.dread_magic、residual_dread.mjs','毕业在册为魔能爆、次级幻影与每日一次脆弱诅咒。拳套进攻在6级另取每休迷踪步，徒手守位取随意易容；同一长休不兼有三份选项。')
same('Bad Attitude|Muscle Mass','人物卡与受控题','parity_residual_choices.skill_add','恫吓保留原熟练并加力量；摔跤派选运动，原已熟练才升专精。运动专精不加到2024擒抱的豁免DC。')
same('Mean Old Cuss','实掷逐目标','residual_choices.salt','30尺内能看或听的多个目标各自WIS，真实附赠，每休一次。花3 Moxie才能再用；失败的敌方对其他目标攻击劣势至本人下回合。')
same('Meat Shield','受击事件','residual_site.guardianStance、combat.hostileTurn','必须正擒住另一具活体。它才提供掩护。第三者实际攻击失手、本人真付反应和Moxie才对被擒者重掷。')
same('Aura of Resilience','五日＋岗位＋守闸','residual_protection.saintField、parity_residual_ward.py','11级发动原Dig Deep并用每日一次团队灵光；只保护10尺内盟友、来源未失能时的BPS伤害。')
same('Deft Maneuver','实际专用附赠','residual_choices.maneuver、parity_residual_legacy.prepare_guard','18级额外附赠只准发动Risk机动。可在已有普通附赠支付后冲滚、保命或扇锤；普通附赠仍有独立支出。')
same('The Onus of Lycanthropy','战役许可','BH2022 原文、五日与17岗任务','此段说明感染者与教团的誓约、传播意愿和重新入会。给下属施加永久诅咒既缺教团授权，也没有本轮真实题目要求。')
same('Strange Metabolism|Exalted Mutation','状态资格与支付','residual_choices.mutant、ignoreSide、exalted','7级免除真实毒素伤害。附赠每日一次、只压一种当前突变的副作用。18级才可从同卡八种已知中以一换一，耗实际次数。')
same('Brand of Axiom','既有题内无目标','BH2022 原文、五日与配对怪物状态','需已施下本人烙印的目标正隐形、由幻术遮蔽或改变形态。实际战斗都从可见数据块入场，本轮脚本没有活动的这些敌方效果；普通幻术鉴定不等价。')
same("Asmodeus's Blessing|Hellish Versatility",'已有资格／实际动作','characters.trained、combat.physical','魔刃实际已学奥秘，7级同一攻击动作已可用本人一项已知邪狱戏法替一击。额外读写只限已由分叉舌取得的语言；无名未知文字仍无从指定。')
same('Submit|Vile Transmogrification','实掷与资源交换','residual_choices.submit、mendPacts','本人已知邪狱法术对受标记者，才可烧去已放两印施加豁免劣势。15级两种各一次的附赠转换各有方向、所需数量与现成资源。')
same("Charm Enemy|Moloch's Blessing|Let's Make a Deal",'五日／交互／支援','residual_choices.charmEnemy、beginDeal、parity_residual_legacy.add_deal_solver','标记人类目标可尝试CHA魅惑，伤害立刻解魅；不等于失能。固定游说已熟练才给专精，额外语言优势须听者真正懂得。交易付附赠与每日份额，下一次攻击或豁免成功得临时HP，失败的下次劣势不可抵消。')
same('Intransigent','来源可施行，题目未出现','residual_protection.immuneCharm、独立三人豁免','11级有意识时本人及10尺选定盟友免疫魅惑。独立防心控题的明示状态是恐惧，常规五日的Hypnotic Pattern由我方施放，不计到队友免疫。')
same("Dispater's Blessing|You Die on My Command!",'人物卡＋真实归零','parity_residual_choices.wearing_heavy、residual_protection.rescue','重甲按阶投入链甲、板条甲、板甲，盾与饰品各计一次。听令救援要求同伴刚跌零、未即死、听得见且在30尺；反应每休一次。')
same("Sutekh's Blessing",'真实探知范围','独立情报四问与Guide原文','宗教熟练、能定位120尺内有血生物并知类别。T1畜舍题要求认出哪种动物，单知Beast不能分型；T2密室800尺，T3证人已死，T4地点1500英里。透视上限由墙体厚度决定。')
same('Bloodstroke|Haemal Exchange','具体攻击与反应','residual_protection.bloodstroke、residual_choices.haemal','前者须由该武士的Exsanguinate授予且仍持有临时HP的盟友被近战命中；后者限60尺内受印者实际检定、本人反应和另一名30尺内盟友。')
same('Malleable Presence|Magnificent Presence','同伴命令与两种作用范围','residual_protection.commandPresence、presenceStart、presenceEdge','真实签下、在场的同伴距主人100尺内且主人实际发令。5级单体30尺逐轮WIS，17级选定姿态的15尺范围每长休一次；目标视线和实际攻击对象都要满足。')
same("Skirmisher's Stealth",'实跑未触发','ambuscade-turn-opportunities.csv、ambuscade-turn-rules.csv','须在本人回合开始时已经对特定敌人隐藏。四身份二批训练与确认的全部实际开局动作共179566次Attack，没有一条成功Hide。多个定向对照验证具备掩护时才可隐藏。')
same('Hide in Plain Sight|Vanish|Feral Senses','既有题内无该条件','修订游侠原文、trial/scenes、field-trial/jobs','静止隐匿要求这一轮没有移动，而既定探索检验要求穿行或交付；反追踪只阻止正在以非魔法追踪本人的敌方。冻结怪物均实例化为可见，未因隐形对受评者施加攻击劣势。')

def run():
    rows=[]
    for r in read(HERE/'parity-source-features.csv.gz'):
        if not r['执行证据状态'].startswith('本轮未证'):continue
        n=r['具名原文'];assert n in W,n
        nature,path,condition=W[n]
        rows.append((r['真实身份'],r['版本'],r['等级'],n,nature,path,condition,r['原件'],r['特性原文SHA256']))
    assert len(rows)==48 and {r[3] for r in rows}==set(W)
    write('parity-residual-source-dispositions.csv',['身份','来源','取得等级','规则原名','当前核验方式','实际入口或排除证据','付款、实战触发与限制','原件','原文SHA256'],rows)
    print(len(rows),'printed source dispositions',flush=True)
