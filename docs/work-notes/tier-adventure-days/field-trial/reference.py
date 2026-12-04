"""锁定未用于选定职业名次的岗位、原章、敌方数据和六项伤害暴露。"""
from pathlib import Path
import csv,json,re,sys
HERE=Path(__file__).resolve().parent
TRIAL=HERE.parent/"trial"
sys.path.insert(0,str(TRIAL))
from inputs import CACHE, ROOT
DATA=ROOT/"5etools-src/data"

# Four distinct locations per tier. Position and available time are project variants;
# the enemy, permission or public alternative must exist in the named chapter.
SITES=[
 [("dip",5,"E11. Hall of Greed","矮人开采场","1–2","搬开堵路的碎石，雕像爆裂威胁仍在附近的人"),
  ("dip",13,"Quest Goals","风车药师","1–3","药师可签平安证明，刺尾狮可接受肉或财物"),
  ("tftyp-tsc",1,"55. Twilight Grove","无日城堡暮光林地","1–3","林地的枯萎怪与控制者"),
  ("gos",4,"Moving Aubreck's Treasure","沉船上的箱子","4","拾起或交接要一次动作与 DC 12 运动，双人搬运须靠在一起")],
 [("gos",6,"Mission Goals","鲨化鱼人要塞","7","军力、要地、防备、开战时间为四份独立情报"),
  ("gos",7,"Preparing for the Drowned Ones","夜袭隐修院","9","准备工事与防守幸存者"),
  ("tftyp-wpm",1,"17. The Boiling Bubble","白羽山沸腾气泡","8","打倒守护者与保住脆弱的隔水环境分别处理"),
  ("drde-tfv",1,"G14: Garden of the Dragon","禁忌谷的火线","9","青年红龙与可替代屠龙的沉睡方案")],
 [("qftis",7,"Key Card Access","屏障峰飞船","13","钥匙卡分色，设施、机器人和科学家提供独立权限"),
  ("cm",17,"Keeping the Golem Alive","蓝宝石哨兵","15","魔像或蓝宝石抵达即可开启金库，只有保住本体才能继续它的个人任务"),
  ("idrotf",17,"Rite of the Arcane Octad","伊瑟琳的八步仪式","本章跨9–12","分头取得仪式步骤，长时间逗留会引发奥术疫病"),
  ("drde-dotsc",1,"Weakened Dragon","砂岩城的龙","12","弱化有特定前提，龙的高空与落地创造不同的交锋窗口")],
 [("icc",3,"Rescue Infiltrator Minchar","鲜血厅的密探","18","进入正确房间后说出或打手势给出口令即可解除囚禁"),
  ("aud",7,"Ritual Skulls","红袍巫师的仪式颅骨","19–20","先攻零的颅骨射线与仍在专注的主持者"),
  ("wdmm",22,"31b. Threshold of Insanity","影暮要塞的门槛","17以上","远域边界、邪教守卫与本地传送限制"),
  ("icc",2,"Prevent Another Plague","瘟疫工坊","17","摧毁装置并处理守卫，毒气可能使行动中断")]]
# Each line is an independent, recognisable job or tactical position, not a
# frequency estimate for all printed adventures. Each of the four locations gets 1/4.
LANES=[
 [('近距持续',0,'坑道接触黏怪'),('近距爆发',1,'出口兽人逼近工人'),('远程持续',0,'刺尾狮维持距离'),('远程爆发',1,'压住威胁风车的敌人'),('近距范围',0,'林地内相邻枯萎怪'),('远程范围',1,'林地边缘有一轮布阵'),('近距持续',0,'狭窄舱底'),('近距范围',1,'舱门聚集的食尸鬼')],
 [('近距爆发',1,'水下先遣卫士'),('近距范围',0,'窄门后的巡逻队'),('远程范围',1,'防线前的第一波'),('近距持续',0,'敌人攻入守点'),('近距持续',0,'宝物前的巨蟹'),('远程爆发',1,'隔开危险水泡的单个目标'),('远程持续',0,'飞行红龙'),('远程爆发',1,'飞龙下次扫射前')],
 [('远程持续',0,'远端战斗机器人'),('近距爆发',1,'狭窄门口的安保机'),('远程爆发',1,'在哨兵前截住敌人'),('近距持续',0,'沙穴中的巨兽'),('近距范围',1,'塔室内集结守卫'),('远程范围',0,'分队在另一侧接敌'),('远程持续',0,'城外飞龙'),('近距爆发',1,'已落地的关键目标')],
 [('远程爆发',1,'关键血王子行动前'),('近距持续',0,'持续施压于可达的王子'),('远程范围',1,'多个可同时命中的守卫'),('远程爆发',1,'打断核心施法窗口'),('近距爆发',1,'拦下门槛守卫'),('近距范围',0,'室内两翼会合'),('远程持续',0,'躲开毒气后输出'),('近距持续',0,'护着装置处理眼前敌人')]]
