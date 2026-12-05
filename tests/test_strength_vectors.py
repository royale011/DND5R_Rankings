import tempfile
import unittest
from pathlib import Path

from strength import baseline,basis
from strength.changes import Scenario
from strength.contracts import GROUP_WEIGHTS,Term
from strength.edits import load_variant,save_variant,separate_day_mix
from strength.policy import Policy
from strength.release import hydrate,publish
from strength.scoring import Replayed,Scores
from strength.storage import new_database


class VectorContractTests(unittest.TestCase):
    def test_probability_and_scoring_weights_have_different_constraints(self):
        p=Policy.from_dict({'groups':{'days':.9,'damage':.2},'tiers':{'T4':{'terms':{'day.15':0}}}})
        self.assertEqual(p.weights(4,(('day.15','days',.1),)),(0,))
        self.assertAlmostEqual(p.weights(1,(('day.0','days',.1),))[0],.18)
        with self.assertRaises(ValueError):Policy.from_dict({'teams':{'mixed':1,'bard':1}})
        with self.assertRaises(ValueError):Term('ac','derived',18,1.)
        with self.assertRaises(ValueError):Term('damage.common','damage',float('nan'),.1)

    def test_independent_day_frequency_does_not_request_dice(self):
        from strength.counterfactual import plan
        s=Scenario.from_dict({'policy':{'groups':{'days':.6}},'scenes':[{'op':'mix','id':'adventure-days',
                 'parameters':{'shares':{'T4':[2,1,1,1,1]}}}]})
        case=separate_day_mix(s)
        self.assertAlmostEqual(case.policy.tier_terms[4]['day.15'],.2)
        self.assertEqual(plan(Path('unused'),s)['new_dice'],0)
        with self.assertRaises(ValueError):Scenario.from_dict({'resources':[{'op':'add','id':'new'}]})

    def test_subject_preview_does_not_occupy_global_intervention_cache(self):
        from strength.runtime import cached_variant
        s=Scenario.from_dict({'resources':[{'op':'ban','id':'test/spell'}]})
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);full=cached_variant(root,s,'edition')
            two=cached_variant(root,s,'edition',['A','B'])
            self.assertEqual(two,cached_variant(root,s,'edition',['B','A','A']))
            self.assertNotEqual(two,full)
            self.assertNotEqual(two,cached_variant(root,s,'edition',['A']))
            full.parent.mkdir(parents=True);full.touch()
            self.assertEqual(full,cached_variant(root,s,'edition',['A']))

    def _fixture(self,p):
        with new_database(p/'baseline.sqlite3',baseline.SCHEMA) as db:
            db.execute('INSERT INTO subject VALUES(1,?,?,?,?,?,?,?,?,?,?)',('demo','demo','Demo','Demo','示例','TEST','same','测试','base',5))
            for t,levels in ((1,4),(2,1)):
                db.execute('INSERT INTO tier VALUES(?,?,?,?)',(1,t,levels,'standard'))
                db.execute('INSERT INTO calibration VALUES(?,?,?,?)',(t,0,0,1))
                for env in ('standard','setting'):
                    db.execute('INSERT INTO witness VALUES(?,?,?,?,?,?,?)',(1,t,env,0,0,65,0))
        def records(_,lv,env,team,shelf):
            # The local setting leads over the career while standard wins at level five.
            x=(4 if lv<=4 else 0) if env=='setting' else (1 if lv<=4 else 7)
            return [dict(term_id=g,group=g,raw_seat_pp=x+int(team=='bard'),default_weight=w) for g,w in GROUP_WEIGHTS.items()]
        basis.build(p,providers=records)

    def test_whole_career_and_joint_replacement(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);self._fixture(p);m=Scores(p);base=m.evaluate()
            self.assertEqual(set(base),{('demo',1),('demo',2)})
            self.assertEqual(base['demo',2].primary.environment,'setting')
            self.assertLess(base['demo',2].primary.net_pp,base['demo',2].alternate.net_pp)
            edit=Replayed({('demo',1,'setting','mixed','control'):(Term('control','control',0,.18),)})
            weights=Policy.from_dict({'groups':{'days':.25},'terms':{'control':.4}})
            old,new=m.evaluate(weights),m.evaluate(weights,edit)
            self.assertAlmostEqual(old['demo',1].primary.net_pp-new['demo',1].primary.net_pp,.5*.4*4/4)
            self.assertEqual(base,m.evaluate())
            case=Scenario.from_dict({'resources':[{'op':'ban','id':'demo/reaction'}]})
            v=p/'change.sqlite3';save_variant(v,'edition-1',case,edit,{'unresolved':[]})
            saved,_=load_variant(v,'edition-1',case);self.assertEqual(saved,edit)
            with self.assertRaises(ValueError):load_variant(v,'edition-2',case)

    def test_environment_choice_uses_continuous_value_when_display_values_tie(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);self._fixture(folder);matrix=Scores(folder)
            replacement=Replayed()
            for lv in range(1,6):
                for env,value in (('standard',2.00001),('setting',2.00002)):
                    for team in ('mixed','bard'):
                        for name,weight in GROUP_WEIGHTS.items():
                            replacement.terms['demo',lv,env,team,name]=(Term(name,name,value,weight),)
            stage=matrix.evaluate(replayed=replacement)['demo',1]
            self.assertEqual(stage.primary.displayed_score,stage.alternate.displayed_score)
            self.assertGreater(stage.primary.continuous,stage.alternate.continuous)
            self.assertEqual(stage.primary.environment,'setting')

    def test_pack_restore_and_corruption(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);stage=root/'stage';stage.mkdir();(stage/'basis.json').write_bytes(b'{"score":1}\n')
            release=root/'release';publish(stage,'test-v1',root=release,verification={'complete':True},names=['basis.json'])
            loc=hydrate(release,['basis.json']);self.assertEqual((loc/'basis.json').read_bytes(),(stage/'basis.json').read_bytes())
            (loc/'basis.json').write_bytes(b'bad')
            hydrate(release,['basis.json'],deep=True)
            obj=next((release/'objects').rglob('*.zlib'));obj.write_bytes(b'broken');(loc/'basis.json').unlink()
            with self.assertRaises((ValueError,__import__('zlib').error)):hydrate(release,['basis.json'])
            with self.assertRaises(ValueError):publish(stage,'../bad',root=release,verification={'complete':True})

    def test_concurrent_restore_accepts_only_the_expected_open_file(self):
        import hashlib,zlib
        from unittest.mock import patch
        from strength.release import _object_path,_restore
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);dest=root/'index.sqlite3';raw=b'good';key=hashlib.sha256(raw).hexdigest()
            obj=_object_path(root,key);obj.parent.mkdir(parents=True);obj.write_bytes(zlib.compress(raw))
            expected={'objects':[key],'bytes':len(raw),'sha256':key}
            dest.write_bytes(raw)
            with patch('strength.release.os.replace',side_effect=PermissionError):
                _restore(root,dest,expected)
                dest.write_bytes(b'fake')
                with self.assertRaises(PermissionError):_restore(root,dest,expected)

    def test_official_percentile_keeps_ties_and_outer_distances(self):
        from strength.percentiles import Reference,TierReference,class_weights
        classes={'a':'one','b':'one','c':'two'}
        values={'a':4.,'b':8.,'c':4.}
        official=Reference.make(values,class_weights(classes))
        full=Reference.make(values,dict.fromkeys(values,1))
        ref=TierReference(official,full)
        self.assertEqual(ref.position(4.),(37.5,100/3,0.))
        self.assertEqual(ref.position(2.),(0.,0.,-2.))
        self.assertEqual(ref.position(10.),(100.,100.,2.))
        self.assertEqual(ref.position(7.)[:2],(75.,200/3))

    def test_domain_evidence_is_portable_even_when_it_is_a_compressed_csv(self):
        import hashlib,json
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);stage=root/'stage';stage.mkdir();raw=b'signed physical evidence'
            (stage/'observations.csv.gz').write_bytes(raw)
            record={'files':{},'evidence_files':{'observations.csv.gz':hashlib.sha256(raw).hexdigest()}}
            (stage/'function-manifest.json').write_text(json.dumps(record),encoding='utf8')
            dpr_files={'damage-13-base-fixed.csv.gz':b'paid cards',
                       'damage-13-base-personal.csv.gz':b'personal damage','damage-personal-changes.csv.gz':b'changes'}
            for name,body in dpr_files.items():(stage/name).write_bytes(body)
            products={n:{'sha256':hashlib.sha256(v).hexdigest()} for n,v in dpr_files.items() if n.startswith('damage-13')}
            (stage/'damage-13-base-ready.json').write_text(json.dumps({'products':products}),encoding='utf8')
            damage={'complete':True,'source_manifest':{'control_files':{}},
                    'personal_changes_sha256':hashlib.sha256(dpr_files['damage-personal-changes.csv.gz']).hexdigest()}
            (stage/'damage-manifest.json').write_text(json.dumps(damage),encoding='utf8')
            release=root/'published';publish(stage,'v',root=release,verification={'complete':True})
            port=hydrate(release,['*'])
            for name,body in dpr_files.items():self.assertEqual((port/name).read_bytes(),body)
            self.assertEqual((port/'observations.csv.gz').read_bytes(),raw)
            (stage/'observations.csv.gz').write_bytes(raw+b'changed')
            with self.assertRaises(ValueError):publish(stage,'v2',root=release,verification={'complete':True})

    def test_numeric_label_is_derived_only_for_display(self):
        from strength.editorial import overall
        from tools.ranking_scale import parse_overall_review_text
        text='# 示例\n\n<!-- strength_edition: fixture -->\n\n'+overall([(1,'A（42.000）','同场对照。')],'fixture')+'\n'
        self.assertEqual(parse_overall_review_text(text).rows[0].rank,'A')
        with self.assertRaises(ValueError):parse_overall_review_text(text.replace('A（42.000）','S（42.000）'))

    def test_formal_percentile_table_preserves_source_position_and_bounds(self):
        from strength.editorial import scored_overall
        from tools.ranking_scale import parse_overall_review_text
        text='<!-- strength_edition: fixture -->\n\n'+scored_overall([(1,55.,55.,'具体的阶段理由。')],'fixture')
        published=parse_overall_review_text(text)
        self.assertEqual((published.rows[0].score,published.rows[0].percentile),(55.,100.))
        self.assertIn('高于上沿',published.rows[0].boundary)
        self.assertEqual(parse_overall_review_text(text.replace('-->\n## 综合评分','-->\n\n## 综合评分')),published)
        for bad in (text.replace('P100.0','P101.0',1),text.replace('高于上沿','低于下沿'),
                    text.replace('-->\n## 综合评分','-->\n另一份正文\n## 综合评分'),
                    text.replace('official-subclasses-equal-class-2026-12-05-linear-v3','unknown')):
            with self.assertRaises(ValueError):parse_overall_review_text(bad)

    def test_private_menu_follows_the_published_source_and_its_level_gates(self):
        import json,zlib
        from strength.private_choices import SCHEMA,choices
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            with new_database(folder/'revised-choices.sqlite3',SCHEMA) as db:
                db.execute("INSERT INTO origin VALUES(1,'fixture','source')")
                db.execute('INSERT INTO card VALUES(?,?,?,?)',(1,'fixed','Demo',zlib.compress(b'{"ac":16}')))
                db.execute("INSERT INTO operand VALUES(1,'armor_class','AC',16)")
                db.execute("INSERT INTO menu VALUES('HB/demo',1,0,0,0,1,1,1)")
                db.execute("INSERT INTO alternative VALUES('HB/demo',1,0,0,0,1)")
                for lv in (1,3):
                    db.execute('INSERT INTO feature_rule VALUES(?,?,?,?,?,?,?,?)',('demo',f'rule-{lv}',lv,'gate','{}','{}',1,lv))
                    db.execute('INSERT INTO feature_rule VALUES(?,?,?,?,?,?,?,?)',
                               ('demo',f'option-{lv}',lv,'alternative','{"optional":true}','{}',1,lv+4))
            (folder/'private-current.json').write_text(json.dumps({'choices':'revised-choices.sqlite3'}),'utf8')
            row=choices(folder,'HB/demo',1,0,0)[0]
            self.assertEqual(row['alternatives'][0]['profile']['ac'],16)
            self.assertEqual([f['name'] for f in row['feature_rules']],['rule-1'])
            self.assertEqual([f['name'] for f in row['optional_feature_rules']],['option-1'])


if __name__=='__main__':unittest.main()
