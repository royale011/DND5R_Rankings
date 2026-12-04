"""Publish edition-qualified public review eligibility. Separately authored builds are not class-rank rows."""
from __future__ import annotations
import csv,hashlib,json,os,re,sys
from collections import Counter,defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
NOTES=ROOT/'docs/work-notes/published-coverage'
UA_DRUID="https://media.wizards.com/2016/dnd/downloads/UA_Druid11272016_CAWS.pdf"
DDB="https://www.dndbeyond.com/sources"
DROP="https://www.dndbeyond.com/sources/dnd"
WAR="https://www.dndbeyond.com/posts/2286-kibblestastys-warlord-class-is-now-on-d-d-beyond"
Q4="https://www.dndbeyond.com/posts/2235-q4-2026-partnered-content-release-schedule"
Q3="https://www.dndbeyond.com/posts/2195-q3-2026-partnered-content-release-schedule"
Q1="https://www.dndbeyond.com/posts/2126-q1-2026-partnered-content-release-schedule"
YAT="https://www.dndbeyond.com/sources/dnd/otfy"
EXCLUDE={
 'GuideDrakkenheim':('historical','independent_same_edition_in_raw','https://ghostfiregaming.com/sc-guide-to-drakkenheim/ | '+Q4+' | https://www.dndbeyond.com/forums/d-d-beyond-general/general-discussion/244252-reddit-posts-and-comments-from-wotc-staff-for-the','Sebastian Crowe 这本独立指南已被英文 raw 完整收录。DDB 的 Dungeons 和 Monsters 是不同出版物，保留本书旧测对照。'),
 'ChroniclesOfEberron':('historical','independent_same_edition_in_raw','https://keith-baker.com/kbp-chronicles/ | '+Q1+' | '+Q3,'作者确认独立 PDF 和按需印刷。DDB 合作书为 Exploring Eberron 与 Quickstone 等其他书目。'),
 'MercerMaestro':('historical','independent_same_edition_in_raw','https://www.dmsguild.com/product/183630/College-of-the-Maestro--Bard-College-Option','作者的 DMs Guild 版有英文 raw。同版本缺少单独的 DDB 合作发行依据。'),
 'MercerFundamentalChaos':('historical','raw_without_qualified_publication','5etools-homebrew/subclass/Matthew Mercer; Fundamental Chaos.json#/_meta/sources/0','英文 raw 的来源链接是观众维护的资料页，未能核实可独立评审的发行版。'),
 'ktwe':('historical','independent_same_edition_in_raw','https://www.gmbinder.com/share/-M5jFV5mDxXYWp46Mt5s | '+WAR,'作者独立扩展 Expanded Tactics 已在英文 raw。数字包 316 的八个子职不含 Gifted 和 Spellweaver。'),
 'ObojimaOathOfDelivery':('historical','independent_same_edition_in_raw','https://obojima.com/products/oath-of-delivery-paladin-subclass | '+YAT,'出版社另售的投递之誓被镜像放入 Yatamon。DDB 同书正式目录仅列 Neko Duelist、Fortune Rogue 和 Coven Patron。')}
