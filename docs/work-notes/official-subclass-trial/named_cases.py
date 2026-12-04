"""共同44道小题之外的条件对照。成绩只归具体任务；条件EX另存。"""
from sourcebook import write,HERE,SUBS
from actor import Subject
from mechanics import *
from math import comb

def cases():
    rows=[]
    def record(key,level,axis,goal,base,result,unit,note,cert="条件对照"):
        rows.append([key,level,axis,goal,str(base),str(result),unit,note,cert])
    def spec(cls,short):
        return next(k for k,s in SUBS.items() if s.cls==cls and s.short==short)
    key=spec("Rogue","Thief")
    for need in (3,4,8):
        prob=sum(F(comb(need-1,k))*F(5,6)**k*F(1,6)**(need-1-k) for k in range(min(2,need-1)+1))
        record(key,13,"战役级解题",f"满充传送头盔需连续{need}次",int(need<=3),prob,"全部到达概率","两边同一件三充头盔，目的地有对应关联物。盗贼每次d6掷6才不耗充，最后一跳可花最后一发。")
    for dc in (17,20):
        c=Subject("Rogue",9,key=spec("Rogue","Assassin"),mode="常规")
        fake=check(dc,c.stat("dex"));talk=check(dc,c.mod("Deception","cha"),10)
        record(c.key,9,"社交与交涉",f"研究一小时后的签名及口令，DC{dc}",fake*talk,talk,"整件通过概率","普通路线以同属性临摹作一次检定。刺客可准确模仿该人的笔迹；第二道盘问仍按真实欺瞒检定。场景只给普通卡书写工具。")
    key=spec("Cleric","Twilight")
    for lr in (6,12,18):
        for incoming in (8,30):
            loss=sum(min(incoming,lr+k) for k in range(1,7))/F(6)
            rank=min(9,(lr+1)//2)
            ordinary=3*min(5*incoming,5*(rank-1))
            record(key,lr,"队友防护、救援与恢复",f"四名守点者五轮各受{incoming}伤害",ordinary,4*5*loss,"缓冲／避免损失的HP",
                "双方各用一次启动动作；对照以当级最高环援助术保护三人，暮光以一次引导守住四人，之后本人专注和每轮动作均空闲。伤害落在各人回合末领取临时生命之后。分队、失能及集中爆发另测。",
                "条件资源EX·固定集中守点的小额连续伤害" if incoming==8 else "集中高伤反例")
        per=sum(min(30,lr+k) for k in range(1,7))/F(6)
        record(key,lr,"队友防护、救援与恢复","改为仅一名队友在灵光中承受五次30伤害",5*(min(9,(lr+1)//2)-1),5*per,
               "该名队友获得的缓冲HP","敌方集中攻击，其他三人分散。只有实际受击者身上的临时生命能吸收本轮伤害；其他人不重复计。")
    key=spec("Paladin","Holy")
    spell=SPELL["Starry Wisp"]
    assert "object" in str(spell["entries"]).lower() and spell["level"]==0
    for lv in (15,17,20):
        count=3+int(lv>=17);h=attack_chance(15,pb(lv)+3);k=F(1,20)
        income=(h+k)*count*F(9,2)
        record(key,lv,"队友防护、救援与恢复","圣疗池已空，对AC15练习靶连续施放星芒戏法",0,income,"每动作期望新增圣疗点",
          "以起源专长实际取得德鲁伊戏法，施法属性+3；目标须有剩余HP并能受光耀伤害。每个回合另花附赠和触及把点数给队友，满池浪费，不能提前囤积超过5倍等级。无合法目标则收益为零。",
          "条件资源EX·可持续补给圣疗的训练场")
    key=spec("Wizard","Illusionist")
    record(key,14,"战术机动与投送","十二尺壕沟上的一分钟实桥",1,1,"有准备时可整队通行",
           "本职法师亦可用三环飞行术分批或用合格的工具；幻术师用一环无声幻影的十五尺立方体以及附赠实体化造桥。真实物体不能造成伤害、施加状态。严格按书面例子即可，额外宽松裁定另列。")
    key=spec("Wizard","Chronurgy")
    for n in (1,3,8):
        record(key,15,"团队增益与行动支援",f"已有力竭免疫且一小时分开{n}个反应窗口",min(1,n),n,"可直接解决的具名检定数",
               "第一项是本人的合格检定，可用已备刹时预知一次；其余由队友完成。另有人实际提供免力竭路线，不占本人的八环位。一次反应只能改一项，看见目标且不免目标自己的传奇抗力。禁魔、集中同回合出题及打断免疫效果仍能互动。","条件资源EX·分开反应窗口" if n>1 else "单次已有替代")
    key=spec("Wizard","Abjurer")
    c=Subject("Wizard",10,key=key)
    for rank in (5,7,9):
        dc=10+rank
        record(key,10,"魔法反制与解除",f"仅余三环位解除{rank}环法术",check(dc,c.prime),check(dc,c.prime+c.prof),"解除成功概率",
               "子职可用附赠，检定加熟练。如果用位的解除没能终止法术，该法术位不耗；行动和尝试时限仍已花。")
    key=spec("Cleric","Peace")
    plain=sum(check(17,6+k) for k in range(1,5))/4
    linked=sum(check(17,6+i+j) for i in range(1,5) for j in range(1,5))/16
    record(key,13,"团队增益与行动支援","四名已被祝福者各过一次DC17豁免",plain**4,linked**4,"四人全部通过概率",
           "同队施法者已经维持祝福，受护者各有+6。和平牧师事前用一次动作联结，四人均在另一名联结者三十尺内，联结免专注，受护者该回合尚未用联结骰。")
    key=spec("Paladin","Watchers")
    for lv in (7,13,18):
        def group_first(add):
            return sum((sum(F(int(i+2+add>enemy+3))+F(i+2+add==enemy+3,2) for i in range(1,21))/20)**3 for enemy in range(1,21))/20
        record(key,lv,"团队增益与行动支援","三位盟友都先于同一威胁出手",group_first(0),group_first(pb(lv)),"三人都先动概率",
               "三人各自先攻+2，共享敌人先攻+3的同一次骰；同值平分。盟友均在灵光内，无需本人动作或专注。换为分散超出灵光则增量归零。")
    key=spec("Wizard","Evoker")
    record(key,6,"队友防护、救援与恢复","两名受波及盟友各有+2敏豁，施放DC15火球",2*(1-check(15,2))*28+
           2*check(15,2)*sum(p*(x//2) for x,p in dice(8,6)),0,"两名友军合计损失HP",
           "原文允许选择可见的友军自动过豁免且原本成功半伤时改为零。这里比较友伤，越低越好。只有敌人的正式AoE靶不用再得分。")
    key=spec("Ranger","Hollow Warden")
    c=Subject("Ranger",7,key=key)
    record(key,7,"自身生存与持续行动","DC10保住原有的行动无踪",check(10,Card("Ranger",7).save_mod("con")),check(10,c.save_mod("con")+c.stat("wis")),"每次通过概率",
           "饥渴之力的体质豁免加感知并不要求形态或猎人印记。开启形态只耗一次宿敌与附赠，仍能维持原来的专注。")
    key=spec("Barbarian","World Tree")
    record(key,14,"战术机动与投送","一次狂暴带愿意队友跨过120尺缺口",0,6,"最多可运送的队友","同行者全在本人十尺内，有合法可见目的地；每次狂暴只能动用一次150尺版。")
    key=spec("Barbarian","Giant")
    record(key,10,"战术机动与投送","将身旁自愿的中型队友抛越30尺安全落点",0,1,"单一附赠投送人数","已狂暴，起终点均有承托；不能套进共同题的50／80／100尺直接传送。")
    key=spec("Artificer","Armorer")
    for lv in (12,13):
        record(key,lv,"制造、补给与长期准备","四种宝石已用尽，再以真实仿制品转变",4,5,"一小时内可建立的元素身体",
               "装甲师额外位置在长休时造的必须是护甲。原来的普通名额已空出，以仍具魔法的仿制护甲作转变材料，另付魔法动作和利用动作。普通奇械师的四件宝石用尽后没有同一时点的合法实物。")
    key=spec("Monk","Shadow")
    for light in (True,False):
        record(key,6,"战术机动与投送","六十尺隔台，自身到位并留出主动作",0,int(light),"能否直接转移",
               "起终点"+("皆有可见昏暗，影步占附赠。" if light else "处于明亮处；十一等级之前不能付功力去掉光照前提。")+"此处不能沿墙走，平台之间没有桥。")
    key=spec("Fighter","Echo Knight")
    record(key,7,"侦察与情报","十分钟内巡视本体前方1000尺",0,1000,"分身最大离身尺数",
           "回音化身带走视觉和听觉，本体同时目盲耳聋；分身仍可被一次攻击摧毁。")
    for c,ss in (("Fighter","Echo Knight"),("Wizard","Scribes")):
        record(spec(c,ss),7,"侦察与情报","仅靠回音／书灵窥看800尺、无任何门缝的密室",0,0,"能否得见室内徽记",
               "前一题的开放通路不存在。回音没有任意穿实墙的条文；书灵也不能穿物体，且离书距离有上限。本职另有鹰眼术时仍可另行施法。")
    key=spec("Druid","Stars")
    c=Subject("Druid",10,key=key,mode="龙")
    record(key,10,"自身生存与持续行动","已进入龙形的一次DC10专注豁免",check(10,c.save_mod("con")),check(10,c.save_mod("con"),10),"通过概率","此处是专注的体质豁免，未推广到所有体质豁免。")
    key=spec("Fighter","Eldritch Knight")
    for lv in (6,7,12,13,18,19):
        c=Subject("Fighter",lv,key=key,mode="常规")
        record(key,lv,"魔法反制与解除","本人成长提供的真实最高法术位",0,c.rank,"环","法表及三分之一施法位表分别取源。进阶战争魔法只准以两击换一至二环。")
    key=spec("Monk","Mystic Brews")
    for dc in (15,20):
        c=Subject("Monk",11,key=key,mode="常规")
        p=check(dc,c.mod("Perception","wis"))
        record(key,11,"侦察与情报",f"喝完醉客奇缘后的一次DC{dc}察觉",p,adv(p),"通过概率",
               "预先饮用一分钟，普通持续一小时；无英雄激励时可在作检定时取得，花掉并重掷必须用新骰。不能向队友发放。")
    return rows

if __name__=="__main__":
    write("named-cases.csv","身份 等级 分项 具名任务 底盘结果 子职结果 单位 关键条件 判据".split(),cases())
