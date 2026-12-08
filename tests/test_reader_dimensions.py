import json
import math
from pathlib import Path
import shutil
import subprocess
import unittest

from strength.reader_dimensions import DEFAULTS, dimension, metadata, regroup, sections
from strength.weight_items import Subitems, slot, windows
from strength.weight_preview import ASSETS, compact, dataset
from strength.formal_measures import minimum_folder
from strength.scoring import Scores


class ReaderDimensionsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = minimum_folder()
        cls.bank = Scores(cls.folder)
        cls.items = Subitems(cls.bank)
        cls.model = dataset(cls.folder)

    def test_all_129_weights_keep_their_exact_original_coordinate(self):
        slots = {pair: d for d, group in enumerate(sections()) for _, pairs in group for pair in pairs}
        sites = windows()
        for layout in self.bank.layouts.values():
            tier = next(int(k.split('.')[1]) // 5 + 1 for k, g, w in layout if g == 'days')
            self.assertEqual(len(layout), 129)
            grouped = [[], [], []]
            for term, old, weight in layout:
                kind, i = slot(tier, term, sites)
                self.assertEqual(kind, old)
                d = dimension(term)
                self.assertEqual(d, slots[(self.bank.group_pos[old], i)])
                grouped[d].append(weight)
            for actual, expected in zip(map(math.fsum, grouped), DEFAULTS):
                self.assertAlmostEqual(actual, expected, places=13)

    def test_grouping_preserves_signed_contributions(self):
        values={'day.0':12.,'damage.common.close_burst.N':-2.,'field.0.a':3.,
                'control.6.0':-4.,'civil.0':1.25,'field.16.b':.75}
        self.assertEqual(regroup(values),(12.,1.,-2.))
        with self.assertRaises(ValueError):
            dimension('unclassified.1')

    @unittest.skipUnless(shutil.which('node'), 'Node.js needed for browser equivalence')
    def test_default_and_existing_presets_keep_every_score_and_band(self):
        js=r"""const E=require(process.argv[1]),fs=require('fs'),assert=require('assert/strict');
        const m=JSON.parse(fs.readFileSync(0,'utf8'));
        const compare=(a,b)=>{
          assert.equal(a.length,b.length);
          a.forEach((r,i)=>{assert.equal(r.id,b[i].id);assert.equal(r.env,b[i].env);
            r.rows.forEach((x,t)=>{const y=b[i].rows[t];
              for(const k of ['val','net']){assert.ok(Math.abs(x[k]-y[k])<1e-9,k);assert.equal(x[k].toFixed(3),y[k].toFixed(3));}
              for(const k of ['p','band'])assert.equal(x[k],y[k]);
              assert.ok(Math.abs(E.sum(y.readerParts)-y.net)<1e-8);
            });});};
        const original=E.legacyPreferences(m,m.dimensions.defaults,null);
        assert.deepEqual(original.weights,m.defaults);assert.equal(original.fine,null);
        const oldDefault=E.project(m,m.defaults,.5),newDefault=E.dimensionProject(m,m.dimensions.defaults,.5);
        compare(oldDefault,newDefault);
        oldDefault.forEach((r,i)=>r.rows.forEach((x,t)=>{for(const k of ['val','net'])assert.equal(x[k],newDefault[i].rows[t][k]);}));
        for(const name of ['damage','single','combat'])for(const t of [0,1,2,3]){
          const old=E.preset(m,name,t),modern=E.dimensionPreset(m,name,t);
          compare(E.project(m,old.weights.map(x=>x/100),.61,old.fine),
            E.dimensionProject(m,modern.weights.map(x=>x/100),.61,modern.fine));
        }
        const kept=E.combatOnly(m,1,[50,10,22,18],null),modern=E.dimensionCombatOnly(m,1,[50,30,20],null);
        compare(E.project(m,kept.weights.map(x=>x/100),.5,kept.fine),
          E.dimensionProject(m,modern.weights.map(x=>x/100),.5,modern.fine));
        const state=E.dimensionPreset(m,'noncombat',1);
        const results=E.dimensionProject(m,state.weights.map(x=>x/100),.5,state.fine);
        for(const r of results)for(const row of r.rows){assert.equal(row.readerParts[0],0);assert.equal(row.readerParts[1],0);}
        const changed=E.dimensionDefaults(m,1);
        changed[1]=E.adjust(changed[1],0,.7,m.dimensions.items[1][1].defaults);
        const fine=E.dimensionAllTiers(m,changed),w=[.23,.57,.2],old=E.legacyPreferences(m,w,fine);
        compare(E.project(m,old.weights,.75,old.fine),E.dimensionProject(m,w,.75,fine));
        for(const d of [0,1,2]){const w=E.dimensionShares([50,30,20],d,100,[50,30,20]);assert.equal(E.sum(w),100);assert.equal(w[d],100);}
        """
        subprocess.run(['node','-e',js,str(ASSETS/'engine.js')],input=compact(self.model),capture_output=True,check=True)


if __name__=='__main__':
    unittest.main()
