from pathlib import Path
import csv,sqlite3,json,re
w=Path.cwd();base=w/'tmp/strength-vectors/stage';db=sqlite3.connect((base/'review-index.sqlite3').as_uri()+'?mode=ro',uri=True);db.row_factory=sqlite3.Row
res=sqlite3.connect((base/'resource-index.sqlite3').as_uri()+'?mode=ro',uri=True);res.row_factory=sqlite3.Row
raw={r['身份']:r for r in csv.DictReader((w/'docs/work-notes/published-coverage/identities.csv').open(encoding='utf-8-sig'))}
out=[]
for d in db.execute("select * from document where shared_source=0 and original_sha256 is not null order by identity"):
 who=d['identity'];missing=[q['axis'] for q in db.execute("select axis from design where identity=? and grade is null",(who,))]
 if not missing:continue
 active=[dict(q) for q in db.execute('select axis,grade,rationale,source_line from design where identity=? and grade is not null',(who,))]
 evidence=[dict(q) for q in res.execute("select f.level,r.id,r.name,r.locator,f.condition from feature_gate f join resource r on f.resource_id=r.id where f.identity=? and r.kind=? and r.name not in ('Ability Score Improvement','Epic Boon','Subclass Feature') order by f.level,r.name,r.id",(who,'classFeature' if d['role']=='base' else 'subclassFeature'))]
 notes=[dict(q) for q in db.execute("select title,source_line,body from section where identity=? and section_kind in ('mechanics','editorial','role') order by ordinal",(who,))]
 out.append(dict(index=len(out),identity=who,role=d['role'],old=active,need=missing,evidence=evidence,notes=[{'title':q['title'],'line':q['source_line'],'sample':' '.join(q['body'].split())[:280]} for q in notes]))
p=w/'tmp/strength-vectors/design-review-queue/maturity-sources.json';p.write_text(json.dumps(out,ensure_ascii=False,separators=(',',':')),'utf8')
from collections import Counter
print(len(out),Counter(q['identity'].split('/')[0] if '/' in q['identity'] and not q['identity'].startswith('build:') else 'base or build' for q in out))
