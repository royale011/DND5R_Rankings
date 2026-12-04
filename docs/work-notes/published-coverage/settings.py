"""Grade each independent environmental permission before consulting any score."""
from collections import defaultdict,Counter
from functools import cache
import importlib.util,json,re
from library import catalogue,HERE,ROOT,write,plain,walk,load
from casting_book import mapped_level,base_subject
pilot_file=HERE.parent/'setting-adventure-pilot/pilot.py'
spec=importlib.util.spec_from_file_location('setting_design',pilot_file)
pilot=importlib.util.module_from_spec(spec);spec.loader.exec_module(pilot)
SOURCES={'UAModernMagic':'modern','TLotRR':'middleEarth','CrookedMoon24':'wickermoor','ObojimaTalesYatamon':'obojima','ObojimaTallGrass':'obojima',
    'CthulhuTorchlight':'mythos','GuideDrakkenheim':'drakkenheim','BookOfEbonTides':'shadow','GrimHollowPG24':'etharis','GrimHollowPlayerPack':'etharis',
    'NorthlandsWorldbook':'northlands','HumblewoodTales':'humblewood','HumblewoodCampaignSetting':'humblewood','BoundByBlood':'night',
    'ExploringEberron24':'eberron','ChroniclesOfEberron':'eberron','FoEQuickstone':'eberron','LoRDToB':'bilgewater',
    'UA2021MagesOfStrixhaven':'arcavios','PSA':'amonkhet','PSK':'kaladesh','HelianasGuidetoMonsterHunting':'hunt','BH2022':'hunt',
    'TalDoreiCampaignSettingReborn':'exandria','RHW':'ravenloft','VRGR':'ravenloft','DSotDQ':'krynn','WoW':'azeroth'}
PILOT_NAMES={'City Domain (UA)':'城市领域','Technomancy (UA)':'科技魔法','Circle of Wicker':'柳艺结社','Barrow Guard':'陵墓守卫'}
BOOKS={
'modern':('UA Modern Magic／项目现代二十日','城市交通、在场器材和两端回执'),
'middleEarth':('The Lord of the Rings Roleplaying，Adventuring Phases、Fellowship Phases、The Shadow','旅途领路、议会、庇护与阴影'),
'wickermoor':('The Crooked Moon，Wickermoor Hollow／The Crooked House','幽灯列车、山谷村镇、仪式地点'),
'obojima':('Tales from the Tall Grass，The Island、Locations、Spells & Potions／Tales from Yatamon','岛屿路标、药材、灵界和雅塔蒙交通'),
'mythos':('Cthulhu by Torchlight，第1、5–7章','恐惧、异闻与典籍'),
'drakkenheim':("Sebastian Crowe’s Guide to Drakkenheim／Dungeons of Drakkenheim",'污染区、陨晶和安全营地'),
'shadow':('Book of Ebon Tides，Umbral Peoples／Shadow Fey','阴影道路、阴影地貌与宫廷'),
'etharis':('Grim Hollow 2024 Player’s Guide／Campaign Guide','变身、诅咒与地方势力'),
'northlands':('Northlands Worldbook，Epic Regions／Factions of the North','严冬、部族盟约和远途'),
'humblewood':('Humblewood Campaign Setting／Humblewood Tales','林冠路线、火灾、林地聚落'),
'night':('Bound by Blood，Kindred Biology／Feed','夜行、日光和实际可供养的血源'),
'eberron':('Exploring Eberron／Chronicles of Eberron／Frontiers of Eberron','龙纹、显现区与地区交通'),
'bilgewater':('Dark Tides of Bilgewater，Bilgewater and the Serpent Isles','群岛、港口与船只'),
'arcavios':('Mages of Strixhaven UA／Strixhaven: A Curriculum of Chaos','学院程序、学生、研究与材料'),
'amonkhet':('Plane Shift: Amonkhet','神祇试炼与亡者服务'),
'kaladesh':('Plane Shift: Kaladesh','以太与构装器具'),
'hunt':("Heliana’s Guide to Monster Hunting／Blood Hunter 2022",'可结契的具体生物、怪物材料和狩猎'),
'exandria':('Tal’Dorei Campaign Setting Reborn','本地势力与遗迹'),
'ravenloft':('Ravenloft: The Horrors Within／Van Richten’s Guide','迷雾和恐惧之域'),
'krynn':('Dragonlance: Shadow of the Dragon Queen','实际月相和地区资源'),
'azeroth':('World of Warcraft／Icecrown Citadel','副本对象、救援与阵营目标'),
'urban':('Valda’s Spire of Secrets: Player Pack 2，Circle of the City','有可用的建筑、通道与当地居民'),
}
# These terms are tested only in a mechanical sentence; a proper name in a
# subclass introduction is not an eligibility condition.
CONTEXT=[
 (3,r'(?:corresponding|two|both|connected|link).{0,48}(?:transit|devices|sockets|network)|fellowship phase|sanctuary in your warded land','link'),
 (2,r'(?:while|when|within|during|in|inside|through|enter|from|near|use|an area of) (?:a |an |the |your |an area of )?(?:city|urban|settlement|building|journey|council|shadow road|manifest zone|domain of dread|contaminated|haze|delerium|shrine|spirit realm|shadowfell|fellowship|shadow point|warded land|stronghold|sunlight|direct sunlight|ship|vehicle|port|mythos tome)','site'),
 (2,r'(?:target|choose|communicate with|uses?|within|expend|touch|during) .{0,30}(?:electronic device|city utility|mythos monster|dragonmark focus|shadow scar|electrical outlet|public transport)','site'),
 (1,r'(?:while|when|using|use|holding|through|requires?|with) .{0,22}(?:spell storage device|tablet computer|electronic storage|contaminated spell component|delerium fragment|healer.s kit with|tome of the mythos|tamer.s vessel|potion ingredient)','kit')]
