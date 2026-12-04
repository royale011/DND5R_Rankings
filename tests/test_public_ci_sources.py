from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from strength.reviews.ci_sources import cited_modules, fetch_tree
from strength.reviews.source_links import Upstream


def git(root,*args):
    cmd=['git','-C',str(root),'-c','user.name=CI test','-c','user.email=ci@example.invalid',*args]
    return subprocess.check_output(cmd,stderr=subprocess.STDOUT).decode('utf8').strip()


class CITreesTests(unittest.TestCase):
    def test_select_measured_intro_and_independent_authored_references(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            modules={n:Upstream(n,'examples/'+n,'1'*40) for n in ['a','b','c','unused']}
            url='https://github.com/examples/c/blob/'+modules['c'].commit+'/old%20rules.md'
            (root/'review.md').write_text('Independent citation [here]('+url+').',encoding='utf8')
            links=SimpleNamespace(root=root,modules=modules)
            selected=cited_modules(links,{'x':{'sources':['b/guide.md']}},{'x':'review.md'},{'x':'a/rule.json'})
            self.assertEqual([s.path for s in selected],['a','b','c'])

    def test_tree_filter_can_verify_the_path_without_downloading_its_blob(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp); source=root/'source';fresh=root/'fresh'
            source.mkdir();fresh.mkdir()
            git(source,'init','--quiet')
            git(source,'config','uploadpack.allowFilter','true')
            (source/'rule.txt').write_bytes(b'rule'*2048)
            git(source,'add','rule.txt');git(source,'commit','-qm','printed rules')
            sha=git(source,'rev-parse','HEAD');blob=git(source,'rev-parse','HEAD:rule.txt')
            s=Upstream('rules','examples/rules',sha)
            self.assertEqual(fetch_tree(fresh,s,remote=source.as_uri()),'tree only')
            dest=fresh/'rules'
            self.assertEqual(git(dest,'ls-tree','--name-only',sha),'rule.txt')
            self.assertIn('?'+blob,git(dest,'rev-list','--objects','--missing=print',sha).splitlines())
            self.assertFalse((dest/'rule.txt').exists())
            self.assertEqual(fetch_tree(fresh,s),'existing')
            git(source,'config','uploadpack.allowFilter','false')
            with self.assertRaisesRegex(ValueError,'no blobs downloaded'):
                fetch_tree(fresh,Upstream('unfiltered','examples/rules',sha),remote=source.as_uri())
            self.assertFalse(list((fresh/'unfiltered/.git/objects/pack').glob('*.pack')))
            occupied=fresh/'occupied';occupied.mkdir();(occupied/'x').write_bytes(b'keep')
            with self.assertRaisesRegex(ValueError,'populated directory'):
                fetch_tree(fresh,Upstream('occupied','examples/rules',sha),remote=source.as_uri())
            self.assertEqual([f.name for f in occupied.iterdir()],['x'])


if __name__=='__main__':
    unittest.main()
