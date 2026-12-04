"""Point from a regional target to a named printed adventure scene when one exists."""
from collections import defaultdict
from functools import cache
import json,re
from library import ROOT,HERE,read,write

BOOKS={
    "arcavios":["5etools-src/data/adventure/adventure-scc-*.json"],
    "etharis":["5etools-homebrew/collection/*Lairs of Etharis.json","5etools-homebrew/collection/*Adventures in Etharis.json"],
    "obojima":["5etools-homebrew/collection/*Tales from the Tall Grass.json","5etools-homebrew/collection/*Tales from Yatamon.json"],
    "humblewood":["5etools-homebrew/collection/*Humblewood Campaign Setting.json","5etools-homebrew/collection/*Humblewood Tales.json"],
    "shadow":["5etools-homebrew/collection/*Book of Ebon Tides.json"],
    "hunt":["5etools-homebrew/collection/*Heliana's Guide To Monster Hunting.json"],
    "middleEarth":["5etools-homebrew/collection/*The Lord of the Rings Roleplaying.json"],
    "drakkenheim":["5etools-homebrew/collection/*Dungeons of Drakkenheim.json","5etools-homebrew/collection/*Monsters of Drakkenheim.json"],
    "night":["5etools-homebrew/collection/*Bound by Blood.json"]
}
TAG=re.compile(r"\{@creature ([^}|]+)(?:\|([^}|]+))?(?:\|[^}]+)?}",re.I)
STRIP=re.compile(r"\{@\w+\s+([^}|]+)(?:\|[^}]*)?}")
def tidy(s):
    for i in range(4):s=STRIP.sub(r"\1",s)
    return s[:120]

def walk(node, headings=()):
    if isinstance(node,dict):
        if n:=node.get("name"):headings=(*headings,tidy(n))
        for k,v in node.items():
            if k not in ("name","id","source","page"):yield from walk(v,headings)
    elif isinstance(node,list):
        for v in node:yield from walk(v,headings)
    elif isinstance(node,str):
        for m in TAG.finditer(node):
            yield m[1].casefold(),(m[2] or "").casefold(),headings

@cache
def occurrences(env):
    found=defaultdict(list)
    for pattern in BOOKS.get(env,[]):
        for book in sorted(ROOT.glob(pattern)):
            raw=json.loads(book.read_text("utf-8-sig"))
            for field in ("adventureData","bookData"):
                for part in raw.get(field,[]):
                    for chapter in part["data"]:
                        title=tidy(chapter.get("name",""))
                        if re.search("bestiary|stat blocks|monster grimoire|appendix [bc].*monsters|appendix c.*creatures|characters? options|classes|friends & foes|monsters and npcs",title,re.I):continue
                        if field=="bookData":
                            # Some books also carry their full adventure in the
                            # book stream; indexing an appendix is not a scene.
                            ok=field=="bookData" and (
                                env=="hunt" and title=="Hunts" or
                                env=="night" and "One Last Goodbye" in title or
                                env=="shadow" and "Encounters" in title or
                                env in ("obojima","humblewood","etharis","middleEarth") and
                                bool(re.search(r"adventures|adventuring phases|world|journey|forest|road|grove|alderheart|encounters|locations|\d+: ",title,re.I)))
                            if not ok:continue
                        for n,src,names in walk(chapter):
                            loc=" › ".join(x for x in names[:5] if x)
                            if not loc:continue
                            row=(book.relative_to(ROOT).as_posix(),loc,src)
                            if row not in found[n]:found[n].append(row)
    return found

def export():
    rows=[]
    opponent={(r["出处"],r["生物"].casefold()):r for r in read(HERE/"setting-damage-opponents.csv")}
    for w in read(HERE/"setting-damage-windows.csv"):
        if w["版本"]!="A":continue
        name=w["目标"].split("/")[-1]
        locs=occurrences(w["环境"]).get(name.casefold(),[])
        same=[loc for loc in locs if not loc[2] or loc[2]==w["数据块"].casefold()]
        if same:
            # Give a printed encounter example; the project's measured distances,
            # number of creatures, tier extension and party objective remain ours.
            f,chapter,_=same[0]
            how="同名数据块的冒险或遭遇原文可定位"
        else:
            o=opponent[w["数据块"],name.casefold()]
            f=o["印本原文文件"];chapter=name+"（数据块）";how="设定题配打印数据块"
        rows.append([w["环境"],w["Tier"],w["窗口"],w["地点"],w["现场任务"],name,w["数据块"],how,f,chapter,len(same)])
    write("setting-damage-scene-sources.csv",["环境","Tier","窗口","本次布置","观察任务","怪物","数据源","出版证据","原文文件","可核对的原章举例","匹配的原文段落数"],rows)
    print(len(rows),"regional windows,",sum(r[7].startswith("同名") for r in rows),"with a named adventure occurrence")

if __name__=="__main__":
    export()