# Two enemy profiles per tier for the independent combat probes. The attack
# data come straight from the stat block. A save hazard can come from the room.
THREATS=[
 [("MM","Manticore","Tail Spike",1,0,15,"dex",4,10,"piercing","雕像碎片，开采场 E11"),("MM","Ghast","Claws",3,0,10,"con",0,0,"paralysis","妖鬼爪击后的麻痹，仅用于状态检验")],
 [("GoS","Sahuagin Champion","Spear",0,3,17,"dex",16,6,"fire","禁忌谷青年红龙吐息"),("GoS","Drowned Blade","Rusted Longsword",1,1,12,"con",0,0,"disease","生锈长剑命中后的疾病豁免")],
 [("QftIS","Combat Robot","Laser Beam",0,0,15,"dex",6,6,"force","震荡榴弹"),("IDRotF","Tomb Tapper","Sledgehammer",2,0,15,"con",0,0,"unconscious","屏障峰的睡眠榴弹")],
 [("AUD","Szass Tam","Soul-Draining Ray",1,1,15,"dex",4,8,"necrotic","仪式颅骨，先攻0"),("ICC","Blood-Queen Lana'thel","Twilight Bloodbolt",0,3,19,"con",10,6,"poison","瘟疫工坊的毒气")]]
FIELDS=[
 ("护持不中断",.02),("到时恢复一名伤者",.02),("护送两项交付",.02),
 ("三人先攻",.01),("三人豁免",.005),("指定一人豁免",.005),
 ("自身生存与持续行动",.01),("控场与战场分隔",.01),("魔法反制与解除",.005),
 ("团队增益与行动支援",.005),("战术机动与投送",.005),("队友防护、救援与恢复",.005),
 ("侦察与情报",.025),("社交与交涉",.02),("环境探索与操作",.02),("制造、补给与长期准备",.015),("战役级解题",.02)]
# A/B civil receipts per tier. A check changes only what the character could
# actually find, persuade, transport or produce. Printed access is shared.
CIVIL=[
 [["定位遗迹内危险，找出安全通知工人的入口","侦察受困药师并带回本人确认"],
  ["有肉或25金币时使刺尾狮离开，取得药师签条","无现成交换物时找到可交付的筹码并谈成"],
  ["安静穿过林地岗哨及一处上锁栅栏","从船舱实际提起并带出箱子"],
  ["给受困者送去水和一餐，可用当地补给","限时清除工地碎石，普通劳动也有产出"],
  ["将原本人签的凭证交回聚落","送走一名失去行动能力的同伴并带走关键行李"]],
 [["从水上和可见舱室取得要塞情报四项","在淹没的密室调查并取得完整攻击时间"],
  ["完成一次自愿证言，取得守方合作","有物证后争取两支互不从属的驻军履约"],
  ["下潜取样再无声离开水下巡逻","白羽山通过一段打滑的旋筒并把绳路固定"],
  ["隐修院在夜袭前封一处入口并备淡水","取得让红龙沉睡的当地材料并交付，普通火药无此授权"],
  ["把要塞情报和水下接应坐标准时交给舰队","让三名不具水下能力的同伴进出淹没层"]],
 [["取得可核验的飞船设备记录并询问科学家","从不同位置补全八步仪式中尚缺的两步"],
  ["让恢复清醒的科学家自愿教授操作","以真实名字与线索取得向导或哨兵合作"],
  ["有合适钥匙卡进入安保区，又能读懂设备","无高权限钥匙卡时寻路或取得合法替代"],
  ["协助修理一台受损机器人并恢复交付","带足水和保护蓝宝石的运输条件穿过沙区"],
  ["哨兵倒地时保住蓝宝石并送抵金库","保住哨兵本体和蓝宝石，两份任务各自兑现"]],
 [["查到口令并把它带进正确的房间","重建仪式主持者与投影、容器之间的证据"],
  ["核验密探身份并使两次信息交接可兑现","获知可核对的口令后由任何能说或打手势的人交付"],
  ["跨过有明确局部限制的影暮要塞边界","取出瘟疫装置的凭证后安全离开多处危险"],
  ["在两处工坊之间按时交付器具和补给","指定的缚魂香炉已毁，须区分一般制造与独有权限"],
  ["已有香炉时护送到场并在可用窗口完成封魂","香炉缺席时争取短期中断和长期封魂，两项分记"]]]