MARKET={
 'BH2022':'https://www.dndbeyond.com/classes/blood-hunter',
 'MercerGunslinger':'https://www.dndbeyond.com/subclasses/2746958-gunslinger-cr',
 'LoRDToB':'https://www.dndbeyond.com/sources/lrdtob',
 'KT-CLL':WAR,'ObojimaTalesYatamon':YAT,'ExploringEberron24':Q1,'FoEQuickstone':Q3,'Magus2024':Q4,
 'FGoFD24':Q3,'BoundByBlood':Q3,'24GriffonsSaddlebag1':Q1,'ValdaPlayerPack2':Q3,
 'BookOfEbonTides':'https://marketplace.dndbeyond.com/beyond-digital/SRC-00151','CthulhuTorchlight':'https://marketplace.dndbeyond.com/category/DBIRFDZMU','IllriggerRevised':'https://www.dndbeyond.com/classes/2190880-illrigger','TLotRR':'https://marketplace.dndbeyond.com/category/DB0000154','SGEHPP':'https://www.dndbeyond.com/sources/dnd/sgehpp','Pugilist2024':'https://marketplace.dndbeyond.com/category/DBQ4AXQ3W','NorthlandsWorldbook':'https://www.dndbeyond.com/sources/dnd/nwb','GrimHollowPG24':'https://marketplace.dndbeyond.com/category/DBCMZU4R2','GrimHollowPlayerPack':'https://marketplace.dndbeyond.com/category/SRC-00150','TalDoreiCampaignSettingReborn':'https://marketplace.dndbeyond.com/TTRPG/SRC-00123','CrookedMoon24':'https://marketplace.dndbeyond.com/BB-3P-crookedmoon/CB8NCKVST','PartneredDDDoD':'https://marketplace.dndbeyond.com/category/K00RK8T','ValdaGunslinger':'https://marketplace.dndbeyond.com/category/DBGYLCFKE','ValdaPlayerPack':'https://marketplace.dndbeyond.com/category/DBFJVUWLA'}
