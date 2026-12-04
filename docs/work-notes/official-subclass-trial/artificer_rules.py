def register(d):
    cls="Artificer"
    d(cls,"Alchemist","""Experimental Elixir|case=elixir|休后免费灵药随机；花一个动作和一环位才能指定。医治可由邻伴用附赠喂，与治愈真言分开。
Alchemical Savant|healingmod=prime|持炼金工具施法时给一次真实治疗骰加智力；储法物品由持有者产生效果，不另加一遍。
Restorative Reagents|restore=poison,paralysis|九级可免槽次级复原，日次数为智力修正；照付动作并核对要解除的状态。
Chemical Mastery|case=cauldron|免疫自身中毒不能代替治疗另一位中毒者；大锅产生的药水需有相应时间。
Tools of the Trade|case=potioncraft|制药工时减半；固定造门题没有药水委托。""")
    d(cls,"Armorer","""Arcane Armor|armor=heavy-shield|能穿重甲而不受力量需求影响；盾牌与普通装备仍按同一角色的库存核对。
Extra Attack|extraattack=2|五级攻击动作两击；本人施法时不能同时取两击。
Guardian|temp=level!@守护;case=guardtarget|浴血时以附赠取职业等级临时生命；雷霆脉冲要先命中，且只妨碍打其他人的攻击。
Dreadnaught|stop=ground/slow!/1@无畏|先增大到足以高过目标一个体型，再用专属武器命中推十尺。普通走廊的短余量才能直接截停。
Infiltrator|speed=5@潜入;stealth=adv@潜入|潜入型加五尺并给隐匿优势，普通轻便装备才保留净优势。三件型号不可同时穿。
Improved Armorer|case=armorplan|九级额外名额在长休时只能造护甲。12–13级四颗宝石用尽后，可牺牲仍有魔法的护甲、花转变和启动两个动作，在空出的普通名额得到第五只元素。
Perfected Armor|flight=70!@潜入;case=guardianpull|潜入型以附赠飞行到本回合末；守护型拉人触发在对方回合结束，不能倒推打断他刚做完的治疗。""",modes=("守护","无畏","潜入"))
    d(cls,"Artillerist","""Eldritch Cannon|temp=1d8+prime!;guard=1d8+prime;case=cannon|炮台先以魔法动作建造；防御者模式以附赠给十尺内受护者临时生命。已经倒地仍须真实治疗。
Fortified Position|reactarmor=2!;case=halfc|防御阵地对炮旁盟友提供半身掩护。两炮共用一次附赠，每次重建仍按实付槽。
Explosive Cannon|temp=2d8+prime!;guard=2d8+prime;case=selfdestruct|9 级起防护者给出的临时生命为 2d8 加智力修正。炮受伤后可用反应引爆，消耗炮体并与护盾术和灵光一闪竞争。
Tools of the Trade|case=wandcraft|魔杖制造缩短工期；这笔收益只适用于相应制造任务。""")
    d(cls,"Battle Smith","""Steel Defender|attackdisadv=0;case=deflect|守卫须位于攻击者五尺内才能用反应使袭击别人的一击劣势。按守卫在旁的近身任务测试。
Extra Attack|extraattack=2|两击不占守卫自己的反应。元素路线须重新取得能用智力挥动的魔法武器。
Arcane Jolt|case=healhit|本人以魔法武器命中或守卫命中后，选择附伤或三十尺内治疗，不同时取得两种结果。
Improved Defender|case=improvedjolt|十五级治疗与附伤升到四个d6；守卫被摧毁或未能命中时没有这次救援。""")
    d(cls,"Cartographer","""Adventurer's Atlas|initiative=3/d4;case=maps|地图持有者先攻加d4，同位面能知道彼此位置。无视视线与掩护的选取仍须满足距离。
Mapping Magic|case=mapjump|花一半移动，传到十尺内或三十尺内持图队友身边；不能把整队一起传送。
Ingenious Movement|case=flashmove|灵光一闪触发时可连带位移自己或一位自愿者。没有失败检定触发时不能作为随用投送。
Superior Atlas|negate=0;case=maprescue|地图持有者归零且未被直接杀死时可毁图保命并传到另一持图者旁；同一张图只救一次。
Tools of the Trade|case=scrollcraft|抄卷轴的工时减半；列表资格、材料与语言仍要满足。""")
    d(cls,"Reanimator","""Reanimator's Skill Set|case=sparewake|以自己的维生术使目标回复职业等级HP，可用智力修正次。射程按戏法进阶；这是真正的隔位救醒。
Strange Modifications|case=origin|伙伴代施法原点仍用本人的感官与施法动作。五级选传导时会放弃凶猛改造。
Macabre Modifications|stop=ground/slow!/1@臃肿;case=companionmode|九级可选两项。臃肿依赖伙伴命中推十尺；枯瘦攀爬的是伙伴，本体不因此过墙。
Refined Reanimation|case=transferlife|十五级可免材料和槽复活死者一次；转移生命用反应并摧毁伙伴，须核对受伤当时的伙伴生命。""",modes=("臃肿","枯瘦"))
