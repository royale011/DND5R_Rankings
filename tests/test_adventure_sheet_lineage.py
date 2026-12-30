"""End-to-end observer tests. Run discovery in a source-only process."""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

from strength.adventure import inputs, sheet_lineage as sl, source_access
from strength.resources import cold_cards

ROOT = Path(__file__).resolve().parents[1]
NOTES = ROOT/'docs/work-notes/published-coverage'
EXPERT, MAGE = ('base:'+name+' Sidekick/TCE' for name in ('Expert', 'Spellcaster'))


def production_cases(test):
    with inputs.full_vocabulary() as modules:
        public = sl.AccessSources()
        for identity, level in [(EXPERT, 4), (MAGE, 4)]:
            witness = sl.Witnesses(identity, modules)
            args = (identity, level, 0, 0)
            baseline = cold_cards.options(*args)
            observed = witness.produce(cold_cards.options, *args)
            test.assertEqual(observed, baseline)
            # This adapter needs no scenario deck. Pass the exact option and
            # its real family/alternative indices across the project boundary.
            packet = dict(identity=identity, level=level, variant='same')
            for i, (_, opts) in enumerate(observed):
                for j, p in enumerate(opts):
                    a = witness.audit(p)
                    test.assertEqual(a['status'], 'bound', a['reason'])
                    sheet = witness.find(p)
                    test.assertEqual(a['shared'], sheet)
                    test.assertEqual(a['profileSha256'], source_access.stamp(p))
                    for path in a['paths']:
                        steps = path['steps']
                        test.assertEqual([s['stage'] for s in steps], ['raw','fix','annotate','normalize'])
                        test.assertEqual(steps[0]['after'], steps[1]['before'])
                        test.assertEqual(steps[-1]['after'], a['packedSha256'])
                        test.assertEqual(path['packedSha256'], a['packedSha256'])
                        test.assertEqual(sl.sha(sl._freeze(p).encode()),a['packedSha256'])
                        test.assertEqual(steps[1]['copied'], identity == EXPERT)
                        test.assertEqual(steps[2]['changed'], sorted(sl.ANNOTATIONS))
                    access = source_access.project(packet, p, i, j, modules, public, witness)
                    test.assertEqual(access['sheetWitness']['sha256'], source_access.stamp(sheet))
                    test.assertEqual(access['selectedBuild']['selected'], sorted(sheet['chosen']))
                    test.assertEqual(access['occupancy']['confirmedVacancies'], 0)
                    test.assertEqual(bool(sheet['chosen']), identity == MAGE)
                    test.assertEqual(sheet['cantrips'], p['publication']['cantrip'])
                    test.assertEqual(sheet['mode'], p['mode'])
                    test.assertIsNone(witness.find({**p,'hitDieCount':True}))
                    sheet['cantrips'].append('unsealed')
                    test.assertNotIn('unsealed', witness.find(p)['cantrips'])
        # Real generated recon vs mixed cards, paid Bard option and
        # deduplicated investment flag. No manual creation of a cold row.
        key = 'Bard/College of Adventurers/GrimHollowPG24'
        wi = sl.Witnesses(key,modules)
        options = wi.produce(cold_cards.options,key,4,0,0)
        swaps = []
        for i, (_, opts) in enumerate(options):
            for j, p in enumerate(opts):
                receipt = wi.audit(p)
                if receipt['status'] == 'bound' and any(q.get('replacement') for q in receipt['paths']):
                    swaps.append((p,receipt))
                    projected = source_access.project(dict(identity=key,level=4,variant='same'),p,i,j,modules,public,wi)
                    test.assertIn(sl.BARBS, projected['learnedSlots'])
                    test.assertNotIn(p['barbsPayment']['payer'], projected['learnedSlots'])
        test.assertTrue(swaps, 'expected an actual reconciled learned-spell payment')