def write(path,fields,rows):
 path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_name(path.name+'.part')
 with tmp.open('w',newline='',encoding='utf-8-sig') as f:
  writer=csv.DictWriter(f,fields,lineterminator='\n');writer.writeheader();writer.writerows(rows)
 os.replace(tmp,path)
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main(out,*,identity_file=None,pairs_file=None,approved_file=None):
 if __package__:
  from .scope_inputs import read as read_scope,selection_for,HISTORICAL_IDENTITIES_SHA
 else:
  if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
  from strength.resources.scope_inputs import read as read_scope,selection_for,HISTORICAL_IDENTITIES_SHA
 raw=Path(identity_file) if identity_file is not None else NOTES/'identities.csv'
 pair_source=Path(pairs_file) if pairs_file is not None else NOTES/'book-pairs.csv'
 subjects=read_scope(raw);inp_sha=digest(raw)
 scope=[];books=defaultdict(list);counts=Counter()
 for i,r in enumerate(subjects,2):
  key,src,kind,base,book=r['身份'],r['来源'],r['范围'],r['本职'],r['许可册']
  local=r['源文'];local_meta=local+'#/_meta/sources'
  if kind=='旧中文档案对照':
   state,authority='unverified','unverified_chinese_archive';proof=local+(' | '+UA_DRUID if 'Druid' in key else '');why='现有中文归档只有译文，未找到对应WotC试测或可确认身份的独立原刊。'+(' 标注的官方 Druid 期只有梦境、牧者、暮光。' if 'Druid' in key else '')
  elif src in EXCLUDE:state,authority,proof,why=EXCLUDE[src]
  elif kind=='UA 映射' and book in EXCLUDE:
   state,authority,proof,note=EXCLUDE[book];why='神圣奇术选用的领域来源在本轮公共准用范围外。'+note
  elif kind=='UA 映射':
   state,authority,proof,why='included','wotc_ua_named_mapping',local,'依正式 UA 的具名领域映射，仅取得合法级门及指定领域的权利。'
  elif kind=='UA':state,authority,proof,why='included','wotc_ua',local,'WotC Unearthed Arcana 当前适用版本。'
  elif kind in ('官方','EGW对照','TCE 协力者','Plane Shift 出版对照'):
   state,authority,proof,why='included','wotc_official',local,'WotC 实际发行版；特殊对照与适用等级各自保留。'
   if src=='DnDBeyondDrops':authority='wotc_official_digital';why='D&D Beyond Drops 第一方发行，镜像目录不影响准入。'
  else:
   state,authority,proof,why='included','partnered_publication',MARKET.get(src,local_meta),'对应出版物的正式合作或授权角色。许可受本书、版本和具体购买范围限制。'
   if src=='KT-CLL':proof+=' | docs/work-notes/published-coverage/warlord-publication.md';why='DDB 316 本职及八个子职；扩展印本按单独许可处理。'
  row=dict(identity=key,status=state,authority=authority,evidence=proof,reason=why,source=src,licensed_book=book,group=kind,role='base' if key==base or key.startswith('base:') else 'subclass',level_limit=r['截止级'],variant_policy='same/related/selective inherit this identity',original_locator=local,original_hash=r['原文指纹'])
  scope.append(row);books[src,state,authority,proof,why].append(key);counts[state]+=1
 # An unrecognised independent edition must have its own publication decision.
 # The directory that supplies the rules is never proof of a partner release.
 if inp_sha!=HISTORICAL_IDENTITIES_SHA and approved_file is None:
  licensed=json.loads(Path(__file__).with_name('edition-permissions.json').read_bytes())['editions']
  accepted={(r['source'],r['licensed_book'],file) for r in licensed for file in r['source_files']}
  for r in scope:
   if r['status']!='included' or r['authority']!='partnered_publication':continue
   rawpath=Path(r['original_locator'])
   if rawpath.is_absolute() or '..' in rawpath.parts:raise ValueError(('unsafe rule locator',str(rawpath)))
   source_record=ROOT/rawpath
   supplied=(r['source'],r['licensed_book'],r['original_locator']) in accepted or r['source'] in MARKET
   if source_record.is_file() and source_record.suffix=='.json':
    doc=json.loads(source_record.read_bytes())
    supplied=supplied or any(x.get('json') in (r['source'],r['licensed_book']) and x.get('partnered') is True for x in doc.get('_meta',{}).get('sources',[]))
   if not supplied:r.update(status='unverified',authority='edition_permission_unverified',evidence=r['original_locator'],reason='当前规则对象有正文，但缺少这一本的合作或独立发行依据。可载入当版独立核过的准入决定。')
 scope,counts=selection_for(subjects,scope,approved_file,inp_sha)
 books=defaultdict(list)
 for r in scope:books[r['source'],r['status'],r['authority'],r['evidence'],r['reason']].append(r['identity'])
 path=out/'public-scope.csv';write(path,scope[0].keys(),scope)
 pr=[dict(source=s,status=status,authority=a,verified_identities=len(keys),evidence=p,reason=why) for (s,status,a,p,why),keys in sorted(books.items())]
 write(out/'public-scope-publications.csv',pr[0].keys(),pr)
 pairs=read_scope(pair_source)
 by={r['identity']:r for r in scope};ps=[]
 for r in pairs:
  k=r['身份']
  if k not in by:continue
  for variant in ['same']+(['related'] if r['另开关联时增加的整册选项'] else [])+(['selective'] if k=='Gunslinger/Spellslinger/ValdaGunslinger' else []):
   ps.append(dict(identity=k,variant=variant,status=by[k]['status'],authority=by[k]['authority'],full_shelves=r['默认整册选项'],additional=(r['另开关联时增加的整册选项'] if variant!='same' else '')))
 write(out/'public-scope-shelves.csv',ps[0].keys(),ps)
 receipt=dict(inputs={'identity_rows':inp_sha,'book_pairs':digest(pair_source),**({'approved_scope':digest(Path(approved_file))} if approved_file else {})},authoritative={'scope':digest(path),'publications':digest(out/'public-scope-publications.csv'),'shelves':digest(out/'public-scope-shelves.csv')},
  counts=dict(counts),class_subclass_subjects=len(scope),build_series='15 known public build manuscripts in separate review-build table',interpretation='raw directory never grants publication rights; separately licensed same-edition products are included; no private corpus scanned')
 tmp=out/'public-scope-ready.json.part';tmp.write_text(json.dumps(receipt,ensure_ascii=False,sort_keys=True,indent=2)+'\n','utf8');os.replace(tmp,out/'public-scope-ready.json');print(dict(counts),receipt['authoritative']['scope'])
 return scope
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('output',type=Path);p.add_argument('--identities',type=Path);p.add_argument('--pairs',type=Path);p.add_argument('--approved',type=Path);a=p.parse_args()
 main(a.output,identity_file=a.identities,pairs_file=a.pairs,approved_file=a.approved)
