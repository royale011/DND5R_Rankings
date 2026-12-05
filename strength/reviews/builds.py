"""Extract attested character advancement; these receipts are not scores."""
from collections import Counter
import re,json


def manuscript_index():
    """Reconstruct only the source and advancement tables, never the reviews or prior scores."""
    import sqlite3
    from .index import sections
    from .original import INPUTS, source_path

    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    try:
        db.executescript("""
            CREATE TABLE document(identity TEXT PRIMARY KEY);
            CREATE TABLE section(identity TEXT,title TEXT,body TEXT,source_line INTEGER);
            CREATE TABLE build(identity TEXT PRIMARY KEY,source_path TEXT,career_text TEXT,
                               source_line INTEGER,measured_key TEXT,measurement_scope TEXT);
        """)
        db.execute("PRAGMA foreign_keys=ON")
        for identity, meta in sorted(json.loads((INPUTS/"sources.json").read_bytes()).items()):
            _, _, parts, _, _ = sections(source_path(identity))
            db.execute("INSERT INTO document VALUES(?)", (identity,))
            db.executemany("INSERT INTO section VALUES(?,?,?,?)", ((identity,*p) for p in parts))
            relevant = [p for p in parts if any(t in p[0] for t in ("等级路线","可执行构筑","构筑总表","固定构筑"))]
            variant = "ValorTurret" if "咒唤微元素炮台" in identity else None
            db.execute("INSERT INTO build VALUES(?,?,?,?,?,?)",
                       (identity,meta["original_path"],None,relevant[0][2] if relevant else None,variant,"original"))
        progression(db)
        db.commit()
        return db
    except BaseException:
        db.close()
        raise

PLANS=(
 ('Dora',(('Artificer',11),('Rogue',4),('Artificer',5))),
 ('Pistolero',(('Warlock',2),('Bard',18))),
 ('咒唤微元素炮台',(('Warlock',2),('Bard',18))),
 ('光环辅助施法者',(('Paladin',6),('Bard',14))),
 ('魅力武器前排',(('Paladin',1),('Warlock',1),('Paladin',5),('Warlock',13))),
 ('Celestial Generalist',(('Paladin',1),('Warlock',19))),
 ('塔拉什克侦探',(('Artificer',1),('Wizard',19))),
 ('护甲法师',(('Fighter',1),('Wizard',19))),
 ('魔法装备武器平台',(('Artificer',5),('Fighter',2),('Artificer',13))),
 ('远程武器专家',(('Fighter',5),('Ranger',3),('Fighter',12))),
 ('形态防御游击',(('Druid',3),('Monk',2),('Druid',15))),
 ('Sorlock',(('Sorcerer',1),('Warlock',2),('Sorcerer',17))),
 ('高速多段攻击猎手',(('Monk',5),('Ranger',1),('Monk',14))),
 ('神术装甲法师',(('Cleric',1),('Wizard',19))),
 ('技能控制混合',(('Rogue',9),('Wizard',11))))
CN={'制图师奇械师':'Artificer','奇械师':'Artificer','战地匠师':'Artificer','盗贼':'Rogue','游荡者':'Rogue','诡术师':'Rogue','圣武士':'Paladin','魔契师':'Warlock','战士':'Fighter','战斗大师':'Fighter','猎人':'Ranger','游侠':'Ranger','法师':'Wizard','幻术师':'Wizard','预言师':'Wizard','吟游诗人':'Bard','勇气诗人':'Bard','德鲁伊':'Druid','武僧':'Monk','术士':'Sorcerer','牧师':'Cleric'}
def progression(db):
 db.executescript("""CREATE TABLE build_level(identity TEXT NOT NULL REFERENCES document,variant TEXT NOT NULL, level INTEGER NOT NULL,
   added_class TEXT NOT NULL,class_levels TEXT NOT NULL,source_line INTEGER NOT NULL,basis TEXT NOT NULL,
   PRIMARY KEY(identity,variant,level)) WITHOUT ROWID;""")
 for identity,path,career,line,key,_ in db.execute('SELECT * FROM build').fetchall():
  seqs=[('default',p) for n,p in PLANS if n in identity]
  if len(seqs)!=1:raise ValueError(('ambiguous published progression',identity))
  if key=='ValorTurret':seqs.append(('Fighter2_turret',(('Fighter',1),('Warlock',2),('Bard',10),('Fighter',1),('Bard',6))))
  for variant,parts in seqs:
   order=[cl for cl,n in parts for _ in range(n)];assert len(order)==20
   anchors={}
   if variant=='default':
    for title,body,at in db.execute("SELECT title,body,source_line FROM section WHERE identity=? AND (title LIKE '%等级路线%' OR title LIKE '%构筑总表%' OR title LIKE '%可执行构筑%' OR title LIKE '%固定构筑%')",(identity,)):
     fixed=next(((i+at+1,x) for i,x in enumerate(body.splitlines()) if x.startswith('|') and any(word in x.split('|')[1] for word in ('升级顺序','等级顺序'))),None)
     if fixed:
      for lv in range(1,21):anchors[lv]=(fixed[0],'printed advancement order')
     for i,x in enumerate(body.splitlines()):
      if not x.startswith('|'):continue
      cols=x.split('|')
      if len(cols)<3:continue
      t=re.fullmatch(r'\s*(\d+)(?:\s*[-～—–至]\s*(\d+))?\s*',cols[1]);txt=cols[2].strip()
      if not t or t[2] and int(t[2])>20 or not txt:continue
      lo=int(t[1]);hi=int(t[2] or t[1])
      if not 1<=lo<=hi<=20:continue
      character=dict()
      for m in re.finditer('('+'|'.join(sorted(CN,key=len,reverse=True))+r')\s*(\d+)(?:\s*[-～—–至]\s*(\d+))?',txt):
       character[CN[m[1]]]=[int(m[2]),int(m[3] or m[2])]
      if not character:continue
      lo_end=Counter(order[:lo]);hi_end=Counter(order[:hi])
      if any(lo_end[c]!=a or hi_end[c]!=b for c,(a,b) in character.items()):
       raise ValueError(('source level table differs',identity,lo,hi,txt,dict(lo_end),dict(hi_end)))
      for lv in range(lo,hi+1):anchors[lv]=(at+i+1,'verified printed progression row')
   else:
    title,body,at=db.execute("SELECT title,body,source_line FROM section WHERE identity=? AND title='战士2爆发变体'",(identity,)).fetchone()
    if not all(x in body for x in ('战士1','魔契师1-2','吟游诗人1-10','战士2','吟游诗人11-16')):raise ValueError('unverified turret order')
    anchors={lv:(at+2,'explicit printed fighter variant; 1/2/10/1/6') for lv in range(1,21)}
   if not anchors:raise ValueError(('no documented build advancement',identity))
   levels=Counter()
   for lv,cls in enumerate(order,1):
    levels[cls]+=1
    pos,why=anchors.get(lv,(line,'interpolated solely between verified levels of the same continuous class progression'))
    db.execute('INSERT INTO build_level VALUES(?,?,?,?,?,?,?)',(identity,variant,lv,cls,json.dumps(dict(levels),sort_keys=True),pos,why))
 return db.execute('select count(*) from build_level').fetchone()[0]
