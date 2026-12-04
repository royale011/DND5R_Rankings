import hashlib
import json
from contextlib import closing
from pathlib import Path
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
import unittest
from urllib.parse import quote

from strength.reviews.source_links import CURRENT, PublicationLinks, github_repo


def git(root,*args):
    return subprocess.check_output(['git','-C',str(root),'-c','user.email=tests@example.invalid',
                                    '-c','user.name=Fixture','-c','core.autocrlf=false',
                                    *args],stderr=subprocess.STDOUT).decode('utf8').strip()


class PublicSourceLinksTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=TemporaryDirectory();cls.root=Path(cls.tmp.name)
        cls.sub=cls.root/'reader';cls.sub.mkdir()
        cls.name='data/引用 A(二)#%.json'
        cls.page='Rankings/本职/评测.md'
        git(cls.sub,'init','-q')
        (cls.sub/'data').mkdir()
        (cls.sub/cls.name).write_text('{}',encoding='utf8')
        git(cls.sub,'add','--','data')
        git(cls.sub,'commit','-qm','measured first printing')
        cls.pin=git(cls.sub,'rev-parse','HEAD')
        # A later working revision changes the name. Only the measured tree has the cited path.
        git(cls.sub,'mv',cls.name,'data/new.json')
        git(cls.sub,'commit','-qm','later printing')
        cls.later=git(cls.sub,'rev-parse','HEAD')
        (cls.sub/'data/untracked.json').write_text('{}',encoding='utf8')
        git(cls.root,'init','-q')
        (cls.root/'.gitmodules').write_text('[submodule "source"]\n path = reader\n url = git@github.com:Owner/Rules.git\n',encoding='utf8')
        git(cls.root,'add','.gitmodules')
        git(cls.root,'update-index','--add','--cacheinfo',f'160000,{cls.later},reader')
        git(cls.root,'commit','-qm','parent keeps a newer gitlink')
        cls.folder=cls.root/'output';cls.folder.mkdir()
        with closing(sqlite3.connect(cls.folder/'resource-index.sqlite3')) as c:
            c.executescript('CREATE TABLE career(identity,object_id);CREATE TABLE resource(id,file);')
            c.execute('INSERT INTO career VALUES("Person",1)')
            c.execute('INSERT INTO resource VALUES(1,?)',('reader/'+cls.name,))
            c.commit()
        manifest=json.dumps({'sources':{'reader':cls.pin}}).encode()
        (cls.folder/'resource-manifest.json').write_bytes(manifest)
        (cls.folder/'release.json').write_text(json.dumps({'version':'release-A','files':{
            'resource-manifest.json':{'sha256':hashlib.sha256(manifest).hexdigest()}}}),encoding='utf8')
        scores=cls.root/'data/strength/score-tables/release-A/分项';scores.mkdir(parents=True)
        (scores/'六项DPR.csv').write_text('example',encoding='utf8')
        cls.links=PublicationLinks.from_release(cls.folder,cls.root)
        cls.rel='../../reader/'+quote(cls.name,safe='/')
        cls.url='https://github.com/Owner/Rules/blob/'+cls.pin+'/'+quote(cls.name,safe='/')

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_encoded_member_checked_at_the_measured_commit_not_the_working_revision(self):
        src=f'[原始资料](<{self.rel}?plain=1#L2-L5> "本地原文")'
        expected=f'[原始资料](<{self.url}?plain=1#L2-L5> "本地原文")'
        self.assertEqual(self.links.render(self.page,src),expected)
        self.assertEqual(self.links.render(self.page,expected),expected)
        self.assertEqual(self.links.render(self.page,'[r]: '+self.rel), '[r]: '+self.url)
        self.assertEqual(self.links.render(self.page,'<a href="'+self.rel+'">原本</a>'),
                         '<a href="'+self.url+'">原本</a>')
        for name in ['../../reader/data/new.json','../../reader/data/untracked.json']:
            with self.subTest(name=name),self.assertRaisesRegex(ValueError,'absent at the locked'):
                self.links.render(self.page,'[doc]('+name+')')

    def test_explicit_refs_and_examples_outside_the_link_remain_literal(self):
        for href in ('../../README.md#读数','../../data/strength/percentiles/fixed.json','https://example.org/external?q=reader',
                     '../reader-other/file','../../data/strength/score-tables/prior/全部阶段与环境.csv#old'):
            text='[记录]('+href+')'
            self.assertEqual(self.links.render(self.page,text),text)
        sample=f'`[离线示意]({self.rel})`\n\n```markdown\n[a]({self.rel})\n```\n'
        self.assertEqual(self.links.render(self.page,sample),sample)
        note='[规则]('+self.rel+')'
        self.assertEqual(self.links.render(self.page,sample+note),sample+'[规则]('+self.url+')')

    def test_current_view_is_explicit_and_frozen_history_survives(self):
        live=CURRENT+'分项/六项DPR.csv'
        old='data/strength/score-tables/old/分项/六项DPR.csv'
        fixed='data/strength/percentiles/reference.json'
        refs=[live+'#本表',old,fixed]
        self.assertEqual(self.links.sources(refs),[
            'data/strength/score-tables/release-A/分项/六项DPR.csv#本表',old,fixed])
        with self.assertRaisesRegex(ValueError,'no score table'):
            self.links.sources([CURRENT+'分项/缺表.csv'])
        with self.assertRaisesRegex(ValueError,'invalid current'):
            self.links.sources([CURRENT+'../../private.csv'])
        curr='../../data/strength/score-tables/release-A/'+quote('分项/六项DPR.csv',safe='/')+'#'+quote('本表')
        text=(f'印本按 QQ 识别。[原始资料]({self.url})\n\n'
              f'本篇核对的资料见 [强度]({curr}) · [当时的对照](../../{old}) · [P](../../{fixed})。')
        actual=self.links.verify(self.page,text,'Person',refs)
        self.assertEqual(actual['current_score_table_links'],1)
        self.assertEqual(actual['pinned_source_links'],1)
        for bad in (text.replace('release-A','old'),text.replace(quote('本表'),'wrong-fragment'),
                    text.replace(self.pin,self.later),text.replace(self.url,self.rel)):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                self.links.verify(self.page,bad,'Person',refs)

    def test_remote_forms_and_source_integrity(self):
        for remote in ('git@github.com:Owner/Rules.git','https://github.com/Owner/Rules/',
                       'ssh://git@github.com/Owner/Rules.git'):
            self.assertEqual(github_repo(remote),'Owner/Rules')
        for remote in ('https://github.com/Owner/..','https://elsewhere/Owner/Rules',
                       'https://github.com/Owner/Rules?ref=next'):
            with self.assertRaises(ValueError):github_repo(remote)
        index=self.folder/'resource-manifest.json';original=index.read_bytes()
        try:
            index.write_bytes(original+b' ')
            with self.assertRaisesRegex(ValueError,'pins differ'):
                PublicationLinks.from_release(self.folder,self.root)
        finally:index.write_bytes(original)


if __name__=='__main__':
    unittest.main()
