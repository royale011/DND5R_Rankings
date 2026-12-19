import json
from copy import deepcopy
from pathlib import Path
import subprocess
import tempfile
import unittest
from strength.adventure import inputs,source_access,party_edition,rmi_source,rmi_edition
from strength.adventure.live_pilot import ROOT,tree

def choices():
    early=['Alchemy Jug|XDMG','Cap of Water Breathing|XDMG','Goggles of Night|XDMG','Wand of Secrets|XDMG']
    return dict(levels=[dict(level=l,learn=early if l==2 else ['Wand of Magic Missiles|XDMG'] if l==6 else [],replace=[]) for l in range(1,7)],initialItems=[])

class Rmi(unittest.TestCase):
    def test_source_history_and_legacy_derived_benefits(self):
        p=inputs.produce('Artificer',6);a=source_access.build('Artificer',6);pick=rmi_edition.PICKS[0]
        old=party_edition.join(pick,p,a);new,_=rmi_source.derive(pick,old,choices())
        self.assertEqual(set(old['profile']['gear']),{'jug','soft','stones'})
        self.assertEqual(new['profile']['gear'],[])
        for k,v in old['profile'].items():
            if k!='gear':self.assertEqual(new['profile'][k],v,k)
        self.assertEqual(new['rmi']['capacity'],3);self.assertEqual(len(new['rmi']['knownPlans']),5)
        self.assertNotIn('Magic Missile',new['profile']['known'])
        bad=choices();bad['levels'][1]['learn'][0]='Wand of Magic Missiles|XDMG'
        with self.assertRaisesRegex(ValueError,'plan unavailable'):rmi_source.derive(pick,old,bad)
        bad=choices();bad['levels'][5]['learn'].append('Wand of Web|XDMG')
        with self.assertRaisesRegex(ValueError,'gain'):rmi_source.derive(pick,old,bad)
        bad=choices();bad['initialItems']=None
        with self.assertRaisesRegex(ValueError,'explicit'):rmi_source.derive(pick,old,bad)
        forged=deepcopy(old);forged['profile']['hp']+=100
        with self.assertRaisesRegex(ValueError,'original joined'):rmi_source.derive(pick,forged,choices())
    def test_real_cold_actor_inventory_rest_and_item_use(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=rmi_edition.build(tmp,choices());before=tree(out)
            packet=json.loads((out/'packet.json').read_bytes());sel=packet['selections'][rmi_edition.PICKS[0]]
            self.assertEqual(sel['profile']['gear'],[])
            self.assertFalse(any(g['resource']=='Magic Missile' and g['acquisition']=='acquired' for g in sel['access']['planner']['grants']))
            subprocess.run(['node','tests/adventure_rmi.mjs',str(out)],cwd=ROOT,check=True,timeout=120)
            self.assertEqual(tree(out),before)

if __name__=='__main__':unittest.main()
