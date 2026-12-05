"""Regenerate the privately owned reviews from their separate measurements and authored sections."""
from __future__ import annotations

from collections import defaultdict
from contextlib import closing
from pathlib import Path
import hashlib
import json
import os
import runpy
import sqlite3

from .editorial import Section,assemble,managed,overall,split_document
from .private_archive import TRIAL
from .report import GROUP_LABELS,table
from .storage import PRIVATE,ROOT,atomic_bytes,checksum,new_database,read_only,write_json


SCHEMA='''
CREATE TABLE document(subject TEXT PRIMARY KEY,path TEXT NOT NULL UNIQUE,title TEXT NOT NULL,preamble TEXT NOT NULL,original_sha256 TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE section(subject TEXT NOT NULL REFERENCES document,ordinal INTEGER NOT NULL,title TEXT NOT NULL,body TEXT NOT NULL,
    PRIMARY KEY(subject,ordinal)) WITHOUT ROWID;
CREATE TABLE rule_source(subject TEXT PRIMARY KEY REFERENCES document,path TEXT NOT NULL,sha256 TEXT NOT NULL,qualification_note TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE feature(subject TEXT NOT NULL REFERENCES document,level INTEGER NOT NULL,line INTEGER NOT NULL,title TEXT NOT NULL,
    PRIMARY KEY(subject,level,line,title)) WITHOUT ROWID;
CREATE TABLE spell_grant(subject TEXT NOT NULL REFERENCES document,level INTEGER NOT NULL,spell TEXT NOT NULL,
    PRIMARY KEY(subject,level,spell)) WITHOUT ROWID;
'''


def private_path(path):
    resolved=Path(path).resolve();home=(ROOT/'homebrews').resolve()
    if not resolved.is_relative_to(home):raise ValueError('Private review output belongs inside homebrews')
    return resolved


def presentation_key(text):
    """Compare real text, labels, link targets, table cells and verbatim source across Markdown formatters."""
    import re
    from urllib.parse import unquote
    result=[];fence=None
    for line in text.replace('\r\n','\n').splitlines():
        m=re.match(r'^(`{3,}|~{3,})([^\n]*)$',line)
        if fence is not None:
            if m and m[1][0]==fence[0] and len(m[1])>=len(fence) and not m[2].strip():
                result.append(('close',));fence=None
            else:result.append(('verbatim',line))
            continue
        if m:fence=m[1];result.append(('open',m[2].strip()));continue
        if not line.strip():continue
        line=re.sub(r'\]\((?:<([^>]+)>|([^() ]+))\)',lambda v:']('+unquote(v[1] or v[2])+')',line)
        if line.startswith('|') and line.rstrip().endswith('|'):
            cells=[x.strip() for x in line.strip().strip('|').split('|')]
            # Some editors escape a leading minus in an otherwise purely numeric
            # table cell. The rendered numeral and its sign are unchanged.
            cells=[x[1:] if re.fullmatch(r'\\-\d+(?:\.\d+)?',x) else x for x in cells]
            if all(re.fullmatch(r':?-{3,}:?',x) for x in cells):cells=[(':' if x.startswith(':') else '')+'---'+(':' if x.endswith(':') else '') for x in cells]
            result.append(('table',tuple(cells)))
        else:result.append(('line',line.rstrip()))
    if fence is not None:raise ValueError('Unclosed archived source fence')
    return result


