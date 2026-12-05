import json
from pathlib import Path
import shutil
import subprocess
import unittest

from strength.build_careers import load
from strength.bands import band,label
from strength.repeatability import reviews as pairs
from strength.formal_measures import minimum_folder
from strength.percentiles import approved
from strength.policy import Policy
from strength.scoring import Scores
from strength.weight_preview import ASSETS, compact, dataset, sync


class WeightPreviewTests(unittest.TestCase):
    def test_download_uses_current_signed_coefficients_and_current_page(self):
        self.assertGreater(sync(check=True)['stages'],0)

    @unittest.skipUnless(shutil.which('node'), 'Node.js is needed for the browser / Python comparison')
    def test_all_displayed_scores_and_reference_ties_follow_python(self):
        from strength.contracts import GROUP_WEIGHTS
        folder=minimum_folder();model=dataset(folder);ref=approved()[1]
        cases=[([50,10,22,18],50),([0,100,0,0],100),([100,0,0,0],0),
               ([0,0,0,100],75),([8,7,46,39],61),([27,25,24,24],35)]
        js="""const E=require(process.argv[1]), fs=require('fs'), [d,cs]=JSON.parse(fs.readFileSync(0,'utf8'));
          const out=cs.map(([w,p])=>E.project(d,w.map(x=>x/100),p/100).map(x=>[x.env,
            x.rows.map((r,t)=>[r.val,r.net,r.p,E.shown(r,d.scales[t]),E.fixed(r.p,1),r.band,E.grade(d,t,r.val,d.subjects.find(s=>s[0]===x.id)[8][t]),E.compareBatches(d,t,d.subjects.find(s=>s[0]===x.id)[8][t])])]));
          process.stdout.write(JSON.stringify(out));"""
        data=json.loads(subprocess.run(['node','-e',js,str(ASSETS/'engine.js')],input=compact([model,cases]),
                                       capture_output=True,check=True).stdout)
        banks=(Scores(folder),load(folder)[0])
        paired=pairs(folder)
        for (weights,team),values in zip(cases,data,strict=True):
            policy=Policy.from_dict({'groups':dict(zip(GROUP_WEIGHTS,[v/100 for v in weights],strict=True)),
                                     'teams':{'mixed':team/100,'bard':(100-team)/100}})
            results={k:r for b in banks for k,r in b.evaluate(policy).items()}
            for s,(env,rows) in zip(model['subjects'],values,strict=True):
                for t,(v,net,p,display,ptext,grade,marked,review) in enumerate(rows,1):
                    e=results[s[0],t].primary
                    self.assertEqual(grade,band(t,e.continuous))
                    if weights==cases[0][0] and team==50:
                        pair=paired[s[0],t]
                        self.assertEqual(marked,label(t,e.continuous,pair))
                        self.assertEqual(review["category"],pair.category)
                        self.assertEqual(tuple(review["fixed"]),pair.fixed)
                        self.assertEqual(tuple(review["relative"]),pair.relative)
                        self.assertEqual(tuple(review["positions"]),pair.positions)
                    self.assertEqual(env,int(e.environment=='setting'),(s[0],t,weights,team))
                    self.assertAlmostEqual(v,e.continuous,places=12)
                    self.assertAlmostEqual(net,e.net_pp,places=12)
                    pp=ref[t].position(e.continuous)[0]
                    self.assertEqual((p,display,ptext),(pp,f'{e.displayed_score:.3f}',f'{pp:.1f}'),(s[0],t,weights,team))

    @unittest.skipUnless(shutil.which('node'), 'Node.js is needed to check slider redistribution')
    def test_slider_preserves_selected_whole_percent_and_total(self):
        js="""const E=require(process.argv[1]), a=[50,10,22,18];
        for(const initial of [a,[100,0,0,0],[0,0,0,100],[0,3,97,0]]){
          for(let i=0;i<4;i++) for(let n=0;n<=100;n++) {
            const r=E.shares(initial,i,n,a);
            if (r[i]!==n||r.reduce((a,b)=>a+b)!==100||r.some(v=>!Number.isInteger(v)||v<0||v>100))process.exit(1);
          }
        }"""
        subprocess.run(['node','-e',js,str(ASSETS/'engine.js')],check=True)
