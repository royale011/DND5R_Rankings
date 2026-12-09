import hashlib
import tempfile
from pathlib import Path
import unittest

from strength.adventure.validation import encode,runner_fingerprint,summarize,validate_plan


class FrozenValidationTests(unittest.TestCase):
    def plan(self,root):
        module=b'export const run=()=>null;\n'
        manifest=encode({'entry.mjs':hashlib.sha256(module).hexdigest()})
        address=hashlib.sha256(manifest).hexdigest();folder=Path(root)/address;folder.mkdir()
        (folder/'entry.mjs').write_bytes(module);(folder/'manifest.json').write_bytes(manifest)
        return {'schema':1,'purpose':'regression-scope','ranking_eligible':False,'private_scope':False,
                'bundle':str(folder),'bundle_sha256':address,'entry':'entry.mjs','runner_sha256':runner_fingerprint(),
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
            (Path(p['bundle'])/'entry.mjs').write_text('changed')
            with self.assertRaisesRegex(ValueError,'changed bundle'):validate_plan(p)

    def test_execution_gaps_are_not_zero_and_high_values_do_not_trigger_penalties(self):
        row={'status':'complete','measurement':{'scorable':True,'value':1,'unit':'delivered','scope':'fixture'}}
        high=summarize([row,row]);self.assertEqual(high['mean'],1);self.assertTrue(high['high_value_trigger'])
        missing=summarize([row,{'status':'execution-error'}]);self.assertIsNone(missing['mean']);self.assertFalse(missing['complete'])
        self.assertEqual(missing['valid_trials'],1)


if __name__=='__main__':unittest.main()
