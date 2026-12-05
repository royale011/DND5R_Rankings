import json
from pathlib import Path
import shutil
import subprocess
import unittest

from strength.build_careers import load
from strength.bands import band_at,label
from strength.repeatability import reviews as pairs
from strength.formal_measures import minimum_folder
from strength.policy import Policy
from strength.scoring import Scores
from strength.weight_preview import position_score, projected_reference, ASSETS, compact, dataset, sync


class WeightPreviewTests(unittest.TestCase):
    def test_download_uses_current_signed_coefficients_and_current_page(self):
        self.assertGreater(sync(check=True)['stages'],0)

    @unittest.skipUnless(shutil.which('node'), 'Node.js is needed for the browser / Python comparison')
    def test_all_displayed_scores_and_reference_ties_follow_python(self):
        from strength.contracts import GROUP_WEIGHTS
        folder=minimum_folder();model=dataset(folder)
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
            visible={s[0] for s in model['subjects']}
            public={k:r for k,r in results.items() if k[0] in visible}
            refs={t:projected_reference(public,t,standard=(weights,team)==cases[0]) for t in range(1,5)}
            for s,(env,rows) in zip(model['subjects'],values,strict=True):
                for t,(v,net,p,display,ptext,grade,marked,review) in enumerate(rows,1):
                    e=results[s[0],t].primary
                    scale,ex=refs[t]
                    x=position_score(e.continuous,standard=(weights,team)==cases[0])
                    pp=scale.percentile(x)
                    self.assertEqual(grade,band_at(t,x,pp,ex=ex))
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
                    self.assertEqual((p,display,ptext),(pp,f'{e.displayed_score:.3f}',f'{pp:.1f}'),(s[0],t,weights,team))

    @unittest.skipUnless(shutil.which('node'), 'Offline JavaScript')
    def test_dynamic_boundaries_ties_clipping_and_custom_example(self):
        model=dataset(minimum_folder())
        js="""const E=require(process.argv[1]), d=JSON.parse(require('fs').readFileSync(0,'utf8'));
        const assert=require('node:assert/strict');
        const norm=a=>a.map(x=>x/E.sum(a));
        const fine=d.items.map(()=>[null,null,null,null]);
        fine[0][1]=norm([20.13,19.5,30.2,30.18,0,0]);
        fine[0][2]=norm([4,4,4,2,1,1,2,2,1,1,1,1,0,0,0,0,0]);
        fine[0][3]=norm([2,1,2,1,1,1,0,0,0,0,0,0,0,0,0,0,0]);
        const y=E.project(d,[0,.5,.25,.25],.5,fine);
        const official=d.cohort.map(([i])=>y[i].rows[0]);
        assert.equal(official.length,143);
        assert.ok(official.every(r=>r.p>0&&r.p<=100));
        assert.equal(official.filter(r=>r.p===100).length,1);
        const best=official.sort((a,b)=>b.val-a.val)[0];
        function verify(scale,t,ex,xs) {
          const ranges=E.intervals(d,t,scale,ex);
          assert.equal(ranges.length,12);
          const inside=(x,r)=>!r.empty&&(x>r.start.x||(x===r.start.x&&r.start.included))&&
                                          (x<r.end.x||(x===r.end.x&&r.end.included));
          for(const x of xs.filter(x=>x>=0&&x<=70)){
            const matches=ranges.filter(r=>inside(x,r)).map(r=>r.name);
            assert.deepEqual(matches,[E.band(d,t,x,E.percentile(scale,x),ex)]);
          }
        }
        for(const result of [y,E.project(d,d.defaults,.5),E.project(d,[0,1,0,0],1)]){
          result.references.forEach(({scale,ex,counts,standard},t)=>{
            assert.equal(Object.values(counts).reduce((a,b)=>a+b,0),143);
            if(standard)assert.deepEqual(E.distribution(d,result,t),d.official[t]);
            verify(scale,t,ex,[0,70,ex,...scale[0].flatMap(x=>[x-1e-9,x,x+1e-9]),...result.flatMap(r=>r.rows[t]?[r.rows[t].positionScore]:[])]);
          });
        }
        for(const score of [0,45,70])verify([[score],[0,1]],0,71,[0,score,score-.1,score+.1,70]);
        verify([[15,55],[0,1,99]],0,45,[0,15,16,44,45,55,70]);
        const changed=E.project(d,d.defaults,.5,fine);
        assert.ok(!changed.references[0].standard);
        const reset=E.project(d,d.defaults,.5);
        assert.ok(reset.references.every(r=>r.standard));
        console.log(JSON.stringify([best.val,best.p,best.band,y.references[0].ex,official.filter(r=>r.band==='EX').length]));"""
        result=json.loads(subprocess.run(['node','-e',js,str(ASSETS/'engine.js')],input=compact(model),
                                         capture_output=True,check=True).stdout)
        if model["release"] in ("v2.41.4-strength-602518e4ec911ddb","v2.41.4-strength-1d3c266b34a63cca"):
            self.assertEqual([round(result[0],3),round(result[1],1),*result[2:]],[52.166,100,"S+",53.5,0])

    @unittest.skipUnless(shutil.which('node'), 'Offline JavaScript')
    def test_shared_slots_and_combat_filter_preserve_active_weights(self):
        model=dataset(minimum_folder())
        js="""const E=require(process.argv[1]), d=JSON.parse(require("fs").readFileSync(0,"utf8"));
        const assert=require("node:assert/strict"), original=JSON.stringify(d.items);
        const defaultWeights=[50,10,22,18];
        const check=state=>{
          assert.equal(state.weights[0],0);
          assert.equal(E.sum(state.weights),100);
          assert.ok(state.weights.every(x=>Number.isInteger(x)&&x>=0));
          for(const groups of state.fine){
            assert.deepEqual(groups,state.fine[0]);
            for(const x of groups)assert.ok(Math.abs(E.sum(x)-1)<1e-12);
            assert.ok(groups[2].slice(12).every(x=>x===0));
            assert.ok(groups[3].every((x,i)=>i<6||(i>=11&&i<=14)||x===0));
          }
        };
        for(let t=0;t<4;t++){
          const bare=E.preset(d,"default",t);
          assert.ok(bare.fine.flat().every(x=>x===null));
          for(const name of ["single","combat","damage"]){
            const trial=E.preset(d,name,t);
            assert.ok(trial.fine.every(level=>JSON.stringify(level)===JSON.stringify(trial.fine[0])));
          }
          const base=E.combatOnly(d,t,defaultWeights,null);
          check(base);
          assert.deepEqual(base.weights,[0,33,40,27]);
          assert.deepEqual(base.fine[0][1],d.items[t][1].defaults);
          assert.deepEqual(E.combatOnly(d,t,base.weights,base.fine[t]),base);
          const fixed=E.preset(d,"combat",t);
          check(fixed);assert.deepEqual(fixed.weights,[0,40,40,20]);
          const items=E.itemDefaults(d,t);
          items[0]=[.4,.1,.2,0,.3];
          items[1]=[0,.5,0,.5,0,0];
          items[2]=items[2].map((_,i)=>i===2?.2:i===5?.3:i===12?.5:0);
          items[3]=items[3].map((_,i)=>i===11?.25:i===16?.75:0);
          const snapshot=JSON.stringify(items);
          const filtered=E.combatOnly(d,t,[10,10,40,40],items);
          check(filtered);assert.deepEqual(filtered.weights,[0,25,50,25]);
          assert.deepEqual(filtered.fine[t].slice(0,2),items.slice(0,2));
          assert.equal(filtered.fine[t][2][2],.4);assert.equal(filtered.fine[t][2][5],.6);
          assert.equal(filtered.fine[t][3][11],1);
          assert.equal(JSON.stringify(items),snapshot);
          items[2]=items[2].map((_,i)=>Number(i===12));
          items[3]=items[3].map((_,i)=>Number(i===16));
          const onlyDamage=E.combatOnly(d,t,[0,20,40,40],items);
          check(onlyDamage);assert.deepEqual(onlyDamage.weights,[0,100,0,0]);
          for(const w of [[100,0,0,0],[0,0,30,70]]){
            const fallback=E.combatOnly(d,t,w,items);
            check(fallback);assert.ok(fallback.fallback);assert.deepEqual(fallback.weights,base.weights);
            assert.deepEqual(fallback.fine[t][0],items[0]);
          }
        }
        assert.equal(JSON.stringify(d.items),original);"""
        subprocess.run(['node','-e',js,str(ASSETS/'engine.js')],input=compact(model),check=True)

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
