"""Independent line-level check of original design grades and the absence of same-name edition leaks."""
from pathlib import Path
import json,re,sqlite3,csv
from hashlib import sha256
from .index import AXES,parse_design,DIR
def check(folder):
 db=sqlite3.connect((folder/'review-index.sqlite3').resolve().as_uri()+'?mode=ro',uri=True);db.row_factory=sqlite3.Row;root=Path(__file__).resolve().parents[2]
 matched=0;sample={};gradeRows=0
 for doc in db.execute("SELECT * FROM document WHERE origin_path IS NOT NULL"):
  raw=(root/doc['origin_path']).read_bytes()
  assert sha256(raw).hexdigest()==doc['original_sha256']
  lines=raw.decode('utf-8-sig').splitlines();picked=list(db.execute('SELECT * FROM design WHERE identity=?',(doc['identity'],)));independent={}
  for i,line in enumerate(lines,1):
   parts=[x.strip().strip('*').strip('\x60') for x in line.strip().strip('|').split('|')]
   if not line.strip().startswith('|') or len(parts)<2 or parts[0] not in AXES or not re.fullmatch(r'(?:[SABCDEF]|EX)(?:[+＋−-]{0,2})',parts[1]):continue
   independent[parts[0]]=(parts[1],i)
  for val in picked:
   if val['grade'] is None:assert val['axis'] not in independent;continue
   assert independent[val['axis']]==(val['grade'],val['source_line']),(doc['identity'],val['axis'])
   assert val['rationale'] and val['rationale'] in lines[val['source_line']-1]
   gradeRows+=1
  matched+=1
  if doc['identity'] in ('Artificer/Armorer/EFA','Bard/College of Tragedy/TalDoreiCampaignSettingReborn','Blood Hunter/Order of the Profane Soul/BH2022/The Genie'):
   sample[doc['identity']]={'path':doc['origin_path'],'edition_hash':doc['original_sha256'],'individual_scores':independent,'current_missing':[v['axis'] for v in picked if v['grade'] is None],'scope':'shared' if doc['shared_source'] else 'standalone'}
 # Format-only fixtures supplement the actual source sweep. No original sample is claimed to use a style it lacks.
 artificial=[('设计相关评分','| **设计质量** | **A+** | 原因甲 |\\n- **主题**：**B**。原因乙\\n| 能力设计质量 | A- | |\\n沿用原作者的跨行理由。\\n',4)]
 artificial=[(h,b.replace('\\n','\n'),n) for h,b,n in artificial]
 parsed={r[0]:(r[1],r[2]) for r in parse_design(artificial)}
 if parsed!={'设计质量':('A+','原因甲'),'主题':('B','原因乙'),'能力设计质量':('A-','沿用原作者的跨行理由。')}:raise ValueError(parsed)
 builds=db.execute('select count(*),min(n),max(n) from (select identity,variant,count(*) n from build_level group by identity,variant)').fetchone()
 assert tuple(builds)==(16,20,20)
 report={'documents_with_original':matched,'current_axis_rows_compared_to_original_file':gradeRows,'five_axis_examples':sample,'additional_format_controls':['bold graded cells','list grade and reason','continued reason on next line'],'build_variants':16,'levels_per_variant':20}
 (folder/'review-index-controls.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8')
 return report
