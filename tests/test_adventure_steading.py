"""Cold source installation plus executable same-Actor local chain."""
import json,os,subprocess,tempfile,unittest
from pathlib import Path
from strength.adventure import steading_edition,steading_sources

class NativeSteading(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work=tempfile.TemporaryDirectory(prefix='steading-cold-',dir='/tmp')
        cls.edition=steading_edition.build(cls.work.name)
    @classmethod
    def tearDownClass(cls):cls.work.cleanup()
    def run_node(self,mode):
        env={**os.environ,'UV_THREADPOOL_SIZE':'1','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1'}
        result=subprocess.run(['node','--v8-pool-size=1','--max-old-space-size=8192',str(Path(__file__).with_name('adventure_steading.mjs')),str(self.edition),mode],capture_output=True,text=True,env=env,timeout=600)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        return json.loads(result.stdout.splitlines()[-1])
    def test_01_cold_source_and_actual_initial_actions(self):self.run_node('quick')
    def test_02_complete_local_chain_and_same_instance_receipt(self):self.run_node('complete')
    def test_03_unreviewed_source_object_is_rejected(self):
        key=next(iter(steading_sources.RECORDS));old=steading_sources.RECORDS[key]
        try:
            steading_sources.RECORDS[key]=(old[0],old[1],'0'*64)
            with self.assertRaisesRegex(ValueError,'unreviewed Steading source'):steading_sources.sources()
        finally:steading_sources.RECORDS[key]=old

if __name__=='__main__':unittest.main()
