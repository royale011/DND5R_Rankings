"""Isolated counterfactuals for each newly admitted source route, before any seat conversion."""
from fractions import Fraction as F
from itertools import product
from collections import Counter
from source_actions_delta3 import RULES,effects
from library import write

def success(dc,bonus):
    return sum(F(1,20) for face in range(1,21) if face+bonus>=dc)
def atk(ac,bonus):
    return sum(F(1,20) for face in range(1,21) if face==20 or face!=1 and face+bonus>=ac)
def damage(ac,bonus,number,die,flat):
    hit=atk(ac,bonus)
    return hit*(F(number*(die+1),2)+flat)+F(number*(die+1),40)
def d(n):return F(n+1,2)
def run():
    rows=[];seen=set()
    def check(cl,feature,lv,where,x,y,unit,other=''):
        k=next((a for a in RULES if '/'+cl+'/' in a),None)
        if not k:raise ValueError(cl)
        assert any(q['name']==feature for q in effects(k,lv)),(cl,feature,lv)
        rows.append((k,feature,lv,where,float(x),float(y),unit,other));seen.add(k)
    # Friendly and opponent effects use the same roll rules. Target caps and
    # finite resource examples are kept inspectable separately from a grade.
    hit=damage(15,7,2,10,0)
    check('Chemist','Chain Reaction',6,'火焰箭瞄准两名均在射程中的独立AC15敌人，+7命中；每人分别掷骰',hit,2*hit,'期望总HP','单目标敌人组仍只有一份伤害')
    q=atk(15,5)
    check('Shadow Gnawer','Shadow Smoke',3,'在10尺烟内开始回合，下一次+5攻击AC15',q,q*q,'命中率','盟友和敌人同受，不能只记敌方')
    q=atk(15,5);check('College of Adventurers','Talented Adventurer',3,'锁定战士天赋与防御风格，本人穿甲，敌方+5攻击AC15→16',q,atk(16,5),'敌方命中率','与同级其余天赋互斥')
    check('College of Drama','Tragic Hero',3,'本体先未通过同一效果豁免，60尺内另一名盟友DC15、+2，魅力+3',success(15,2),success(15,5),'成功率','只有同一效果受益')
    check('College of Shadow','Shade Step',6,'已使用激励骰，视距内有空地、当下无常规移动预算',0,30,'获准瞬移英尺','仅实际用骰者')
    check('College of Wands',"Wandslinger's Presence",3,'已交谈1分钟、对手先攻不低于本人、敌人感知+2对DC15',0,1-success(15,2),'对手移至本人之后的概率','这是给定先攻关系的条件概率')
    q=sum(success(17,2+i) for i in range(1,5))/4
    check('Skald','Battle Sagas',14,'冒险前听完1分钟颂歌，一小时内一名盟友的本回合首次豁免DC17、+2',success(17,2),q,'成功率','仅听见且被选中的其他生物；每短休一次')
    check('Circle of the Hive','Honeydrenaline',10,'30尺内可见自愿伤者缺失至少10HP，本人可用BA',0,10,'实疗HP','如需移动，对方另交反应')
    check('Brawler','Grappling Expert',7,'武者已实际擒抱一名目标，轮初附伤',0,d(6),'期望HP','尚未成功擒抱时为0')
    q=atk(16,7);check('Gunslinger',"Gunslinger: Trick Shots",3,'已选定 Deadeye Shot，1 grit换一次攻击优势，虚构游戏攻击+7对AC16',q,1-(1-q)**2,'命中率','对照同一状态和游戏武器，实际携带与故障另核')
    check("Heaven's Guard",'Guardian\'s Wings',7,'两名可选伤者均在落点10尺内，智力+4且每人缺失≥11HP',0,2*(7+4),'实疗总HP','须飞行BA、结束本人回合；每短休一次')
    check('Tattooed Warrior','Monster Tattoo',17,'固定 Troll 纹身、在轮初血量>0且已受创，感知+4',0,5+4,'实疗HP','不与同时段其他怪物纹身叠加')
    check('Way of the Aether','Ghost Walker',11,'被一次可见攻击命中17点，本人有反应和次数',17,max(0,17-11),'剩余伤害HP','感知次数/长休')
    check('Devourer Guild','Gnawing Hunger',10,'实际近武命中普通敌人造成19点、现有临时HP为0',0,19//2,'实获临时HP','若该类已登记在图鉴为19，不与旧临时HP相加')
    check('Order of the Soul Knife','Phantom Knife',14,'已唤出刀，+8攻击面对AC21；选择一次主动作并视目标AC为10',atk(21,8),atk(10,8),'命中率','只结算一击')
    check('Oath of Revelry','Aura of Fraternity',7,'光环内两名盟友已各近战命中一次且均非暴击',0,2*d(4),'期望额外HP','若只有施法或远距，没有附伤')
    check('Oath of Veneration','Aura of the Paragon',7,'已至圣斩，10尺内一名盟友交反应，并在时效内以非暴击命中',0,d(4),'期望额外HP','没有追加一次免费攻击')
    check('Oath of the Guardian','Guarding Presence',7,'5尺内自愿盟友AC13，卫护者AC19，敌方+7攻击',atk(13,7),atk(19,7),'对盟友命中率','离开5尺或守护者失能则用原AC')
    q=success(10,2);check('Oath of the Spellguard','Aura of Concentration',7,'同光环盟友维持专注，DC10、当前总加值+2',q,1-(1-q)**2,'成功率','既有优势不会叠加')
    check('Vermin Lord','Swarming Strikes',3,'已部署一群，有BA与本次使用资格，选择单群攻击',1,2,'该群攻击次数','部署生命值、命中、可达距离仍须另算')
    check('Dark Petitioner',"Azur's Advantage",9,'有相应状态的目标，5d6偷袭；每颗1或2重投一次保留第二结果',5*d(6),5*(2*d(6)+3+4+5+6)/6,'期望偷袭骰HP','目标无状态时复用5d6')
    q=atk(16,8);check('Misfortune Bringer','Steal Luck',9,'一次已确认具有优势的+8攻击对AC16，使用反应去除优势',1-(1-q)**2,q,'对方命中率','每短休一次，回1已用Jinx')
    sums=Counter(sum(roll) for roll in product(range(1,7), repeat=2))
    check('Sinner','Pick Your Poison',13,'角色希望选择2或12免耗，比较一次指定骰对与可选两次独立指定骰对',F(sums[2]+sums[12],36),1-(1-F(sums[2]+sums[12],36))**2,'可免耗概率','须先决定并真实进行偷袭')
    check('Smuggler','Pack Rat',3,'实际清单内普通装备，价格25gp、重9磅、双手空闲；测试可否取出',0,1,'件','重10磅不符；每天PB件且不具转卖价值')
    check('Delerium Soul','Incomprehensible Arcana',14,'三环非本表法术、剩余三环槽、有材料、当下无污染，正常施法时间',0,1,'新增当前可用的指定法术','此例扣3环槽并在生效前获得1级污染，不能免除')
    check('Desert Soul','Sandstorm',14,'本回合已放有环法术，BA、30尺内大型敌人力量+3对DC17',0,(1-success(17,3))*2*d(8),'期望HP','成功豁免0；失败可再推5尺')
    check('Skinshifter','Skinshift',12,'每次施放本职1环以上法术，首次d20不大于职业等级的三分之一',0,F(4,20),'随机适应触发率','仍按真实适应表掷骰，不能把最优结果按20%常驻')
    check('Great Fool Patron','Mocking Banter',10,'同一生物实际对自己造成28伤，敌感知+2对DC16，成功半伤',0,28*(1-success(16,2))+14*success(16,2),'期望HP','反应与每短休一次')
    q=success(17,3)
    check('Wand Lore','Arcane Battery',6,'单目标豁免法术，敌+3，持杖且已实际蓄有3点，DC17提升3',1-q,1-success(20,3),'敌方失豁率','初始长休只有1点；同一费用不能再用于防御')
    assert seen==set(RULES),set(RULES)-seen
    write('source-effects-delta3-controls.csv',['身份','来源特性','级','具体控制','原始值','条件满足后的值','单位','成本与反例'],rows)
    return len(rows)
if __name__=='__main__':print(run(),'paired controls')

