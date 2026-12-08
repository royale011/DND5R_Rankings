from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import hashlib
import json
import sqlite3
import gzip
from contextlib import closing
import unittest
from unittest.mock import patch

from strength.boards import Boards,EXPANDED,MAIN
from strength.reviews.board_checks import _tables


class PublishedBoardNavigationTests(unittest.TestCase):
    def setUp(self):
        b=self.boards=Boards.__new__(Boards)
        b.all_results={};b.docs={};b.named={};b.stages={};b.pairs={('regular-a',2):(43.95,44.05)};b.ranges={('regular-a',2):'43.950–44.050'}
        # Fifth and sixth really tie. An expired title sorts first at its only tier.
        for key,points,source,cap in (
            ('regular-a',44,'official',4),('regular-b',43,'official',4),
            ('regular-c',42,'official',4),('regular-d',41,'official',4),
            ('tie-a',40,'official',4),('tie-b',40,'official',4),
            ('half',50,'official',1),('guest',38,'egw',4),('ua',39,'ua',4),
            ('build',68,'build',4)):
            kind='build' if source=='build' else 'subclass'
            who=SimpleNamespace(key=key,kind=kind,identity_key=key,shelf='same',class_name='Test',category='EGW对照' if source=='egw' else source)
            authority='wotc_official' if source=='official' else 'wotc_ua' if source=='ua' else 'partnered_publication'
            b.all_results[key]=who;b.docs[key]={'authority':authority}
            directory='构筑' if kind=='build' else '测试'
            b.named[key]=Path(f'Rankings/{directory}/{key}.md')
            for t in range(1,cap+1):
                end=SimpleNamespace(continuous=points,net_pp=4,displayed_score=points)
                b.stages[key,t]=SimpleNamespace(tier=t,subject=who,primary=end)
        b.reason=lambda r:r.subject.key+' choice'
        self.patcher=patch('strength.formal_measures.percent_position',lambda t,end,**kw:f'{end.continuous} · P50.0')
        self.patcher.start();self.addCleanup(self.patcher.stop)

    def test_stage_lists_are_pure_and_preserve_the_shared_guest_and_cap(self):
        b=self.boards;first,expanded=b.subclass_groups()
        self.assertEqual(set(first)&set(expanded),{'guest'})
        self.assertEqual(set(first)|set(expanded),set(b.all_results)-{'build'})
        with self.assertRaises(ValueError):b.partition(['build'])
        with TemporaryDirectory() as work:
            p=Path(work)/'Tier-2.md';p.write_text(b.stage_page('edition',2),'utf8')
            sections=_tables(p)
            self.assertEqual(set(sections),{('官方子职',2),('扩展子职',2)})
            self.assertTrue(all(len(r)==6 for r in sections['官方子职',2]))
            self.assertNotIn('43.950–44.050',p.read_text('utf8'))
            self.assertNotIn('（临界',p.read_text('utf8'))
            self.assertEqual([r[-1] for r in sections['扩展子职',2]],['ua choice','guest choice'])
            self.assertEqual([r[-1] for r in sections['官方子职',2]],
                             [s+' choice' for s in ('regular-a','regular-b','regular-c','regular-d','tie-a','tie-b','guest')])

    def test_preview_keeps_entire_highest_occupied_band_and_old_tier_anchors(self):
        # The new overview links the published subclasses back to their actual
        # parent review; include that parent in this otherwise synthetic roster.
        self.boards.all_results['Test']=SimpleNamespace(kind='base',class_name='Test',key='Test',zh='测试',en='Test')
        self.boards.named['Test']=Path('Rankings/测试/README.md')
        with TemporaryDirectory() as work:
            p=Path(work)/'README.md';text=self.boards.root('edition',repository=p.parent);p.write_text(text,'utf8')
            sections=_tables(p)
            for title,keys in zip((MAIN,EXPANDED),self.boards.subclass_groups(),strict=True):
                for t in range(1,5):
                    ordered=self.boards.ordered(keys,t)
                    mark=self.boards.grade(ordered[0])
                    self.assertEqual(len(sections[title,t]),sum(self.boards.grade(r)==mark for r in ordered))
                    self.assertTrue(all(c[1]==mark for c in sections[title,t]))
            self.assertEqual(len(sections[MAIN,2]),7)
            self.assertIn('Tier-2.md#official-d',text)
            self.assertIn('Tier-2.md#expanded-d',text)
            self.assertNotIn('[build]',text.partition('\n## '+MAIN+'\n')[2])
            for anchor in ('#tier-11-4','#tier-417-20','#tier-11-4-1','#tier-417-20-1'):
                self.assertIn(']('+anchor+')',text)

    def test_build_source_binds_to_the_verified_manuscript(self):
        with TemporaryDirectory() as work:
            root=Path(work);store=root/'data/strength/inputs/build-manuscripts';store.mkdir(parents=True)
            from strength.build_careers import ROSTER,first_multiclass
            self.boards.folder=root
            for name,zh in [('Fighter','战士'),('Ranger','游侠')]:
                self.boards.all_results[name]=SimpleNamespace(kind='base',zh=zh)
            db=sqlite3.connect(root/ROSTER)
            try:
                db.executescript('CREATE TABLE subject(id,level_limit);CREATE TABLE build_variant(subject,identity,variant);'
                                 'CREATE TABLE progression(subject,level,added_class,class_levels);')
                db.execute('INSERT INTO subject VALUES(1,2)');db.execute('INSERT INTO build_variant VALUES(1,?,?)',('build','default'))
                db.executemany('INSERT INTO progression VALUES(1,?,?,?)',
                               [(1,'Fighter','{"Fighter":1}'),(2,'Ranger','{"Fighter":1,"Ranger":1}')])
                db.commit()
            finally:db.close()
            self.assertEqual(first_multiclass(root),{'build':{'default':('Fighter',(2,'Ranger'))}})
            raw=b'The original progression';sha=hashlib.sha256(raw).hexdigest();file=store/(sha+'.md')
            file.write_bytes(raw);(store/'sources.json').write_text(json.dumps({'build':{'file':file.name,'sha256':sha}}),'utf8')
            text=self.boards.build_hub('edition',repository=root)
            self.assertIn('](../../data/strength/inputs/build-manuscripts/'+file.name+')',text)
            self.assertIn('原稿主线从战士起步，2 级兼游侠',text)
            self.assertEqual(text.count('build choice'),4)
            self.assertNotIn('regular-a',text)
            file.write_bytes(b'changed')
            with self.assertRaises(ValueError):self.boards.build_hub('edition',repository=root)

    def test_archer_five_early_levels_use_the_original_fighter_card(self):
        from strength.build_careers import ROSTER,first_multiclass
        from strength.release import hydrate
        from strength.reviews.original import source_path
        from strength.storage import checksum,read_only
        name='build:战士 ／ 游侠：远程武器专家'
        folder=hydrate(patterns=(ROSTER,'function-builds.sqlite3'))
        self.assertEqual(first_multiclass(folder)[name],{'default':('Fighter',(6,'Ranger'))})
        original=checksum(source_path(name))
        with closing(read_only(folder/'function-builds.sqlite3')) as db:
            rows=list(db.execute('SELECT l.level,l.description,l.source_card,b.source_card FROM loadout l '
                                 'JOIN build b USING(identity,variant,level) WHERE l.identity=? AND l.variant=? '
                                 'AND l.level<=6 ORDER BY l.level',(name,'default')))
        self.assertEqual([row[0] for row in rows],list(range(1,7)))
        for lv,blob,loadout_card,execution_card in rows:
            state=json.loads(gzip.decompress(blob))
            self.assertEqual(loadout_card,execution_card)
            self.assertEqual((state['source_card'],state['source_sha256']),(execution_card,original))
            self.assertEqual(state['class_progression'],{'Fighter':lv} if lv<=5 else {'Fighter':5,'Ranger':1})
            self.assertEqual(state['stats']['str'],13 if lv<4 else 14)
            self.assertEqual((state['stats']['dex'],state['stats']['con'],state['paid_character']['ac']),(17,14,15))
