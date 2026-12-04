"""Run the eight paired regional damage windows on the signed event engine."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
from collections import Counter, defaultdict

from library import CORE, HERE, ROOT, TMP, read, write
from setting_threats import compact

ENGINE = "606d3e66ce2d357b54"
WORK = TMP / "setting-damage"
RUNNER = HERE / "setting_damage.mjs"
SEEDS = (301150119, 883581013)
LINKED = " [关联出版物]"
AREAS = ("arcavios", "modern", "urban", "etharis", "obojima", "humblewood", "shadow", "hunt", "middleEarth", "drakkenheim", "night")

# Locations are from the cited setting or the earlier signed scenario. Pairings,
# occupancy, approach distances, engagement deadlines and flags are this project's
# encounter design. In particular SCC never claims to contain a printed T4 adventure.
LOCS = {
    "arcavios": ("SCC, Strixhaven Campus Guide / Secrets in Sedgemoor / Ruins of Caerdoon; UA Mages of Strixhaven, Ancient Companion", "Biblioplex 入口|展廊与独立雕像|Rose Stage 侧翼|Sedgemoor 沼地|Caerdoon 遗址", "https://www.dndbeyond.com/sources/dnd/sacoc"),
    "modern": ("UA Modern Magic, City Magic / Technomancy; 当代二十日和独立遭遇", "城市安置站|街区公共事业场房|交通中转站|国际接应设施|失联的设施外围", "https://media.wizards.com/2015/downloads/dnd/UA_ModernMagic.pdf"),
    "urban": ("Valda's Spire: Player Pack 2, Circle of the City; Block Watch / local urban features", "街角岗亭|旧城地下通道|市集石阶|供水楼梯|城门卸货通道", "https://store.magehandpress.com/products/valdas-spire-of-secrets"),
    "etharis": ("Grim Hollow Campaign Guide 2024, Etharis; Lairs of Etharis, named creatures", "境内路哨|诅咒巢穴|林间隘口|废弃营地|巢穴深处", "https://ghostfiregaming.com/grim-hollow/"),
    "obojima": ("Tales from the Tall Grass, The Island / The Spirit Realm; Tales from Yatamon", "岛屿聚落外缘|雅塔蒙街道|灵界通路|高草地临时营地|废墟中的会合点", "https://1985games.com/pages/obojima"),
    "humblewood": ("Humblewood Campaign Setting, Alderheart / The Scorched Grove; Humblewood Tales", "Alderheart 下层|被火灾截断的林径|林冠通道|林间补给点|Scorched Grove", "https://hitpointpress.com/pages/humblewood"),
    "shadow": ("Book of Ebon Tides, Umbral Peoples / Shadow Roads / Courts of the Shadow Fey", "阴影路入口|渡口与驳船|宫廷外部通道|临时庇护所|阴影道路岔口", "https://www.dndbeyond.com/sources/dnd/boet"),
    "hunt": ("Heliana's Guide to Monster Hunting, Tracking / Taming / Hunting Encounters / named monster stat blocks", "猎场边缘|巢域边界|追踪途中的狭道|猎人驻点|猎物巢穴", "https://loottavern.com/product-category/heliana-guide/"),
    "middleEarth": ("The Lord of the Rings Roleplaying, Adventuring Phases / Journeys / Adversaries / Eriador", "旅途岗哨|废墟与荒冢|埃利阿多峡道|路旁庇护地|洞窟入口", "https://freeleaguepublishing.com/games/the-lord-of-the-rings-roleplaying/"),
    "drakkenheim": ("Dungeons of Drakkenheim, The Haze / Exploring the Ruins; Sebastian Crowe's Guide; Monsters of Drakkenheim", "污染区入口|破损城区|城区通道|废墟边界营地|深层污染区", "https://ghostfiregaming.com/dungeons-of-drakkenheim/"),
    "night": ("Bound by Blood, Kindred Biology / Feed / The Masquerade / Highland Wolf / Lupine", "黄昏外围|遮蔽的通廊|地下会面地|夜间庇护所|黎明撤离点", "https://www.paradoxinteractive.com/games/world-of-darkness/news/d%26d-beyond-bound-by-blood-coming-july-28th"),
}
# A uses an explicitly different placement appropriate to the site. Eight
# allocations are fixed without looking at any character result. G and A retain
# the same number of targets, turns, preparation and expenditure opportunities.
# Mix a two-leg sustained pressure with one-round intercepts and group clearance.
GAPS = {
    "arcavios": (20,45,35,25,10,60,30,15), "modern": (15,65,45,20,15,70,45,30),
    "urban": (10,40,25,20,5,45,30,10), "etharis": (15,50,20,10,20,45,50,15),
    "obojima": (20,55,45,15,15,60,45,10), "humblewood": (25,60,45,20,25,70,55,15),
    "shadow": (15,55,35,10,20,60,45,10), "hunt": (25,65,45,15,10,55,55,20),
    "middleEarth": (20,60,40,10,10,50,45,10), "drakkenheim": (15,55,40,10,10,55,50,15),
    "night": (15,40,25,10,10,45,35,15),
}
LOCAL_JOBS={
    "arcavios":("抢救书车时阻挡入口干扰","下一次自发袭击前截住入口生物","将舞台西翼的观众送走前压住目标","展柜侧面的临时截击","救援队进入沼地前清开邻近威胁","舞台侧翼散场时隔开来敌","守住遗址通路直到调查员退出","在遗址出口接应最后一人"),
    "modern":("护送两组人通过安置点","在下一次取物前截住场内威胁","留住中转站的交接窗口","值守人员退到场房门外前接敌","国际接应队撤出建筑前拦下会合的敌人","交通站掩护当事人转移","外围失联后保护现场队","在设施边缘等待最后一组人员返回"),
    "urban":("守住街角让平民移开","目击者撤离前在街角截击","保持市集石阶的通行口","地下通道的近侧截击","供水楼梯阻挡来敌并接应工人","市集另一端的空地有一次攻击机会","押送货物通过门区","最后一辆货车离开前处理逼近的威胁"),
    "etharis":("使先遣者留在路哨调查","哨区退路受阻时截击","压住林隘让向导带路","紧迫接触前从巢穴外围交战","守住营地的撤离口","在过隘途中接触来敌","在深入巢穴前保持护卫","掩护从深处取回遗物的人"),
    "obojima":("护住岛民返回聚落","截住接近聚落边缘的生物","在灵界通路尽头等待接应","从雅塔蒙街道转移时接敌","在草地营地周边排开威胁","保护由灵界返回的引路人","守住废墟会合点","最后一组离开废墟时截击"),
    "humblewood":("为下层居民争取撤离时间","截住抵近树道的生物","维持跨树冠接应线路","在林径断点救出送信人","火势逼近时压住营地邻敌","掩护跨林冠的伤者","在 Scorched Grove 入口护住向导","收队离开余烬区时截击"),
    "shadow":("辨认道路前压住路口","道路变化前截击","守住宫廷出口接应证人","渡船离岸前处理临近威胁","等待庇护所人员通过","从宫廷通道另一端阻止追击","在岔路等待第二队会合","离开阴影道路前最后一次交战"),
    "hunt":("掩护留下猎迹的向导","猎物接近观察点时截击","保持追踪到狭道时的视线","巢域边界的首次接触","守住猎人驻点供同伴取回器皿","在狭道远端迎击同类生物","深入巢穴前维持压制","撤回伙伴时拦下巢穴中的敌人"),
    "middleEarth":("让旅队从岗哨前经过","在旅队离开前截击","掩护同伴通过峡道","进入荒冢时处理逼近的敌人","退回路旁庇护地时守住边界","峡道另一端掩护落后者","守住洞口等待同伴回返","拦下追到洞口的敌人"),
    "drakkenheim":("保护污染区入口的取样人","目标逼近边界时截击","维持城区调查队的通路","在受损建筑前接敌","掩护营地人员撤离污染区","截住横穿通道的威胁","为废墟深处的调查争取时间","掩护采样员带样本返程"),
    "night":("在黄昏外围护住会面","截住追踪会面者的生物","维持地下交接点的防线","遮蔽通廊的突然接触","掩护庇护所中尚未撤离者","在地下出口拦住追击","在撤离处等候最后一组","晨光中把最后的人员送出"),
}
# slot 0..4 matches the 5 local adventure-day sites. Zero and the fourth
# window share a junction, not a statistical duplicate of a published encounter.
SITE_IDS = (0,0,2,1,3,2,4,4)
STANDARD_DAY = (
    ("Goblin", "Bugbear", "Ghoul", "Cultist", "Animated Armor"),
    ("Orog", "Hobgoblin", "Gargoyle", "Thayan Warrior", "Shield Guardian"),
    ("Mind Flayer", "Fire Giant", "Gibbering Mouther", "Iron Golem", "Behir"),
    ("Lich", "Death Knight", "Pit Fiend", "Horned Devil", "Glabrezu"),
)
CITY = {
    "modern": [
        ("Animated Armor","Bugbear","Clockwork Defender","Cultist","Ghoul"),
        ("Gargoyle","Thayan Warrior","Orog","Cultist Fanatic","Shield Guardian"),
        ("Mind Flayer","Fire Giant","Shield Guardian","Iron Golem","Behir"),
        ("Lich","Death Knight","Pit Fiend","Iron Golem","Horned Devil")],
    "urban": [
        ("Bugbear","Animated Armor","Goblin","Cultist","Ghoul"),
        ("Orog","Gargoyle","Thayan Warrior","Cultist Fanatic","Shield Guardian"),
        ("Mind Flayer","Fire Giant","Shield Guardian","Iron Golem","Behir"),
        ("Lich","Death Knight","Pit Fiend","Horned Devil","Iron Golem")],
}

def obj(p):
    return json.loads(gzip.decompress(p.read_bytes()) if p.suffix == ".gz" else p.read_bytes())


def dump(path, value):
    encoded = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()
    path.write_bytes(gzip.compress(encoded, compresslevel=2, mtime=0) if path.suffix == ".gz" else encoded)


def tier(level):
    return 1 + sum(level >= i for i in (5, 11, 17))


def roster():
    """Keep active versions including actual linked book profiles; no T3/4 LOTR."""
    parents = {r["受评身份与真实书架"]: r["使用同书目的本职对照"] for r in read(HERE / "matched-books.csv")}
    cells = defaultdict(dict)
    for row in read(HERE / "setting-shares.csv.gz"):
        if float(row["场景内采用率"]) <= 0:
            continue
        k, area, lv = row["人物"], row["环境"], int(row["等级"])
        assert area in AREAS and (area != "middleEarth" or lv <= 10)
        population = cells[lv, area]
        for name in ("Ref", *CORE):
            population.setdefault(name, set()).add("参照")
        for subject in (k, k + LINKED) if k + LINKED in parents else (k,):
            population.setdefault(subject, set()).add("受评")
            if subject in parents:
                population.setdefault(parents[subject], set()).add("同书本职")
    return cells


def standard_pool(world):
    # Only reuse a full printed stat block. Equal printed CR makes four-actor
    # encounter XP identical, including group size. No AC, HP or saves rescaling.
    entries = dict(world["monsters"])
    for source in ("xmm","mm"):
        data = obj(ROOT / f"5etools-src/data/bestiary/bestiary-{source}.json")
        for r in data["monster"]:
            m = compact(r)
            if m:
                entries.setdefault(m["name"], m)
    return entries


def design(world, cells):
    import sys
    sys.path.insert(0,str(HERE.parent / "tier-adventure-days/field-trial"))
    import reference
    monsters = standard_pool(world)
    ordinary = [m for k,m in monsters.items() if m["source"] in ("XMM","MM") and m["name"] not in ("Vecna the Archlich","Clockwork Observer")]
    plain_name=lambda m:m.get("printed",m["name"].rsplit("/",1)[-1])
    revised={(plain_name(m),m["cr"]) for m in ordinary if m["source"]=="XMM"}
    panels = {}
    for env, t in sorted({(e,tier(l)) for l,e in cells}):
        book, sites, link = LOCS[env]
        real = CITY[env][t-1] if env in CITY else world["settingThreats"][env][t-1]
        used = Counter()
        deck = []
        for window, (lane,pay,job) in enumerate(reference.LANES[t-1]):
            slot=SITE_IDS[window];local=monsters[real[slot]]
            # Prefer the original reference adversary when CR matches; otherwise
            # prefer a distinct, equivalently threatening printed generic foe.
            refname=STANDARD_DAY[t-1][slot];goal=local["cr"]
            eligible=[m for m in ordinary if m["cr"]==goal and m["hp"]>0 and
                      (m["name"]==refname or m["source"]=="XMM" or (plain_name(m),m["cr"]) not in revised)]
            if not eligible:
                raise ValueError(("no equal-CR standard opponent",env,t,local["name"],goal))
            def matching(m):
                if m["name"]==refname:return (-1.0, m["name"])
                loss = abs(math.log(m["hp"]/local["hp"])) + .035*abs(m["ac"]-local["ac"])
                loss += .15*used[plain_name(m)] + .02*(m["source"]!="XMM")
                return (loss, m["name"])
            twin=min(eligible,key=matching); used[plain_name(twin)]+=1
            area=lane.endswith("范围");rounds=3 if lane.endswith("持续") else 1
            count=3 if area else 1
            ggap=10 if lane.startswith("近") else 50
            agap=GAPS[env][window]
            # Both branches approach the same number of opponents in an identical
            # time/resource window. The second count is an independent group at
            # the same printed budget, not a fresh pool of slots between waves.
            brief=(0,1,0,1,3,1,0,3)[window]
            anchor=reference.SITES[t-1][window//2]
            de={"slot":slot,"w":window,"lane":lane,"pay":pay,"rounds":rounds,"count":count,"localJob":LOCAL_JOBS[env][window],
                "brief":brief,"t":t,"env":env,"local":local,"generic":twin,"localGap":agap,
                "genericGap":ggap,"source":book,"url":link,"site":sites.split("|")[slot],"job":job,
                "template":anchor[1:5],"chapter":anchor[0],"note":local.get("printed",local["name"]),
                "cluster":5 if count>1 else 0}
            deck.append(de)
        panels[env+"/"+str(t)]=deck
    return panels


def compact_cards(path, keys):
    raw = obj(path)
    selected = {}
    pool = []
    index = {}
    for name in sorted(keys):
        if name not in raw["families"]:
            raise KeyError((str(path), name))
        windows = []
        for stock in raw["families"][name]:
            acquisitions = []
            for draws in stock:
                rows = []
                for ids, wt in draws:
                    nums = []
                    for old in ids:
                        if old not in index:
                            index[old] = len(pool)
                            pool.append(raw["profiles"][old])
                        nums.append(index[old])
                    rows.append((nums, wt))
                acquisitions.append(rows)
            windows.append(acquisitions)
        selected[name] = windows
    return dict(lv=raw["lv"], profiles=pool, families=selected, gearWeights=raw["gearWeights"])


def freeze():
    WORK.mkdir(exist_ok=True)
    cells=roster()
    world=obj(TMP/"production/world.json.gz")
    panels=design(world,cells)
    from setting_damage_targets import mobility
    mobility(panels)
    dump(WORK/"panels.json",panels)
    dump(WORK/"roster.json",{f"{l}/{e}":{k:sorted(val) for k,val in v.items()} for (l,e),v in sorted(cells.items())})
    scen=[]
    for name,windows in sorted(panels.items()):
        for w in windows:
            for mode in ("G","A"):
                m=w["local" if mode=="A" else "generic"]
                distances=w["localGap" if mode=="A" else "genericGap"]
                scen.append([w["env"],w["t"],w["w"],mode,w["site"] if mode=="A" else w["template"][2],w["source"] if mode=="A" else w["chapter"]+"/"+w["template"][1],
                             m["name"],m["source"],m["type"],m["cr"],m["hp"],m["ac"]," / ".join(map(str,m["save"])),
                             ",".join(m["resist"]),",".join(m["immune"]),",".join(m["condition"]),m["mr"],m["lr"],w["count"],w["cluster"],distances,w["rounds"],w["brief"],"own" if w["pay"] else "N",w["lane"],w["localJob"] if mode=="A" else w["job"],w["job"],w["url"] if mode=="A" else "field-trial/sites.csv"])
    write("setting-damage-windows.csv",["环境","Tier","窗口","版本","地点","书目或章节","目标","数据块","生物类型","CR","HP","AC","力敏体智感魅豁免","伤害抗性","伤害免疫","状态免疫","魔抗","传奇抗力","人数","目标间距尺","初始距离尺","轮数","行前准备档","资源","原通用类目","现场任务","原岗位时限参照","出版入口"],scen)
    paths=[]
    # Source-spell amendments are restricted to named subjects; ordinary reference
    # profiles must continue to come from production. Same-book comparators have
    # their own data set and acquisition tables.
    from book_updates import selected
    amend=selected()
    growth_file=HERE/"setting-damage-growth-inputs.csv"
    growth=defaultdict(dict)
    if growth_file.exists():
        for r in read(growth_file):
            growth[int(r["等级"])][r["身份"]]=r["修订等级文件SHA256"]
    for lv in range(1,21):
        wanted=set().union(*(set(v) for (l,_),v in cells.items() if l==lv))
        revised=set(growth[lv])
        assert revised<=wanted
        if revised:
            certified=hashlib.sha256((TMP/"spell-growth"/f"level-{lv}.json.gz").read_bytes()).hexdigest()
            assert set(growth[lv].values())=={certified}
        wanted=wanted-revised
        amend_file=TMP/"book-amendments"/f"level-{lv}.json.gz"
        amended = set(obj(amend_file)["families"]) & wanted & set(amend) if amend_file.exists() else set()
        stores={}
        for d,keys in (("book-amendments",amended),("shelves",{x for x in wanted-amended if x.startswith("base:@shelf/")}),("production",{x for x in wanted-amended if not x.startswith("base:@shelf/")}),("spell-growth",revised)):
            if not keys:continue
            filename=TMP/d/f"level-{lv}.json.gz"
            stores[d]=compact_cards(filename,keys)
            hashes=hashlib.sha256(filename.read_bytes()).hexdigest()
            paths.extend((lv,name,d,hashes) for name in sorted(keys))
        dump(WORK/f"cards-{lv}.json.gz",stores)
    write("setting-damage-inputs.csv",["等级","身份","人物卡签出目录","原始等级文件SHA256"],paths)
    print("frozen",len(panels),"region/tier panels",len(scen),"A/G window rows",len(paths),"level/card inputs",flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("task",choices=("freeze","run","export","check"))
    ap.add_argument("--levels",nargs="+",type=int,default=list(range(1,21)))
    ap.add_argument("--samples",type=int,default=64)
    ap.add_argument("--jobs",type=int,default=4)
    args=ap.parse_args()
    if args.task=="freeze":freeze()
    else:
        import setting_damage_results as results
        getattr(results,args.task)(args)