@cache
def families(key):
    s=catalogue()[0][key];source=catalogue()[0][s.mapped] if s.mapped else s
    stage=SOURCES.get(source.source,'')
    if source.book=='ObojimaOathOfDelivery':stage='obojima'
    if source.name=='Circle of the City':stage='urban'
    if not stage:return '',()
    lookup=PILOT_NAMES.get(source.name)
    if lookup in pilot.FAMILIES and not s.mapped:return stage,tuple(pilot.FAMILIES[lookup])
    use={}
    bases=([base_subject(s.cls)] if s.cls not in ('Wizard','Sorcerer','Warlock','Fighter','Monk','Cleric','Druid','Rogue','Ranger','Paladin','Barbarian','Artificer','Bard') and not s.base else [])+[source]
    for subject in bases:
        for g,f in subject.features:
            l=mapped_level(s,g,f['name']) if subject is source else g
            n=f['name'];text=plain(f.get('entries',[]))
            if l>s.limit or not text or n==source.name or n in ('Ability Score Improvement','Epic Boon') or n.endswith((' Feature',' Spells')):continue
            phrases=re.split(r'(?<=[.!?])\s+',text.lower());levels=[]
            for z in phrases:
                if not re.search(r'you (?:can|may|have|gain|regain|use|are|must|make)| (?:ability check|advantage|disadvantage|saving throw)|expend|teleport',z):continue
                levels.extend((v,tag) for v,rx,tag in CONTEXT if re.search(rx,z))
            degree,tag=max(levels,default=(0,'portable'))
            if degree or re.search(r'you (?:can|may|gain|have|regain)| saving throw|ability check',text,re.I):
                ident=re.sub(r' (?:improvement|improved|\\(.*?\\))$','',n,flags=re.I)
                if ident not in use or degree>use[ident][1]:use[ident]=(l,degree,tag)
    if stage=='middleEarth':
        for n,lv,d in [('所属英雄文化及庇护',1,1),('可获得的同伴阶段',1,2),('共同旅途与议会检定',1,2)]:use[n]=(lv,d,'middleEarth')
    if source.cls=='Tamer':use['取得合格同伴并结契']=(1,2,'hunt')
    if source.cls=='Kindred':use['持续供血及日照条件']=(1,2,'night')
    if source.name=='Ghost in the Machine (UA)':
        use['电气器械']=(3,2,'device');use['两个可见相连插口']=(6,3,'link')
    if source.name=='Circle of the City':use['当地有建筑物可供通行']=(3,2,'site')
    if source.source=='UA2021MagesOfStrixhaven' and 'Lorehold' in source.name:use['经允许以独立中型雕像为容器，在10尺内完成一次休息']=(3,2,'campus')
    return stage,tuple((lv,d,n) for n,(lv,d,t) in sorted(use.items(),key=lambda v:(v[1][0],v[0])))
def fraction(key,lv):
    from fractions import Fraction
    env,fs=families(key);return float(pilot.share_at(fs,lv)) if fs else 0.
def publish():
    ss=catalogue()[0]
    rows=[];levels=[]
    for k,s in ss.items():
        setting,fs=families(k)
        rows.extend((k,setting,d,n,l) for l,d,n in fs)
        for lv in range(1,s.limit+1):
            levels.append((k,lv,setting,fraction(k,lv)))
    write('setting-uses.csv',['人物','环境','条件级','独立用途','取得等级'],rows)
    write('setting-shares.csv.gz',['人物','等级','环境','场景内采用率'],levels)
if __name__=='__main__':publish()
