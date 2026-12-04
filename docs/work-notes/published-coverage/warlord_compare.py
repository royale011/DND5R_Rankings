"""Source-derived trials with the old and new chassis and explicit same-day conditions."""
from fractions import Fraction as F
from warlord_source import identity,write
from warlord_rules import budget,effects

def d(f):return F(f+1,2)
def wp(ac,bonus):
    return sum(F(1,20) for n in range(1,21) if n==20 or n!=1 and n+bonus>=ac)
def run():
    records=[]
    def row(sh,lv,feature,hyp,a,b,unit):
        assert any(e['name']==feature for e in effects(identity(sh),lv)),(sh,lv,feature)
        records.append((identity(sh),lv,feature,hyp,float(a),float(b),unit))
    row('Chieftain',5,'Warcry','魅力+4、五名合格目标均无THP；仅支出1d6，先前总上限4，印本上限5',4*(d(6)+4),5*(d(6)+4),'期望有效临时HP合计')
    row('Commander',9,'On Your Feet!','感知+3、5尺内队友0HP、领导骰d6→d8，两版均收费1骰与BA',d(6)+3,d(8)+3,'期望实疗HP')
    p=wp(16,7)
    row('Noble',5,'Call to Arms','魅力+4，受选盟友首击+7对AC16，原先+4，印本造优；两种结果均检查N1/N20',wp(16,11),1-(1-p)**2,'首击命中率')
    row('Noble',11,'Inspired Zeal','同一30尺内盟友已经实际命中四次，旧版常驻且无需专注的 Crusader’s Mantle 及新特性均提供光耀骰',4*d(4),4*d(4),'两版期望额外HP')
    row('Packleader',7,'Trackless Trails','同一位有45分钟行程且打算潜行的友军组，施展 Pass without Trace 必须支2骰',2,2,'消耗的领导骰数；不重复加一次队伍权重')
    row('Paragon',15,'Stand Defiant','魅力+4、60尺内三名友军、空闲资源充足，复起时支付3骰；原文枚数与现行实掷总值',4+3,4+3*d(10),'期望恢复HP')
    row('Tactician',11,'Tactical Strike','已赢得调查对欺瞒，下一次伤害为友军火球术的伤害掷骰；旧版仅下一次攻击',0,2*d(6),'单靶期望附伤')
    row('Dancer',11,'Furious Tempo','同一名实际取得攻击的友军，普通武器命中概率60%、魅力+4。原六个本地子职之外的新检验',0,p*4,'这次被授予攻击的期望额外HP')
    row('Dancer',15,'Evasion','敏捷半伤、原伤20、成功率60%，另有闪避后成功零，失败10',F(6,10)*10+F(4,10)*20,F(4,10)*10,'期望承伤HP')
    row('Dreadlord',11,'Punish the Weak','同靶两名独立行动者各击中，第一人的同轮后续两击不能再触发，目标不恐惧',0,2*d(8),'两个真实回合的期望额外HP')
    row('Dreadlord',18,'Dreadful Terror','目标刚获得对本人的恐惧且未免疫瘫痪，比较真实储有2枚与3枚沮丧骰',0,1,'能否实际支付瘫痪费用')
    for lv in (9,13,17):
        new=budget(lv);row('',lv,'Leadership Dice','只花一枚已取得的领导骰，骰面早于旧版升级',d(6 if lv==9 else 8 if lv==13 else 10),d(new['faces']),'单骰期望')
    write('warlord-sensitivity.csv',['身份','级','特性','固定条件','旧版或底盘对照','作者印本','单位'],records)
    return len(records)

if __name__=='__main__':print(run(),'paired print comparisons')

