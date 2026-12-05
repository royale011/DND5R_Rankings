"""Independent checks of the linear projection, sensitivity, and hierarchical sliders."""

import json, math, shutil, subprocess, unittest
from strength.bands import EX, band_at
from strength.contracts import GROUP_WEIGHTS, ENVIRONMENTS
from strength.formal_measures import minimum_folder
from strength.independent import witness, sensitivity, votes_by_stage
from strength.linear_reference import rebuild
from strength.percentiles import approved
from strength.policy import Policy
from strength.repeatability import banks
from strength.scoring import Replayed
from strength.weight_items import Subitems
from strength.weight_preview import position_score, projected_reference, ASSETS, compact, dataset
from strength.storage import ROOT
from tools.ranking_scale import parse_overall_review_text


class SchemeETest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = minimum_folder()
        cls.sources = banks(cls.folder)

    def test_frozen_roster_and_ex_ignore_witness_levels(self):
        self.assertEqual(rebuild(), approved()[0])
        self.assertEqual(EX, (48.5, 58.5, 61.0, 67.5))
        for bank in self.sources:
            default = bank.evaluate()
            changes = Replayed()
            for (k, t), r in default.items():
                for e in (r.primary, r.alternate):
                    changes.gates[k, t, e.environment] = 65 if e.cap_start == 55 else 55
                    c = bank.curves[t]
                    x = 5 * (c.index_center + c.slope * (e.net_pp - c.net_center))
                    self.assertEqual(e.continuous, min(70.0, max(0.0, x)))
                    self.assertEqual(e.displayed_score, round(e.continuous, 3))
            for k, r in bank.evaluate(replayed=changes).items():
                self.assertEqual(r.primary.environment, default[k].primary.environment)
                self.assertEqual(r.primary.continuous, default[k].primary.continuous)
                self.assertEqual(r.alternate.continuous, default[k].alternate.continuous)

    def test_public_roster_and_tied_maximum(self):
        from strength.percentiles import Reference, TierReference
        from strength.storage import PUBLIC
        from strength.repeatability import paired_references
        from strength.editorial import scored_position

        current, tiers = approved()
        prior = json.loads((PUBLIC / "percentiles/official-subclasses-equal-class-2026-12-05-linear-v2.json").read_bytes())
        self.assertEqual(current["official_subclasses"],prior["official_subclasses"])
        self.assertEqual(current["published_score_counts"],prior["published_score_counts"])
        model = dataset(self.folder)
        ids = {model["subjects"][i][0] for i, _ in model["cohort"]}
        self.assertEqual(ids, {r["identity"] for r in current["official_subclasses"]})
        self.assertEqual(len(ids), 143)
        self.assertTrue(all(model["subjects"][i][3:5]==["subclass","官方"] for i,_ in model["cohort"]))
        batches = paired_references(self.folder)
        for t, tier in tiers.items():
            maximum = tier.official.scores[-1]
            self.assertEqual(tier.position(maximum)[0],100)
            self.assertEqual(tier.position(maximum)[2],0)
            self.assertEqual(scored_position(t,round(maximum,3),maximum)[2],"—")
            self.assertIn("高于上沿",scored_position(t,round(maximum+0.1,3),maximum+0.1)[2])
            self.assertLess(TierReference.read(prior,t).position(maximum)[0],100)
            for r in (tier.official, *batches[t]):
                self.assertEqual(r.percentile(r.scores[-1]),100)
                self.assertLess(r.percentile(math.nextafter(r.scores[-1],0)),100)
                self.assertGreater(r.percentile(r.scores[0]),0)
                self.assertEqual(r.percentile(math.nextafter(r.scores[0],0)),0)
        r=Reference.make({"a":1,"b":2,"c":2},{"a":1,"b":2,"c":1},highest_is_100=True)
        self.assertEqual([r.percentile(v) for v in (0,1,1.5,2,3)],[0,12.5,25,100,100])
        # A score outside the roster can be queried without entering it.
        self.assertEqual(r.scores,[1,2])
        self.assertEqual(r.cumulative,[0,1,4])

    def test_evidence_and_key_day_from_raw_team_margins(self):
        b = self.sources[0]
        k = "Wizard/Chronurgy Magic/EGW"
        r = b.evaluate()[k, 4]
        votes = votes_by_stage(b)[r.subject.id, 4, r.primary.environment]
        self.assertEqual(witness(votes, 4), "关键一人豁免 4/4（多数）")
        self.assertEqual(witness({"测试": 2}, 4), "测试 2/4（局部）")
        self.assertNotEqual(witness(None, 4), witness({}, 4))
        readings = [
            [x.raw_seat_pp for x in b.level_terms(k, l, r.primary.environment, team) if x.group == "days"]
            for l in range(17, 21)
            for team in ("mixed", "bard")
        ]
        series = [math.fsum(x) / len(x) for x in zip(*readings, strict=True)]
        s = sensitivity(4, series, r.primary.net_pp, b.curves[4])
        self.assertEqual(s["critical"], [3])
        self.assertAlmostEqual(s["dropped"][3], 57.0361004557, 8)
        self.assertEqual((round(s["low"], 3), round(s["high"], 3)), (60.653, 62.462))
        self.assertEqual(sensitivity(4, [1] * 5, 4, b.curves[4])["critical"], [])
        self.assertEqual(sensitivity(4, [1, 1, 0, -1, -1], 4, b.curves[4])["critical"], [0, 1, 3, 4])

    def test_archived_score_formats_do_not_use_new_reference(self):
        from tools.ranking_scale import SCORE_VERSION

        old_ref = "official-subclasses-equal-class-2026-12-04-v1"
        s = (ROOT / "Rankings/法师/时间魔法（EGW）.md").read_text("utf8")
        with self.assertRaises(ValueError):
            parse_overall_review_text(s.replace(SCORE_VERSION, "score-percentile-v2"))
        old = (
            "<!-- strength_edition: archived -->\n<!-- percentile_reference: "
            + old_ref
            + " -->\n<!-- published_tier_count: 1 -->\n<!-- scale_version: score-percentile-v2 -->\n## 综合评分\n\n| 阶段 | 综合档位 | 综合分 | 官方同阶 P | 参照外读数 | 具体理由 |\n| --- | --- | --- | --- | --- | --- |\n| Tier 1（1-4） | S+ | 47.078 | P98.1 | — | 旧版样例。 |\n"
        )
        self.assertEqual(parse_overall_review_text(old).rows[0].rank, "S+")

    @unittest.skipUnless(shutil.which("node"), "Offline JavaScript")
    def test_fine_weights_equal_explicit_python_policy(self):
        data = dataset(self.folder)
        js = """const E=require(process.argv[1]),d=JSON.parse(require('fs').readFileSync(0,'utf8'));
        let cases=['single','combat','default','default'].map(x=>E.preset(d,x));
        for(const [t,g,idx,value] of [[0,0,0,1],[1,1,4,0],[2,2,7,.45],[3,3,2,.87]]){
          const base=d.items[t][g].defaults;
          cases[2].fine[t][g]=E.adjust(base,idx,value,base);
          cases[3].fine[t][g]=E.adjust(E.adjust(base,idx,1,base),idx,0,base);
        }
        cases[3].weights=[15,21,33,31];
        const current=E.itemDefaults(d,1);
        current[0]=[.41,.03,.36,0,.2];
        current[1]=E.exclude(current[1],[4,5],current[1]);
        current[2]=E.adjust(current[2],11,.4,current[2]);
        current[3]=E.adjust(current[3],12,.24,current[3]);
        cases.push({weights:[50,10,22,18],fine:E.allTiers(d,current)},
                   E.combatOnly(d,1,[24,31,22,23],current),
                   E.combatOnly(d,2,[50,10,22,18],null));
        const out=cases.map(({weights,fine},i)=>{const team=[100,50,23,0,50,37,50][i];
          const y=E.project(d,weights.map(x=>x/100),team/100,fine);
          return [weights,fine,team,y.map(r=>[r.env,r.rows.map(z=>[z.net,z.val,z.p,z.band])])];
        });process.stdout.write(JSON.stringify(out));"""
        cases = json.loads(
            subprocess.run(
                ["node", "-e", js, str(ASSETS / "engine.js")],
                input=compact(data),
                capture_output=True,
                check=True,
            ).stdout
        )
        for i, (weights, fine, team, actual) in enumerate(cases):
            vals = [v / 100 for v in weights]
            if i == 0:
                self.assertTrue(all(f[1][-2:] == [0, 0] for f in fine))
            for cfg in fine:
                for ratios in cfg:
                    if ratios is not None:
                        self.assertAlmostEqual(sum(ratios), 1)
                        self.assertGreaterEqual(min(ratios), 0)
            adapter = Subitems(self.sources[0])
            terms = {t: adapter.policy_terms(t, vals, fine[t - 1]) for t in range(1, 5)}
            policy = Policy(
                groups=dict(zip(GROUP_WEIGHTS, vals)),
                tier_terms=terms,
                teams=(team / 100, (100 - team) / 100),
            )
            results = {key: r for b in self.sources for key, r in b.evaluate(policy).items()}
            visible={s[0] for s in data["subjects"]}
            public={k:r for k,r in results.items() if k[0] in visible}
            refs={t:projected_reference(public,t) for t in range(1,5)}
            for s, (env, stages) in zip(data["subjects"], actual, strict=True):
                for t, (net, v, p, grade) in enumerate(stages, 1):
                    e = results[s[0], t].primary
                    self.assertEqual(env, ENVIRONMENTS.index(e.environment))
                    self.assertAlmostEqual(net, e.net_pp, places=10)
                    self.assertAlmostEqual(v, e.continuous, places=10)
                    self.assertAlmostEqual(
                        p, refs[t][0].percentile(position_score(e.continuous)), places=10, msg=(i, s[0], t, v, e.continuous)
                    )
                    self.assertEqual(grade, band_at(t, position_score(e.continuous), p, ex=refs[t][1]))

    def test_six_lanes_include_all_common_and_regional_coordinates(self):
        b = self.sources[0]
        a = Subitems(b)
        for t, groups in a.metadata.items():
            self.assertEqual([len(g["names"]) for g in groups], [5, 6, 17, 17])
            self.assertTrue(all(abs(math.fsum(g["defaults"]) - 1) < 1e-12 for g in groups))
            terms = a.policy_terms(t, [0, 1, 0, 0], [None, [0.25, 0.25, 0.25, 0.25, 0, 0], None, None])
            self.assertEqual(len(terms), 20)
            self.assertAlmostEqual(sum(terms.values()), 1)
            self.assertTrue(all(w == 0 for k, w in terms.items() if "aoe" in k))
            self.assertEqual(
                sum(w == 0 for k, w in terms.items() if k.startswith("damage.tier.")), [3, 2, 2, 2][t - 1]
            )