class Lineage(unittest.TestCase):
    def test_scale_key_order_is_not_an_acquisition_edit(self):
        actual={'publication':{'scales':{6:2,14:3}}}
        snapshot=json.loads(sl._freeze(actual))
        self.assertEqual(sl.changed(snapshot,actual),[])
        actual['publication']['scales'][6]=1
        self.assertEqual(sl.changed(snapshot,actual),['publication'])
        self.assertEqual(sl.changed({'known':[1]}, {'known':[True]}),['known'])
        self.assertEqual(sl.changed({'known':['a','b']}, {'known':['b','a']}),['known'])

    def test_sealed_options_and_real_projection(self):
        # Isolate the legacy module names.
        child = subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),'worker'],
            cwd=ROOT, env={**os.environ,'PYTHONPATH':str(ROOT),'DND5R_SOURCE_ONLY_ROSTER':'1'},
            capture_output=True, text=True, timeout=115)
        self.assertEqual(child.returncode, 0, child.stderr[-4500:])

    def test_checked_permanent_and_learned_swap(self):
        sys.path.insert(0, str(NOTES))
        try:
            from barbs_profiles import normalize_profile
        finally:
            sys.path.pop(0)
        for cls, payer in [('Bard','Dissonant Whispers'),('Wizard','Feather Fall')]:
            sheet = {key:[] for key in sl.COLUMNS}
            sheet['chosen'] = [payer,'Shield']
            if cls == 'Wizard': sheet['book'] = [payer,'Shield']
            raw = dict(cls=cls,known=[payer,'Shield',sl.BARBS],releasable=[payer,'Shield'],
                       publication={'innateKnown':[payer,'Shield']}, prepCapacity=2,
                       shortBook=list(sheet['book']),longBook=list(sheet['book']),flex=list(sheet['book']))
            old = deepcopy(raw)
            final = normalize_profile(raw)
            result, rec = sl.normalize(raw,final,sheet,'on',lambda *ns:list(ns))
            self.assertEqual(result['chosen'], sorted(['Shield',sl.BARBS]))
            self.assertEqual(result['book'], result['chosen'] if cls == 'Wizard' else [])
            self.assertEqual(rec['barbsSource'], final['barbsSource'])
            self.assertEqual((rec['removed'],rec['acquired']), (payer,sl.BARBS))
            self.assertEqual(raw, old)
            for bad in [{**final,'prepCapacity':True}, {**final,'barbsSource':{}},
                        {**final,'known':raw['known']}, {**final,'mastery':[sl.BARBS]}]:
                with self.assertRaises(sl.Gap): sl.normalize(raw,bad,sheet,'on',None)
            if cls == 'Wizard':
                with self.assertRaises(sl.Gap): sl.normalize(raw,final,{**sheet,'book':['Shield']},'on',None)

    def test_dedup_never_selects_a_favourite_ancestor(self):
        # Unit-level pack collision. Keep correlated histories on the paths;
        # do not infer both investments, feats or branch grants on one card.
        wi = sl.Witnesses.__new__(sl.Witnesses)
        row = {'level':16}; key = sl._freeze(row)
        def link(invest, variant, feat):
            sheet = dict(chosen=['Shield'], invest=invest,branch='blue')
            path = dict(steps=[dict(after='same')],original={'chosen':['Shield']},
                        history=dict(invest=invest,variant=variant,featAt=feat,branch='blue'))
            return dict(sheet=sheet,path=path,reason='')
        a, b = link(False,'侦察·塑能4',4), link(True,'侦察·塑能8',8)
        def seal(): wi.sealed = {key:[sl._freeze(x) for x in (a,b)]}
        seal()
        self.assertEqual(wi.find(row)['investAlternatives'], [False,True])
        self.assertIsNone(wi.find(row)['invest'])
        self.assertEqual(wi.audit(row)['variations']['featAt'],[4,8])
        self.assertNotIn('featAt',wi.find(row))
        b['path']['history']['branch'] = 'red';seal()
        self.assertIsNone(wi.find(row))
        b['path']['history']['branch'] = 'blue';b['sheet']['chosen']=[];seal()
        self.assertIsNone(wi.find(row))
        b['sheet']['chosen']=['Shield'];b['reason']='missing input';seal()
        self.assertIsNone(wi.find(row))
        self.assertIsNone(wi.find({'level':16,'extra':0}))

    def test_reject_mutated_parent_and_noncosmetic_residual(self):
        row = {'publication':{'source':'TCE'},'known':['Shield']}
        trail = sl.Trail()
        trail.record('raw',{},row)
        with self.assertRaises(sl.Gap): trail.check(deepcopy(row), ('raw',))
        copy = deepcopy(row); row['known'].clear()
        with self.assertRaises(sl.Gap): trail.check(row, ('raw',))
        self.assertEqual(json.loads(trail.snapshot),copy)
        with self.assertRaises(sl.Gap): sl.residual(copy,{**row,'publication':{'residual':True}})
        with self.assertRaises(sl.Gap): sl.annotation({'flag':1},{'flag':True,**dict.fromkeys(sl.ANNOTATIONS)})


if __name__ == '__main__' and sys.argv[1:] == ['worker']:
    production_cases(unittest.TestCase())
