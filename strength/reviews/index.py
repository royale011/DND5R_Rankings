"""Read-only editorial corpus with a versioned source for every section; emit no Markdown."""
from __future__ import annotations
from collections import defaultdict,Counter
from pathlib import Path
import csv,hashlib,json,os,re,sqlite3,sys,unicodedata
ROOT=Path(__file__).resolve().parents[2]
NOTES=ROOT/'docs/work-notes/published-coverage'
AXES=('设计质量','主题','能力设计质量','主题与能力关联度','结构成熟度')
SHARED='Rankings/血猎手/渎魂圣约（血猎手）.md'
def norm(s):return ''.join(c for c in unicodedata.normalize('NFKC',s).lower().replace('’',"'") if c.isalnum())
def bare(s):
 s=unicodedata.normalize('NFKC',s)
 return norm(re.sub(r'\([^()]*\)','',s).strip())
def safe(s):
 return s.translate(str.maketrans({'/':'／','\\':'／',':':'：','?':'？','*':'＊','"':'＂','<':'＜','>':'＞','|':'｜'})).strip()
def sha(b):return hashlib.sha256(b).hexdigest()
def csvmeta(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def sections(p):
 raw=p.read_bytes();lines=raw.decode('utf-8-sig').splitlines(keepends=True)
 h1=next((i for i,t in enumerate(lines) if t.startswith('# ')),None)
 title=lines[h1].strip()[2:].strip() if h1 is not None else p.stem
 starts=[];fence=None
 for i,t in enumerate(lines):
  q=t.strip()
  if q.startswith(('~~~','\x60\x60\x60')):
   mark=q[:3];fence=None if fence==mark else mark if fence is None else fence
  if fence is None and t.startswith('## '):starts.append(i)
 start=(h1+1) if h1 is not None else 0
 pre=''.join(lines[start:starts[0] if starts else len(lines)])
 return title,pre,[(lines[a].strip()[3:],''.join(lines[a+1:b]),a+1) for a,b in zip(starts,starts[1:]+[len(lines)])],sha(raw),''.join(lines)
def section_type(name):
 if name in ('目录','快速导航'):return 'navigation'
 if '设计' in name and ('评分' in name or '评价' in name):return 'design'
 if '开放' in name or '改进问题' in name:return 'open_questions'
 if any(x in name for x in ('排行榜','总榜','排名','综合评','分项评','分项理','相邻档','定档','定级','阶段评级','实际评级','横向校准','各项评级')):return 'historical_strength'
 if any(x in name for x in ('伤害校准','DPR','近战与首轮','数值复核','三轮')):return 'historical_measurement'
 if any(x in name for x in ('来源','资料确认','原文','裁定','规则核对','版本')):return 'source'
 if '定位' in name or '岗位' in name:return 'role'
 if '社区' in name:return 'community'
 if any(x in name for x in ('等级路线','构筑','成长','能力','特性','法术','资源','动作','专注','核心规则')):return 'mechanics'
 if '评价' in name or '评测' in name:return 'editorial'
 return 'commentary'
def rank_values(t):
 return bool(re.search(r'(?<![A-Za-z0-9])(?:EX|S\\?\\?\\?|[SABCDE][+＋−-]{1,2}|[SABCDEF](?=[/／、|｜]))(?![A-Za-z0-9])',t) or re.search(r'\b\d+(?:\.\d+)?[%％]',t))
def version(text):
 refs=sorted(set(re.findall(r'(?i)\b(?:overall|functional|dpr|design-rubric)-v\d+(?:\.\d+){1,2}',text)))
 return ', '.join(refs) or '旧稿未标量尺版，以稿件SHA定位'
def split_row(t):
 return [s.strip().replace('**','').replace('\x60','') for s in re.split(r'(?<!\\)\|',t.strip().strip('|'))]
def parse_design(ls):
 out=[]
 grade=r'(EX|[SABCDEF][+＋−-]{0,2})'
 for hdr,body,line in ls:
  if section_type(hdr)!='design':continue
  lines=body.splitlines();found={}
  for ix,t in enumerate(lines):
   st=t.strip()
   if not st:continue
   axis=val=reason=None
   if st.startswith('|'):
    fields=re.split(r"(?<!\\)\|",st.strip().strip("|"))
    fields=[x.strip() for x in fields]
    if len(fields)>=2:fields[:2]=[x.replace("**","").replace(chr(96),"").strip() for x in fields[:2]]
    if len(fields)>=2 and fields[0] in AXES and (m:=re.fullmatch(grade,fields[1].strip())):
     axis=fields[0];val=m.group(1);reason=' | '.join(fields[2:]).strip()
   else:
    shown=re.sub(r'^(?:[-*]\s+|\d+[.)]\s*)','',st).replace('**','').replace('\x60','').strip()
    m=re.match(r'('+('|'.join(sorted(AXES,key=len,reverse=True)))+r')\s*[:：=]\s*'+grade+r'(?=$|[\s。:：、（(，,—-])\s*[。:：、，,—-]?\s*(.*)$',shown)
    if m:axis,val,reason=m.group(1),m.group(2),m.group(3)
   if not axis:continue
   if not reason:
    rest=[]
    for next_line in lines[ix+1:]:
     s=next_line.strip()
     if s.startswith(('|','#')) or re.match(r'^(?:[-*]\s+|\d+[.)])',s):break
     if s:rest.append(s)
    reason=' '.join(rest)
   if axis in found and found[axis][1]!=val:raise ValueError(('conflicting source design grades',axis,found[axis][1],val))
   found[axis]=(axis,val,reason,line+1+ix)
  out+=list(found.values())
 return out
DIR={'Artificer':'奇械师','Barbarian':'野蛮人','Bard':'吟游诗人','Cleric':'牧师','Druid':'德鲁伊','Fighter':'战士','Monk':'武僧','Paladin':'圣武士','Ranger':'游侠','Rogue':'游荡者','Sorcerer':'术士','Warlock':'魔契师','Wizard':'法师',
 'Blood Hunter':'血猎手','Gunslinger':'铳士','Pugilist':'拳斗士','Illrigger':'邪狱使','Magus':'魔战士','Warlord':'军阀','Kindred':'血族','Mystic':'秘术师','Psion':'灵能使','Expert Sidekick':'专家协力者','Warrior Sidekick':'武者协力者','Spellcaster Sidekick':'施法者协力者','Ranger (Revised)':'游侠（修订版）','Ranger (Ambuscade)':'游侠（伏击版）'}
SOURCE_HINT={'XPHB':('xphb','2024'),'WoW':('wow','魔兽世界','魔兽'),'XUA':('ua',),'EGW':('egw','荒洲'),'FRHoF':('frhof','被遗忘的国度'),'DnDBeyondDrops':('drops','远坠'),'XGE':('xge','珊娜萨'),'SCAG':('scag','剑湾'),'TCE':('tce','塔莎'),'BookOfEbonTides':('黯潮','ebontides'),'HelianasGuidetoMonsterHunting':('heliana','海莲娜'),'GriffonsSaddlebag2':('狮鹫鞍包','griffons'),'24GriffonsSaddlebag1':('狮鹫','griffon'),'HumblewoodCampaignSetting':('谦卑林',),'HumblewoodTales':('谦卑林故事',),'TalDoreiCampaignSettingReborn':('塔尔多雷',),'FGoFD24':('花龙','floral'),'ObojimaTallGrass':('胧忆岛',),'GrimHollowPG24':('鬼魅','grimhollow'),'CrookedMoon24':('歪曲','crookedmoon'),'BH2022':('血猎手',)}
CREATE="""
PRAGMA foreign_keys=ON;
CREATE TABLE document(identity TEXT PRIMARY KEY,path TEXT NOT NULL UNIQUE,title TEXT NOT NULL,preamble TEXT NOT NULL,original_sha256 TEXT,
 origin_path TEXT,edition TEXT NOT NULL,authority TEXT NOT NULL,map_basis TEXT NOT NULL,status TEXT NOT NULL,shared_source INTEGER NOT NULL DEFAULT 0,role TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE section(identity TEXT NOT NULL REFERENCES document,ordinal INTEGER NOT NULL,title TEXT NOT NULL,body TEXT NOT NULL,section_kind TEXT NOT NULL,
 source_line INTEGER NOT NULL,version TEXT NOT NULL,contains_legacy_value INTEGER NOT NULL,PRIMARY KEY(identity,ordinal)) WITHOUT ROWID;
CREATE TABLE design(identity TEXT NOT NULL REFERENCES document,axis TEXT NOT NULL,grade TEXT,rationale TEXT,source_line INTEGER,source_sha256 TEXT,
 state TEXT NOT NULL,PRIMARY KEY(identity,axis)) WITHOUT ROWID;
CREATE TABLE variant(identity TEXT NOT NULL REFERENCES document,variant TEXT NOT NULL,PRIMARY KEY(identity,variant)) WITHOUT ROWID;
CREATE TABLE historical(identity TEXT PRIMARY KEY,reason TEXT NOT NULL,authority TEXT NOT NULL,evidence TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE build(identity TEXT PRIMARY KEY REFERENCES document,source_path TEXT NOT NULL,career_text TEXT,source_line INTEGER,
 measured_key TEXT,measurement_scope TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE preceding_edition(identity TEXT NOT NULL REFERENCES document,edition TEXT NOT NULL,path TEXT NOT NULL,sha256 TEXT NOT NULL,title TEXT NOT NULL,reason TEXT NOT NULL,PRIMARY KEY(identity,edition,path)) WITHOUT ROWID;
CREATE TABLE preceding_section(identity TEXT NOT NULL,edition TEXT NOT NULL,ordinal INTEGER NOT NULL,title TEXT NOT NULL,body TEXT NOT NULL,source_line INTEGER NOT NULL,PRIMARY KEY(identity,edition,ordinal)) WITHOUT ROWID;
CREATE TABLE source_file(path TEXT PRIMARY KEY,sha256 TEXT NOT NULL,role TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE manifest(k TEXT PRIMARY KEY,v TEXT NOT NULL) WITHOUT ROWID;
"""
def choose(r,docs,old,prior,manual):
 key=r['身份'];cls=r['本职'];cn=r['中文'];en=r['名称'];source=r['来源'];mapped=bool(r['领域来源'])
 dir_name=DIR.get(cls,cls)
 q=Path('Rankings')/dir_name
 if key in manual:
  entry=manual[key]
  if isinstance(entry,dict):return entry['path'],entry.get('origin'),'confirmed edition; new path' if not entry.get('origin') else 'source-qualified manual match',False
  if entry not in docs:raise KeyError((key,entry))
  return entry,entry,'source-qualified manual match',False
 if key==cls or key.startswith('base:'):
  p=(q/'README.md').as_posix()
  return p,p if p in docs else None,'current class directory' if p in docs else 'new class directory',False
 if cls=='Blood Hunter' and r['分支']:
  return (q/'渎魂圣约'/f'{safe(cn.split("·")[-1])}.md').as_posix(),SHARED,'explicit patron and shared source',True
 if mapped:q=q/'神圣奇术';cn=cn.split('·')[-1].strip();en=en.split('—')[-1].strip()
 if key in manual:
  p=manual[key];return p,p,'source-qualified manual match',False
 pool=[(k,v) for k,v in docs.items() if Path(k).parent==q and Path(k).name!='README.md']
 vals={bare(cn),bare(en),bare(en.replace(' (UA)',''))};vals.discard('')
 hint=next((SOURCE_HINT[v] for v in SOURCE_HINT if source==v),())
 if source.startswith(('UA','XUA')):hint=(*hint,'ua')
 matches=[]
 for k,v in pool:
  p=Path(k);stem=p.stem
  if any(token.lower() in stem.lower() and token!=source and not mapped for token in ('GuideDrakkenheim','ChroniclesOfEberron','MercerMaestro','MercerFundamentalChaos')):continue
  if any(token.lower() in stem.lower() and token!=r['许可册'] for token in ('GuideDrakkenheim','ChroniclesOfEberron')):continue
  n=bare(stem);body=v[0]+' '+v[1].replace('\n',' ')[:550]+' '+v[-1][:1700]
  exact=n in vals
  if not exact and len(n)>3 and mapped:exact=any(n==bare(t.removeprefix('神圣奇术')) for t in (cn,en))
  eng=r['名称'].replace(' (UA)','').lower()
  if not exact and len(eng)>7 and eng in body.lower() and (bare(v[0]) in vals or any(a in n for a in vals)):exact=True
  if not exact:continue
  score=4*int(norm(source) in norm(stem))+4*sum(norm(h) in norm(stem) for h in hint)+2*int(norm(source) in norm(body))+2*int(n==bare(cn))
  if re.search(r'[(（](?:5[ER]\s*)?UA[)）]',stem,re.I) and not source.startswith(('UA','XUA')) and not mapped:continue
  hits=[t for t in ('WoW','EGW','BookOfEbonTides','GrimHollowPG24','CrookedMoon24','XUA') if t!=source and any(norm(h) in norm(stem) for h in SOURCE_HINT.get(t,()))]
  if hits:score-=6
  if k in prior.get(key,set()):score+=15
  matches.append((score,k))
 if len(matches)==1 or len(matches)>1 and sorted(matches,reverse=True)[0][0]>sorted(matches,reverse=True)[1][0]:
  p=max(matches)[1]
  return p,p,'current source and class directory',False
 pre=next((p for p in prior.get(key,set()) if p in docs and Path(p).parent==q),None)
 if pre:return pre,pre,'explicit checklist link',False
 label=cn.strip() or en
 if mapped:
  label=label+'（'+safe(r['领域来源'].split('/')[-1])+'）'
 elif ('UA' in source or r['范围'] not in ('官方','EGW对照')) and source not in label:label+='（'+source+'）'
 p=(q/(safe(label)+'.md')).as_posix()
 if p in docs:p=(q/(safe(label)+'〔'+safe(source)+'〕.md')).as_posix()
 return p,None,'new source-qualified path' if not matches else 'ambiguous; provisionally separate',False
def reference_reasons(label):
 return '既有稿记录了真实职业搭配和级序。本轮数字必须来自同一路线，尚无全维度已签人席。'
def main(out):
 path=out/'review-index.sqlite3';tmp=path.with_name(path.name+'.part')
 if tmp.exists():tmp.unlink()
 db=sqlite3.connect(tmp);db.executescript(CREATE)
 scopes={r['identity']:r for r in csvmeta(out/'public-scope.csv')};ss={r['身份']:r for r in csvmeta(NOTES/'identities.csv')};sources=sorted((ROOT/'Rankings').rglob('*.md'));docs={p.relative_to(ROOT).as_posix():sections(p) for p in sources}
 manual_path=ROOT/'strength/reviews/review-matches.json';manual=json.loads(manual_path.read_text('utf8')) if manual_path.exists() else {}
 checklist=(ROOT/'official-review-checklist.md').read_text('utf-8-sig');prior=defaultdict(set)
 for line in checklist.splitlines():
  cols=[x.strip() for x in line.split('|')]
  if len(cols)<8 or ' - ' not in cols[3]:continue
  cls,en=cols[3].split(' - ',1);key=cls+'/'+en+'/'+cols[5]
  for ref in re.findall(r'Rankings/[^)\x60|\n]+?\.md',line):prior[key].add(ref)
 linked={};collision=[];summary=Counter();missing=[]
 for p,v in docs.items():db.execute('INSERT INTO source_file VALUES(?,?,?)',(p,v[3],'existing public manuscript'))
 def emit(k,path,origin,basis,shared,role,authority,title):
  if origin:
   title,pre,segs,h,all_text=docs[origin];ver=version(all_text)
  else:pre='';segs=[];h=None;ver='新稿尚无旧量尺'
  if path in linked:raise ValueError(('two subjects share a destination',path,linked[path],k))
  linked[path]=k;db.execute('INSERT INTO document VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(k,path,title,pre,h,origin,ver,authority,basis,'existing' if origin else 'new',int(shared),role))
  for i,(name,body,line) in enumerate(segs):
   kind=section_type(name);risk=kind in ('historical_strength','historical_measurement') or rank_values(body)
   db.execute('INSERT INTO section VALUES(?,?,?,?,?,?,?,?)',(k,i,name,body,kind,line,ver,int(risk)))
  meta={x[0]:x for x in parse_design(segs)}
  for n in AXES:
   row=meta.get(n);db.execute('INSERT INTO design VALUES(?,?,?,?,?,?,?)',(k,n,row[1] if row else None,row[2] if row else None,row[3] if row else None,h,('shared historical assessment' if shared else 'recorded') if row else 'no original axis recorded'))
  summary[('shared' if shared else 'existing') if origin else 'new']+=1
  if not origin:missing.append((k,path,basis))
  return segs
 for k,state in scopes.items():
  if state['status']!='included':
   db.execute('INSERT INTO historical VALUES(?,?,?,?)',(k,state['reason'],state['authority'],state['evidence']));continue
  row=ss[k];p,orig,basis,shared=choose(row,docs,state,prior,manual)
  if p in linked and not manual.get(k):
   if orig and k!=linked[p]:raise ValueError(('ambiguous existing match',k,linked[p],orig))
   p=str(Path(p).with_name(Path(p).stem+'〔'+safe(row['来源'])+'〕.md')).replace('\\','/')
  emit(k,p,orig,basis,shared,state['role'],state['authority'],row['中文'])
 history=json.loads((ROOT/'strength/reviews/previous-editions.json').read_text('utf8'))
 for k,item in history.items():
  if k not in scopes or scopes[k]['status']!='included':continue
  p=item['path'];ed=item['edition'];title,pre,sects,h,_=docs[p]
  db.execute('INSERT INTO preceding_edition VALUES(?,?,?,?,?,?)',(k,ed,p,h,title,'旧版资格、论证与设计等级仅作历史见证'))
  for j,(header,text,line) in enumerate(sects):db.execute('INSERT INTO preceding_section VALUES(?,?,?,?,?,?)',(k,ed,j,header,text,line))
 for row in csvmeta(out/'public-scope-shelves.csv'):
  if row['status']=='included':db.execute('INSERT OR IGNORE INTO variant VALUES(?,?)',(row['identity'],row['variant']))
 for p,info in docs.items():
  if Path(p).parent!=Path('Rankings/构筑') or Path(p).name=='README.md':continue
  k='build:'+Path(p).stem
  segs=emit(k,p,p,'existing published-resource build manuscript',False,'build','separate build series',info[0])
  rows=[(a,b,line) for a,b,line in segs if '等级路线' in a or '可执行构筑' in a or '构筑总表' in a or '固定构筑' in a]
  treated='ValorTurret' if '咒唤微元素炮台' in p else None
  statement=('武器与资源实测的战士2／魔契师2／勇气诗人16变体。默认职业序列另核，整体综合仍待同卡整日材料。' if treated else reference_reasons(p))
  txt='\n\n'.join('## '+a+'\n'+b for a,b,_ in rows)
  db.execute('INSERT INTO build VALUES(?,?,?,?,?,?)',(k,p,txt,rows[0][2] if rows else None,treated,statement))
 if __package__:from .builds import progression
 else:from builds import progression
 checked_build_levels=progression(db)
 count=dict(summary);count.update(build_level_receipts=checked_build_levels,sections=db.execute('SELECT COUNT(*) FROM section').fetchone()[0],registered=db.execute('SELECT COUNT(*) FROM document WHERE role!="build"').fetchone()[0],builds=db.execute('SELECT COUNT(*) FROM build').fetchone()[0],design_recorded=db.execute('SELECT COUNT(*) FROM design WHERE grade IS NOT NULL').fetchone()[0],design_unrecorded=db.execute('SELECT COUNT(*) FROM design WHERE grade IS NULL').fetchone()[0],archive=len(docs))
 assert count['registered']==sum(a['status']=='included' for a in scopes.values()) and count['builds']==15
 assert db.execute('pragma foreign_key_check').fetchone() is None
 for k,v in {'scope_sha256':sha((out/'public-scope.csv').read_bytes()),'counts':count}.items():db.execute('INSERT INTO manifest VALUES(?,?)',(k,json.dumps(v,ensure_ascii=False,sort_keys=True)))
 db.commit();assert db.execute('pragma quick_check').fetchone()[0]=='ok';db.close();os.replace(tmp,path)
 (out/'review-index-path-audit.json').write_text(json.dumps({'counts':count,'newPaths':missing,'sha256':sha(path.read_bytes())},ensure_ascii=False,indent=2)+'\n','utf8')
 print(count)
if __name__=='__main__':main(Path(sys.argv[1]))
