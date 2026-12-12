import hashlib
import json
import tempfile
from pathlib import Path
import unittest

from strength.adventure.validation import encode,runner_fingerprint,summarize,validate_plan,run


class FrozenValidationTests(unittest.TestCase):
    def plan(self,root):
        module=b"""export const run=({changed,seed})=>({changed,seed});
export const summarizeRun=row=>({status:'complete',measurement:{
  scorable:true,unit:'delivery',scope:'fixture',ranking_eligible:false,value:Number(!row.changed)}});
"""
        entry='adventure/live_pilot.mjs'
        manifest=encode({entry:hashlib.sha256(module).hexdigest()})
        address=hashlib.sha256(manifest).hexdigest();folder=Path(root)/address;folder.mkdir()
        (folder/'adventure').mkdir()
        (folder/entry).write_bytes(module);(folder/'manifest.json').write_bytes(manifest)
        return {'schema':1,'purpose':'regression-scope','ranking_eligible':False,'private_scope':False,
                'bundle':str(folder),'bundle_sha256':address,'entry':entry,'runner_sha256':runner_fingerprint(),
                'world_defaults':{'changed':False},'policy':{'controller':'search'},'trials':2,'first_seed':0,
                'cases':[{'id':'ordinary','stage':'development','sourceRef':'authored:test','world':{}},
                         {'id':'changed','stage':'confirmation','sourceRef':'authored:test','world':{'changed':True}}]}

    def test_new_seeds_and_case_names_cannot_disguise_identical_conditions(self):
        with tempfile.TemporaryDirectory() as root:
            p=self.plan(root);validate_plan(p)
            p['cases'][1]['world']={'changed':False}
            with self.assertRaisesRegex(ValueError,'repeated conditions'):validate_plan(p)

    def test_changed_source_or_runner_invalidates_the_confirmation_candidate(self):
        with tempfile.TemporaryDirectory() as root:
            p=self.plan(root);p['runner_sha256']='0'*64
            with self.assertRaisesRegex(ValueError,'runner'):validate_plan(p)
            p['runner_sha256']=runner_fingerprint()
            (Path(p['bundle'])/p['entry']).write_text('changed')
            with self.assertRaisesRegex(ValueError,'changed bundle'):validate_plan(p)

    def test_ignored_keys_and_diagnostic_forks_cannot_claim_a_new_world(self):
        with tempfile.TemporaryDirectory() as root:
            p=self.plan(root)
            for key in ('label','seed','controller','boundary','checkDC'):
                p['world_defaults'][key]=False
                with self.assertRaises(ValueError):validate_plan(p)
                del p['world_defaults'][key]
            p['policy']['seed']=7
            with self.assertRaises(ValueError):validate_plan(p)
            del p['policy']['seed']
            (Path(p['bundle'])/'extra.mjs').write_bytes(b'')
            with self.assertRaisesRegex(ValueError,'unlisted'):validate_plan(p)

    def test_confirmation_rechecks_each_frozen_trial_before_launch(self):
        with tempfile.TemporaryDirectory() as root:
            p=self.plan(root)
            dev,confirm=Path(root)/'development',Path(root)/'confirmation'
            first=run(p,dev,'development')
            self.assertEqual(first['cases']['ordinary']['mean'],1)
            path=dev/'report.json'
            for name in ('000001.input.json','000000.summary.json','000001.raw.json'):
                file=dev/name
                before=file.read_bytes()
                file.write_bytes(b'{}')
                with self.assertRaises(ValueError):run(p,confirm,'confirmation',path)
                self.assertFalse(confirm.exists())
                file.write_bytes(before)
            changed=json.loads(path.read_bytes())
            changed['cases']['ordinary']['mean']=0
            path.write_bytes(encode(changed))
            with self.assertRaisesRegex(ValueError,'aggregate'):run(p,confirm,'confirmation',path)
            self.assertFalse(confirm.exists())
            path.write_bytes(encode(first))
            last=run(p,confirm,'confirmation',path)
            self.assertEqual(last['cases']['changed']['mean'],0)
            self.assertEqual(last['development_sha256'],hashlib.sha256(path.read_bytes()).hexdigest())

    def test_execution_gaps_are_not_zero_and_high_values_do_not_trigger_penalties(self):
        row={'status':'complete','measurement':{'scorable':True,'value':1,'unit':'delivered','scope':'fixture'}}
        high=summarize([row,row]);self.assertEqual(high['mean'],1);self.assertTrue(high['high_value_trigger'])
        missing=summarize([row,{'status':'execution-error'}]);self.assertIsNone(missing['mean']);self.assertFalse(missing['complete'])
        self.assertEqual(missing['valid_trials'],1)


if __name__=='__main__':unittest.main()