def capture(folder):
    target=private_path(folder)/'editorial.sqlite3'
    if target.exists():return target
    home=ROOT/'homebrews';raw=runpy.run_path(str(TRIAL/'catalogue.py'));catalogue=raw['CAT']
    sources=json.loads((TRIAL/'source-lock.json').read_text('utf8'))['sources']
    with new_database(target,SCHEMA) as db,closing(read_only(folder/'private.sqlite3')) as measured:
        for row in measured.execute('SELECT * FROM subject ORDER BY key'):
            k=row['key'];profile=catalogue[k];name=row['label'];path=home/'Rankings'/row['class_name']/(name+'.md')
            if not path.is_file() and profile['group']=='历史':
                pieces=name.split(' · ',1)
                if len(pieces)==2:path=path.with_name(pieces[0]+'（'+pieces[1]+'）.md')
            if not path.is_file():raise FileNotFoundError(path)
            source=private_path(home/profile['file'])
            if checksum(source)!=sources[k]:raise ValueError(('private rule text changed; replay this subject',k))
            text=path.read_text('utf-8-sig')
            if '<!-- strength_edition:' in text:raise ValueError(('A previous authored-section archive is required',k))
            title,intro,sections=split_document(text)
            db.execute('INSERT INTO document VALUES(?,?,?,?,?)',(k,path.relative_to(home/'Rankings').as_posix(),title,intro,checksum(path)))
            db.executemany('INSERT INTO section VALUES(?,?,?,?)',((k,i,s.title,s.body) for i,s in enumerate(sections)))
            db.execute('INSERT INTO rule_source VALUES(?,?,?,?)',(k,source.relative_to(home).as_posix(),sources[k],profile['note']))
            db.executemany('INSERT INTO feature VALUES(?,?,?,?)',((k,lv,line,title) for lv,line,title in profile['features']))
            db.executemany('INSERT OR IGNORE INTO spell_grant VALUES(?,?,?)',((k,lv,s) for lv,spells in profile['spells'] for s in spells.split('|')))
    return target


def render_archived(folder=PRIVATE,*,output=None,mode='current'):
    home=ROOT/'homebrews';dest=private_path(output or home/'Rankings');folder=private_path(folder)
    from .changes import Scenario
    from .private_edition import selected
    from .private_scenarios import numeric
    from .report import grades
    _,_,active=selected(folder)
    if active!='private-vectors-v1':
        raise ValueError('此详细稿的分项与评语归档属于 private-vectors-v1。当前发布的数值表使用 private scores。')
    from .editorial import scored_overall
    books=capture(folder);bands=grades(mode);epoch='private-vectors-v1'
    current={(r['key'],r['tier']):r for r in numeric(folder,Scenario.from_dict({}),original=True)}
    prior_file=folder/'rendered-files.json'
    previous=json.loads(prior_file.read_text('utf8')) if prior_file.is_file() else {}
    receipts={};prepared=[]
    from tools.ranking_scale import parse_overall_review_text
    with closing(read_only(books)) as ed,closing(read_only(folder/'private.sqlite3')) as values:
        for doc in ed.execute('SELECT * FROM document ORDER BY subject'):
            k=doc['subject'];path=private_path(dest/doc['path']);write_live=dest.resolve()==(home/'Rankings').resolve()
            if write_live and path.is_file() and checksum(path) not in {doc['original_sha256'],previous.get(doc['path'])}:
                raise ValueError(('private review has been edited since capture',doc['path']))
            sections=[Section(r['title'],r['body']) for r in ed.execute('SELECT * FROM section WHERE subject=? ORDER BY ordinal',(k,))]
            source=ed.execute('SELECT * FROM rule_source WHERE subject=?',(k,)).fetchone()
            if checksum(home/source['path'])!=source['sha256']:raise ValueError(('private input needs targeted replay',k))
            link=os.path.relpath(home/source['path'],path.parent).replace('\\','/')
            features=[f"{r['level']} 级{r['title']}" for r in ed.execute('SELECT * FROM feature WHERE subject=? ORDER BY level,line',(k,))]
            intro=['## 数值依据','',source['qualification_note']+' [现用原文](<'+link+'>)']
            if features:intro+=['','本次按以下取得等级开卡。'+'、'.join(features)+'。']
            observations=defaultdict(dict)
            sql='''SELECT o.tier,o.context_json,m.name,v.value FROM observation o JOIN value v ON v.observation=o.id
                   JOIN metric m ON m.id=v.metric WHERE o.subject=? AND o.source='aspects.csv' AND m.name='查档实值' ORDER BY o.id'''
            for r in values.execute(sql,(k,)):
                ctx=json.loads(r['context_json']);observations[ctx['类型'],ctx['分项']][r['tier']]=r['value']
            aspects=['## 分项评分','']
            for typ,heading in (('DPR','各阶段的有效削血比例'),('功能','各阶段相对替补的缺口补足分')):
                aspects+=['### '+heading,'',*table(('分项','T1','T2','T3','T4'),
                    ((n,*(f'{ds[t]:.2f}'+('%' if typ=='DPR' else '') if t in ds else '无待补缺口' for t in range(1,5)))
                     for (kind,n),ds in observations.items() if kind==typ)),'']
            rows=[];details=[]
            for r in values.execute('SELECT * FROM stage WHERE subject=? ORDER BY tier',(k,)):
                t=r['tier'];modules=list(values.execute('SELECT * FROM module_value WHERE subject=? AND tier=?',(k,t)))
                parts={v['task_group']:(v['mixed_seat_pp']+v['bard_seat_pp'])*.5*v['default_weight'] for v in modules}
                lead=max(parts,key=parts.get);delta=.5*(r['mixed_pp']+r['bard_pp']-r['base_mixed_pp']-r['base_bard_pp'])
                reason=f"两队席位净增分别为 {r['mixed_pp']:.3f} 和 {r['bard_pp']:.3f} pp，较同阶本职平均 {delta:+.3f} pp。{GROUP_LABELS[lead]}贡献 {parts[lead]:+.3f} pp。"
                score=current[k,t]['score']
                rows.append((t,score,current[k,t]['continuous'],reason))
                details.append((f'T{t}',*(f'{parts[g]:+.3f}' for g in GROUP_LABELS)))
            expl=['## 分项理由','','两种队伍各占一半。每栏为该组任务计入总评的席位净增百分点。','',*table(('阶段',*GROUP_LABELS.values()),details)]
            generated=['\n'.join(intro),'\n'.join(aspects),'\n'.join(expl),scored_overall(rows,epoch)]
            text=assemble(doc['title'],doc['preamble'],sections,epoch,generated)
            if bands:parse_overall_review_text(text,path)
            old_design={s.title:s.body for s in sections if '设计' in s.title}
            new_design={s.title:s.body for s in split_document(text)[2] if '设计' in s.title}
            if new_design!=old_design:raise ValueError(('private design commentary changed',k))
            data=text.encode('utf8');prepared.append((path,data));receipts[doc['path']]=hashlib.sha256(data).hexdigest()
    for path,data in prepared:atomic_bytes(path,data)
    if dest.resolve()==(home/'Rankings').resolve():write_json(prior_file,receipts)
    return {'reviews':len(receipts),'output':str(dest),'numeric_edition':epoch}