assert abs(sum(w for _,w in FIELDS)-.22)<1e-12

def walk(x):
    if isinstance(x,dict):
        yield x
        for v in x.values():yield from walk(v)
    elif isinstance(x,list):
        for v in x:yield from walk(v)
def js(n):return json.loads((DATA/n).read_text("utf8"))
def make():
    headers=["Tier","地点","书目","原章节","原文小节","原作适用等级","原文事实"]
    with (HERE/"sites.csv").open("w",encoding="utf-8-sig",newline="") as h:
        w=csv.writer(h,lineterminator="\n");w.writerow(headers)
        for ti,sites in enumerate(SITES,1):
            for book,ch,section,site,level,note in sites:
                chapter=js(f"adventure/adventure-{book}.json")["adventureData"][0]["data"][ch]
                assert any(z.get("name")==section for z in walk(chapter)),(book,section)
                w.writerow([ti,site,book,chapter["name"],section,level,note])
    with (HERE/"damage-opportunities.csv").open("w",encoding="utf-8-sig",newline="") as h:
        w=csv.writer(h,lineterminator="\n");w.writerow(["Tier","地点","现场窗口","对应正式DPR","允许本职追加支出","阶内权重"])
        for t,exposures in enumerate(LANES,1):
            assert len(exposures)==8
            for i,(lane,paid,label) in enumerate(exposures):
                w.writerow([t,SITES[t-1][i//2][3],label,lane,paid,"1/8"])
    threats=[]
    for t,group in enumerate(THREATS,1):
        pair=[]
        for src,name,attack,srcidx,saveidx,dc,attr,nd,die,ty,note in group:
            monster=next(x for x in js(f"bestiary/bestiary-{src.lower()}.json")["monster"] if x["name"]==name)
            action=next(a for a in monster["action"] if a["name"]==attack)
            txt=str(action['entries']);hit=int(re.search(r'\{@hit (\d+)\}',txt)[1])
            roll=re.search(r'\{@damage (\d+)d(\d+)(?:\s*\+\s*(\d+))?\}',txt)
            damage_type=re.search(r'\{@damage [^}]+\}\)\s*([A-Za-z]+)',txt,re.I)
            assert damage_type,(name,attack)
            cr=monster['cr'];cr=int(cr['cr'] if isinstance(cr,dict) else cr)
            initiative=(monster["dex"]-10)//2+int(monster.get("initiative",{}).get("proficiency",0))*(2+(cr-1)//4)
            ac=monster['ac'][0];ac=ac.get('ac') if isinstance(ac,dict) else ac
            pair.append(dict(name=name,source=src,attack=attack,hit=hit,ac=ac,hp=monster['hp']['average'],
                             roll=[int(x or 0) for x in roll.groups()],attackType=damage_type[1].lower(),init=initiative,dc=dc,attr=attr,saveDice=[nd,die],
                             hazard=ty,reason=note,attackSite=SITES[t-1][srcidx][3],saveSite=SITES[t-1][saveidx][3]))
        threats.append(pair)
    doc=dict(threats=threats,fields=FIELDS,civil=CIVIL,sites=SITES)
    (HERE/"field-settings.json").write_text(json.dumps(doc,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print('16个出版地点，32个伤害窗口，17类独立岗位。')
if __name__=="__main__":make()
