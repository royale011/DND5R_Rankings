"""功能复核中补入的次级特性。每条均以同版生效对象作键。"""
def register(add):
    data={
"Barbarian":{
"Elements":[("Raging Elements","","冰怒、熔岩与闪电按一次狂暴选择；后续对应伤害类型才兑现连锁。"),("Elemental Overload","","十四级追加范围与控速按对应元素选项；追加伤害引用正式DPR。")],
"Spiritual Guardian":[("Spiritual Protectors","stop=ground/slow/1","命中后选择缓慢精通或干扰敌人攻击其他人。")],
"Wild Magic":[("Magic Awareness","","侦测六十尺内未被全掩护的魔法，不给施法内容或远地证据。"),("Wild Surge","","随机表包含位移、防护和范围伤害；在随机发生前不能承诺任意效果。")],
"Beast":[("Infectious Fury","","命中天然武器后才可尝试令目标用反应攻击另一生物，对没有反应的目标只剩其他效果。")],
"Giant":[("Giant Power","","取得巨人语或替代一门语言，以及元素戏法；题面未把未知语言固定为巨人语。")],
"Storm Herald":[("Shielding Storm","","十级才把当前环境的抗性给予灵光中的指定盟友，元素伤害类型仍取决于环境。")]},
"Bard":{
"Creation":[("Mote of Potential","case=motecheck","激励用于属性检定时再掷激励骰取高，费用仍是一颗；用于豁免时改给临时生命。")],
"Dance":[("Inspiring Movement","","敌人结束回合贴身时用反应与激励，让本人和一名队友分别付反应移动半速。")],
"Glamour":[("Unbreakable Majesty","case=majestymiss","光环开启后，敌人在该回合首次命中时须再过魅力豁免，否则改为失手。")],
"Moon":[("Eventide's Splendor","carry=remote/single/30","启用月食时获激励者用自己的反应传送三十尺，受用者要看见终点。")]},
"Cleric":{
"Knowledge":[("Divine Foreknowledge","skilladv=Persuasion,Intimidation,Perception,Investigation,Survival,Stealth/1!;saveadv=all/!","以附赠开启后持续一小时，本人所有D20检定有优势；日用或以六环以上位恢复。")],
"Arcana":[("Student of Arcana","proficient=Arcana","选奥秘熟练；没有自动获得调查专精。")],
"Grave":[("Circle of Mortality","case=graveheal","应按RHW新版区分对已损血目标的额外黯蚀与对零血目标的治疗。")],
"Life":[("Blessed Healer","","以位治疗别人时给自己回血，六名战间伤员题没有额外第七名伤员。")],
"Order":[("Channel Divinity: Order's Demand","","命令魅惑并令目标丢下持物。有替代法器或无需材料的法术时仍可施法。")],
"Peace":[("Implement of Peace","proficient=Persuasion","从洞悉、表演、游说中选取一项；已有游说时不再重复熟练。")],
"Twilight":[("Bonus Proficiencies","armor=heavy-shield","重甲与军用武器训练独立于引导庇护。")]},
"Druid":{
"Wildfire":[("Cauterizing Flames","","小型以上生物死亡后在指定位置留下火焰，须在火焰消散前有人进入该格。")],
"Land":[("Nature's Ward","","免疫本人中毒并抵抗当前土地的一种伤害，不会解除队友中毒。")],
"Stars":[("Star Map","case=guidance","从星图得到神导术与光导箭；底盘已具备神导的情形只保留光导箭的实际新增。")]},
"Fighter":{
"Champion":[("Improved Critical","case=champion-crit","重击阈值变化也会改变实际伤害引发的专注DC；对射程内常驻弓击逐骰复查。")],
"Banneret":[("Inspiring Commander","","十八级增强回气与指挥；队友已经用过的反应仍不能再给一次。")],
"Battle Master":[("Know Your Enemy","","察知具名敌人的伤害免疫、抗性和易伤，不解决身份未知的历史事件。")],
"Cavalier":[("Unwavering Mark","","命中后标记目标使其攻击别人时可能劣势，离开骑士附近会切断保护。"),("Ferocious Charger","stop=ground/hit-save/1","先直线移动至少十尺并命中，再按力量豁免击倒，不是每击无条件摔绊。")],
"Echo Knight":[("Reclaim Potential","","分身被摧毁时、角色原无临时生命才能取得新的临时生命，不能靠同一存活分身续刷。")],
"Eldritch Knight":[("War Bond","","绑定武器可附赠召回，有位面限制；不能借召回把武器旁的生物一起传送。")],
"Psi Warrior":[("Telekinetic Thrust","stop=ground/hit-save!/1","灵能打击命中并支付后才可使敌人力量豁免，成功推离或击倒。"),("Telekinetic Master","","十八级取得心灵遥控并能以灵能骰恢复免槽机会，自己仍要专注。")],
"Purple Dragon Knight (Banneret)":[("Bulwark","","本人和盟友必须对同一精神效果都失败，并正在使用不屈，才可分享重掷。")]},
"Monk":{
"Mercy":[("Implements of Mercy","proficient=Insight,Medicine","洞悉、医药及草药工具训练；稳定与真正恢复生命仍分开。")],
"Astral Self":[("Arms of the Astral Self","","手臂显现后可改用感知进行力量检定与豁免；力量运动只给有实际合法检定的任务。")],
"Kensei":[("Path of the Kensei","","工具与艺术熟练不等于魔法物品制作用时减半。")],
"Ascendant Dragon":[("Ascendant Aspect","","终局盲视与强化吐息的对象不同；十尺盲视不提供远地情报。")]},
"Paladin":{
"Ebon Blade":[("Death Coil","selfheal=deathcoil!","本人从一级起就是亡灵，可在来袭前用一次附赠以死亡缠绕自疗。最大单次骰数取魅力，十四级起再加职业等级。活人队友仍无此资格。")],
"Conquest":[("Conquering Presence","","引导使周围生物作感知豁免；真正速度归零还需七级恐惧灵光。")],
"Glory":[("Living Legend","skilladv=Persuasion,Intimidation/1!;saveadv=all/!","开启十分钟化身后魅力检定有优势，失败豁免可另用反应重掷。")],
"Redemption":[("Emissary of Redemption","case=peaceavatar","未主动攻击、施法或伤害该敌人时抗其伤害；主动破除和平条件会失去对该敌人的效果。")],
"Ancients":[("Elder Champion","temp=10!;case=ancientcasting","终局化身提供回合开始治疗、光环内敌方豁免劣势与动作法术改附赠。")],
"Crown":[("Champion Challenge","stop=ground/save!/4","附赠引导，失败者不能自愿远离超过三十尺；仅在终点确实位于三十尺界外的跑者题兑现。"),("Exalted Champion","physicalresist=0!;teamsave=far/fear/advantage","一小时化身才有非魔法物理抗性和队友感知豁免优势。")],
"Noble Genies":[("Marid's Surge","","命中并付至圣斩与引导后才可令近处目标豁免推离；不能同时选道君的擒抱。"),("Aura of Elemental Shielding","","一次只选酸、冷、火、电、雷中的一种，在自己的灵光中给队友抗性。")],
"Watchers":[("Mortal Bulwark","","化身的真实视觉与对特定异界生物的驱逐须分别适用。")]},
"Ranger":{
"Demon Hunter":[("Soul Cleave","","用一次真实攻击和碎片换近距范围，只有敌人豁免失败才得到对应的自疗。"),("Torment","","与已标记的敌人对应，不能预先把目标视为已标记。")],
"Fey Wanderer":[("Fey Reinforcements","","以缩短持续换不占专注的召唤妖精；妖精有自己的回合与生命。")],
"Horizon Walker":[("Distant Strike","","攻击前实际闪现才算十尺机动，附加攻击还要求不同目标。")],
"Swarmkeeper":[("Mighty Swarm","","十一等级推移成功后可同时击倒；若选择移动自己则取得另一项防护。")],
"Winter Walker":[("Frigid Explorer","","冰雪地形与所获感官依据具体任务，不能自动跨越位面。")]},
"Rogue":{
"Phantom":[("Tokens of the Departed","saveadv=con/","持有灵魂饰品才可获得体质与死亡豁免优势；用饰品问询或毁掉后须更新库存。")],
"Soulknife":[("Psychic Veil","case=invisible","十三等级以动作隐形，攻击或施法会终止；仅本人隐形仍须防声音与其他感官。")],
"Scion of the Three":[("Aura of Malevolence","","有意志、距离及阵营选择的灵光，收益随当前神祇而变。")]},
"Sorcerer":{
"Aberrant":[("Warping Implosion","","十八级动作自传并吸引附近敌人，跨越后不再保有该次主动作。")],
"Divine Soul":[("Unearthly Recovery","case=halfheal","十八级浴血时附赠恢复半数最大HP，每长休一次。")],
"Draconic":[("Elemental Affinity","","抗性与法术附伤取所选龙类元素，一次自己受普通物理攻击不触发。")],
"Storm":[("Wind Speaker","","原初语及其方言是真实语言能力，不等于通晓所有外语。")]},
"Warlock":{
"Archfey":[("Bewitching Magic","","十四级以槽施惑控或幻术后可同时迷踪步，需先支付那个法术。")],
"Great Old One":[("Thought Shield","","可拒绝读心并获心灵抗性，属于防侦测任务。")],
"Fathomless":[("Tentacle of the Deeps","stop=ground/slow!/1","附赠召出或移触手并作近战法术攻击；命中减十尺移动，不能同时再用另一附赠。"),("Oceanic Soul","","水中跨语言互相理解有水域条件，普通官署不自动满足。")],
"Genie":[("Bottled Respite","","本人入容器一次，容器可被搬运或摧毁，不能把它当作无条件位面通道。")],
"Undead":[("Grave Touched","case=selfsupply","不需食物、水或呼吸的对象是本人；供应整个队伍仍有缺口。")]},
"Wizard":{
"Evoker":[("Sculpt Spells","","六级可在有环塑能法术范围内为可见盟友留出安全区域；正式清场靶默认只含敌人。本批另测两名队友身处同一火球。")],
"Bladesinger":[("Training in War and Song","","训练只给指定范围的近战军用武器，并可作法器，仍需空手、护甲和持用资格。")],
"Diviner":[("The Third Eye","case=readany","选高等理解可以阅读任何语言，仍须区分读懂与能够双向口答。")],
"Enchanter":[("Instinctive Charm","case=instinctmiss","三十尺内命中者感知豁免失败可使原攻击落空并重选另一合适目标，须用反应。")],
"Transmuter":[("Wondrous Alteration","","变身术常备且每天一次免槽，本体外形并非永久身份证明。"),("Potent Stone","","十级石头可给两个不同选项；体质豁免熟练不随第二个附加效果重复。")]},
"Artificer":{
"Armorer":[("Tools of the Trade","","重甲训练与护甲制造工时减半，不能加快非护甲制品。")],
"Battle Smith":[("Battle Ready","","只有魔法武器才可改用智力。占满仿制品位置的元素路线须另外取得合格武器。"),("Tools of the Trade","","铁匠工具与特定魔法武器制作工时单独归属。")],
"Reanimator":[("Reanimated Companion","","制造或复起伙伴需实际动作和工具；替伙伴付命令可能占附赠。")]},
}
    for cls,subs in data.items():
        for short,rows in subs.items():
            for feature,ops,note in rows:add(cls,short,feature,ops,note)