def render(folder=PRIVATE,*,output=None,mode='current'):
    """Read the authored private release and the selected numerical edition together."""
    from .private_edition import selected
    from .changes import Scenario
    from .private_scenarios import numeric
    from .editorial import scored_overall
    from .private_repeatability import reviews as private_pairs
    from tools.update_readme_toc import add_or_update_toc
    from tools.ranking_scale import parse_overall_review_text
    from math import isclose
    import re
    home=ROOT/'homebrews';folder=private_path(folder);dest=private_path(output or home/'Rankings')
    _,_,epoch=selected(folder)
    pointer=folder/'formal-private.json'
    if not pointer.is_file():
        if epoch=='private-vectors-v1':return render_archived(folder,output=output,mode=mode)
        raise FileNotFoundError('The currently selected private edition needs an authored review packet.')
    cfg=json.loads(pointer.read_bytes());datafile=private_path(folder/cfg['packet'])
    if checksum(datafile)!=cfg['sha256']:raise ValueError('Private review packet checksum')
    packet=json.loads(datafile.read_bytes())
    if packet['edition']!=epoch:raise ValueError('Reviews and numerical data belong to different editions.')
    active={(r['key'],r['tier']):r for r in numeric(folder,Scenario.from_dict({}))}
    paired=private_pairs(folder)
    docs=packet['documents']
    if {k for k,doc in docs.items() if doc['mode']=='scored'}!={k for k,t in active}:
        raise ValueError('Missing or extraneous scored manuscripts.')
    live=dest.resolve()==(home/'Rankings').resolve()
    recfile=folder/'formal-review-hashes.json';prev=json.loads(recfile.read_bytes()) if recfile.is_file() else {}
    pending={};receipts={}
    for k,r in docs.items():
        src=private_path(home/r['source']);p=private_path(dest/r['path'])
        if not p.is_relative_to(dest) or p in pending:raise ValueError('Duplicate or invalid review path.')
        if checksum(src)!=r['source_sha256']:raise ValueError(('Source changed; verify text and affected experiments',k))
        current=p.read_bytes() if live and p.exists() else None
        text=r['body'];scored=r['mode']=='scored'
        if scored:
            stages=r['stages'];rows=[]
            for t,stage in enumerate(stages,1):
                z=active[k,t]
                if not all(isclose(z[v],stage[v],rel_tol=0,abs_tol=1e-11) for v in ('score','continuous')):
                    raise ValueError(('Mismatched private score source',k,t))
                rows.append((t,z['score'],z['continuous'],stage['reason']))
            if len(rows)!=4 or text.count('@@OVERALL@@')!=1:raise ValueError(('Malformed private scored review',k))
            checks={t:pair for (key,t),pair in paired.items() if key==k}
            # Replace a previous generated A/B table only when every signed
            # number and grade is preserved by the new comparison section.
            if len(checks)==4:
                from .bands import band
                old_table="\n".join(["| 阶段 | 第一批 | 第二批 | 合并档位 |","|---|---:|---:|---|",*[
                    f"| T{t} | {checks[t].scores[0]:.3f} | {checks[t].scores[1]:.3f} | {band(t,continuous)} |"
                    for t,_,continuous,_ in rows]])
                if text.count(old_table)==1 and "### 两批观测" in text:
                    text=text.replace(old_table+"\n\n","",1)
            text=text.replace('@@OVERALL@@',scored_overall(rows,epoch,pairs=checks))
            if f'<!-- strength_edition: {epoch} -->' not in text:raise ValueError(('Missing numerical edition',k))
        elif '@@OVERALL@@' in text:raise ValueError('Design-only material may not have a new numeric summary.')
        payload=add_or_update_toc(text).rstrip().encode('utf8')+b'\n'
        if r['mode']=='preserve':
            sentinel=b'@@HISTORICAL_TABLES@@'
            b=private_path(datafile.parent/r['preserve']).read_bytes()
            if hashlib.sha256(b).hexdigest()!=r['preserve_sha256'] or payload.count(sentinel)!=1:raise ValueError('Missing original tables')
            # Introduce the genuine historical headings before creating the final TOC, then
            # replace the entire archive block by its original bytes (including CRLF).
            repl=b.decode('utf8').replace('\r\n','\n').strip()
            text=add_or_update_toc(text.replace(sentinel.decode(),repl)).rstrip()+'\n'
            old=repl.encode('utf8')
            if text.encode('utf8').count(old)!=1:raise ValueError('Historical table block was reformatted')
            payload=text.encode('utf8').replace(old,b.rstrip(b'\r\n'))
            if any(part not in payload for part in re.findall(rb'(?m)^\|[^\r\n]*(?:\r?\n\|[^\r\n]*)+',b)):
                raise ValueError('Historical table byte mismatch')
        if current is not None and current!=payload:
            old=current.decode('utf-8-sig')
            if presentation_key(old)==presentation_key(payload.decode('utf8')):
                if r['mode']=='preserve' and not all(part in current for part in re.findall(rb'(?m)^\|[^\r\n]*(?:\r?\n\|[^\r\n]*)+',b)):
                    raise ValueError('A formatting change touched a protected historical table.')
                # Any purely presentational edit is user-owned. In particular
                # preserve formatter line breaks and the file's read-only flag.
                payload=current
            elif hashlib.sha256(current).hexdigest() not in (r['before'],prev.get(r['path'])):
                raise ValueError(('Review content changed since the last verified edition',r['path']))
        if scored:parse_overall_review_text(payload.decode('utf8'),p)
        pending[p]=payload;receipts[r['path']]=hashlib.sha256(payload).hexdigest()
    if any(private_path(dest/rel) in pending for rel in packet.get('untouched',{})):
        raise ValueError('A review outside the declared scope would be overwritten.')
    for p,data in pending.items():
        if not p.exists() or p.read_bytes()!=data:atomic_bytes(p,data)
    if live:write_json(recfile,receipts)
    return {'reviews':len(pending),'numeric_reviews':len(active)//4,'output':str(dest),'numeric_edition':epoch}
