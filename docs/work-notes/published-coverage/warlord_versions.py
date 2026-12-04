"""Mechanical and editorial differences between ktw 1.4.1 and the printed KCLL migration."""
from warlord_source import compare,edition,write,hashobj

VERDICTS={
'Warlord Specialization':('身份','旧名 Warlord Presence。作者书中加入两种具名分支，职业原本在 1 级选型。'),
'Battlefield Presence':('沿用','本人放弃攻击；同一友军每轮最多领一击，需在其自己的攻击动作中兑现。'),
'Leadership Dice':('本职差量','短休回收和每回合消耗上限相同。KCLL 从9、13、17级分别转 d8、d10、d12。Helpful Word 的受援者需能见或听到本人。'),
"Warlord's Expertise":('沿用','固定技能不熟练变熟练，已熟练才获双倍熟练。'),
'Extra Attack':('沿用','5级两次攻击。'),
'Prepare for Battle':('本职差量','新文本指明包含自己在内最多5名，仍需整1分钟、实际领导骰及伤者自己的生命骰。'),
'Press the Attack':('本职差量','Boost Morale 增加本人反应，距离由30变成以攻击者为中心60尺，且另花1枚领导骰；多目标急令逐个付骰。'),
"Warlord's Intuition":('沿用','熟练能力检定必须在掷骰前选定一次用职业等级替代，长休恢复。'),
'Shift the Field':('沿用','主动作花1骰，最多5名实际能见或听见的友军，各移动半速。'),
'Unbreakable Will':('沿用','免疫魅惑及恐慌。'),
'Tireless Leader':('沿用','只替代四个明确列举的消耗，使用d4不会视做实际支付领导骰。'),
'Wolfpack Rush':('开场机动差量','旧版由酋长自己第一次移动带队；新版由先移动的盟友引领，跟随者半速且不可离酋长超过20尺。'),
"Chieftain's Proficiency":('重合改进','原有威吓熟练时可另选其他技能。'),
'Warcry':('目标与动作差量','人数上限由魅力加值升至1+魅力加值；可用BA再攻一次，非轻武器有劣势。'),
'Reckless Assault':('攻击类型差量','从武器攻击伤害放宽到造成伤害，献出实际来自军阀能力的临时HP。'),
'Wolfpack Tactics':('频率澄清','1d12依赖前后两名队友的命中先后；新版明确友军领攻附加1d4只算第一次。'),
'Booming Shout':('敌我选择','新版可指定战吼范围内的生物；仍用单次短休频率和目标豁免。'),
'Form Up!':('位移上限','明确每人自己的速度上限、行动者选择先后与路径。'),
'Call to Arms':('先攻差量','旧版为60尺友军首次攻击加魅力修正，新版限定魅力个目标、给首次攻击优势。已经有优势者提升会缩小。'),
'Destined Leader':('重合改进','已有说服熟练可替换；3/9/15级额外领导骰需计入贵族池。'),
'Inspiring Leader':('攻击顺序差量','盟友需满足 CR 或职业等级限制。新版替代的是领到战场指挥那个回合的第一次攻击加值。'),
'Inspired Zeal':('相同核心输出','旧版已是永久无需专注的 Crusader’s Mantle。正常近旁队友的每次武器命中两版都有1d4，新版改为直接写30尺内所选生物与该特性，改变选取与驱散接口。'),
'Words of Conviction':('限额澄清','明确升环仍受每回合领导骰数量限制。'),
'Divine Right':('底稿澄清','豁免DC使用魅力与熟练值，加值公式两稿数值相同。'),
'Untouchable Presence':('底稿澄清','庇护术照常可被进攻等行为打破，自己的下个回合开始重新生效。'),
'Tools of the Wild':('重合改进','已熟练求生时可另选。'),
"Nature's Gift":('法术范围差量','操土戏法采用印本的具名版本，圈套术在该路径为一个动作；自选1环德鲁伊法术须为施法时间一个动作。'),
'Heroic Strike':('每回合上限','新版明确在攻击动作的近战武器攻击中每回合至多发动一次。'),
'Stand Defiant':('恢复量差量','倒地时额外恢复由支出骰的枚数变为实际掷出之和，60尺有在场友军限制。'),
'Inspired Warrior':('作者示例','骰池上限仍由魅力决定，保留逐回合实际有盟友受伤或造成伤害的条件。'),
"Tactician's Cunning":('重合改进','历史调查已有熟练可换；若可用至少1分钟，固定熟练技能检定最低骰面5。'),
'Tactical Insight':('裁定参照','作者认可把预判移动处理为扣10尺速度，仍先赢调查对欺瞒的对抗。'),
'Tactical Strike':('攻击类型差量','旧版加在下一次攻击，新版加在下一次自己或友军对该目标的伤害掷骰，可适用于非攻击的豁免法术。'),
'Advanced Orders':('时点澄清','多选利用/搜索/躲藏/闪避要领受者立即用反应，替代正常移动。'),
'Battle Plans':('先攻时点','先掷先攻，再与60尺内自愿友军交换结果。'),
}
def export():
    out=[]
    for sub,lv,n,page,q,ch,x,y in compare():
        if n.endswith('Presence') and n not in ('Battlefield Presence','Untouchable Presence'):continue
        state,why=VERDICTS.get(n,('沿用','未见影响本批已验证动作、资源、位置与靶标的改写。'))
        out.append((sub or 'Warlord',lv,n,page,state,why,hashobj(x),hashobj(y)))
    write('warlord-versions.csv',['来源身份','原始等级','特性','印本页','影响分类','实战判据','旧文指纹','新文指纹'],out)
    return len(out)
if __name__=='__main__':print(export())

