import csv
import gzip
import tempfile
import unittest
from array import array
from math import fsum
from pathlib import Path
from types import SimpleNamespace

from dpr.area_conditions import CONDITION_NAMES, condition_distribution
from dpr.audit_publication import AuditError, DVIEWS, ENVIRONMENTS, PARTS, PROB_COLUMNS, Publication, scope_of
from dpr.resource_matrix.scoring import VIEWS
from dpr.resource_matrix.subclasses.deployment import EMPTY, VARIANTS, combine_scopes, preparation, relevant_scopes


def marginal(table,tag):
    return fsum(p for s,p in table.items() if tag in s)


def flat(value,unit):
    s={"raw":value,"damage":value,"unitRaw":unit,"unitDamage":unit,
       "pct":value,"attributed":value,"unitAttributed":unit,"reach":10,"route":"可复核路线","ledger":"实际行动"}
    return {**{k:value for k in ("base","scarce","rich","own_only")},"unit":unit,
            **{n:dict(s) for n in (*VIEWS,"N20","N60","A20","Xt20")}}


class AreaConditionsTests(unittest.TestCase):
    def test_level_access_and_terrain_are_restricted_to_the_real_owner(self):
        arc=SimpleNamespace(name="Arcana Domain")
        flags={"ring_mastery","ring_other_mastery","ring_arcanum","ring_other_arcanum","ring_edge","ring_pair",
               "ring_hold","ring_chase","ring_siberys","ring_steed"}
        for owner,lv,spec,chosen,other,weight in (("Warlock",15,None,"ring_arcanum","ring_other_arcanum",.22),
                                                 ("Cleric",17,arc,"ring_mastery","ring_other_mastery",.16)):
            # Without unmodeled special sources, other-eight worlds collapse.
            mix=condition_distribution((owner,lv,spec,"ordinary"),flags-{"ring_siberys","ring_steed"},"base","close_sustained")
            self.assertAlmostEqual(marginal(mix,chosen),weight)
            self.assertAlmostEqual(mix[frozenset((other,))],1-weight)
            self.assertAlmostEqual(marginal(mix,"ring_edge"),weight*.5)
            self.assertAlmostEqual(marginal(mix,"ring_pair"),weight*.25)
            self.assertAlmostEqual(marginal(mix,"ring_hold"),weight*.25)
            self.assertAlmostEqual(marginal(mix,"ring_chase"),weight*.25*.25)
            self.assertTrue(all(("ring_pair" not in s or "ring_edge" in s) and
                                ("ring_chase" not in s or "ring_hold" in s) for s in mix))
        for owner in (("Warlock",14,None),("Cleric",16,arc),("Cleric",20,None),("Fighter",20,None)):
            self.assertEqual(condition_distribution((*owner,"ordinary"),flags,"base","close_sustained"),{EMPTY:1.})
        burst=condition_distribution(("Wizard",17,None,"ordinary"),flags,"base","close_burst")
        self.assertEqual(marginal(burst,"ring_hold"),0)
        self.assertEqual(marginal(burst,"ring_siberys"),0)

    def test_swarm_uses_the_recorded_lane_and_never_the_ranger_chassis(self):
        spec=SimpleNamespace(name="Swarmkeeper")
        for variant,close,far in (("scarce",.15,.25),("base",.30,.45),("rich",.50,.65)):
            for lane,expected in (("close_burst",close),("ranged_sustained",far),("close_aoe",0)):
                self.assertAlmostEqual(marginal(condition_distribution(("Ranger",5,spec,"ordinary"),{"spike_path"},variant,lane),"spike_path"),expected)
            self.assertEqual(condition_distribution(("Ranger",20,None,"ordinary"),{"spike_path"},variant,"ranged_burst"),{EMPTY:1.})
        self.assertEqual(condition_distribution(("Ranger",4,spec,"ordinary"),{"spike_path"},"base","ranged_burst"),{EMPTY:1.})

    def test_bard_and_wizard_steed_is_conditioned_on_an_open_boundary_and_removable(self):
        from dpr.area_conditions import no_deployment_scope
        flags={"ring_edge","ring_pair","ring_steed","ring_steed_longstrider"}
        for cls,rate in (("Wizard",.105),("Bard",.0525),("Warlock",0.),("Sorcerer",0.)):
            mix=condition_distribution((cls,17,None,"ordinary"),flags,"base","close_aoe")
            self.assertAlmostEqual(marginal(mix,"ring_steed"),.50*rate)
            self.assertAlmostEqual(fsum(p for s,p in mix.items() if {"ring_pair","ring_steed"}<=s),.25*rate)
            self.assertAlmostEqual(marginal(mix,"ring_steed_longstrider"),.50*rate*.20)
            for s in mix:
                if "ring_steed" in s:self.assertIn("ring_edge",s)
                if "ring_steed_longstrider" in s:self.assertIn("ring_steed",s)
        tags=frozenset(("ring_pair","ring_steed","ring_steed_longstrider","sim_spell"))
        self.assertEqual(no_deployment_scope(tags),frozenset(("ring_pair",)))
        mix=relevant_scopes(preparation("Wizard",17,None,"ordinary"),{"ring_edge","ring_edge+ring_steed","binding"},"close_burst")
        self.assertTrue(any({"ring_edge","ring_steed","binding"}<=s and p>0 for s,p in mix["base"].items()))

    def test_unaffected_projection_and_independent_deployment_mass(self):
        prep=preparation("Wizard",17,None,"ordinary")
        old={"binding","simulacrum","form","gate"}
        self.assertEqual(relevant_scopes(prep,old),relevant_scopes(dict(prep),old))
        near=relevant_scopes(prep,old|{"ring_edge"},lane="close_burst")
        without=relevant_scopes(prep,old)
        for env in VARIANTS:
            self.assertAlmostEqual(fsum(near[env].values()),1.)
            for s,p in without[env].items():self.assertAlmostEqual(fsum(q for t,q in near[env].items() if t&old==s),p)
        self.assertAlmostEqual(marginal(near["base"],"ring_edge"),.5)

    def test_map_only_improvement_does_not_turn_into_deployment_credit(self):
        terrain=frozenset(("ring_edge",));unit=frozenset(("binding",))
        mix={k:{EMPTY:.4,terrain:.4,unit:.1,terrain|unit:.1} for k in VARIANTS}
        res={EMPTY:flat(10.,0),terrain:flat(30.,0),unit:flat(15.,5),terrain|unit:flat(35.,5)}
        out=combine_scopes(mix,res)
        self.assertAlmostEqual(out["base"],21.)
        self.assertAlmostEqual(out["unit"],1.)
        self.assertAlmostEqual(out["noLongPrep"],20.)
        self.assertEqual(out["X0"]["damage"],20.)
        self.assertEqual(out["deployments"]["binding+ring_edge"]["noLongPrep"],30.)
        self.assertEqual(out["deployments"]["ring_edge"]["noLongPrep"],30.)
        self.assertEqual(out["deployments"]["binding"]["noLongPrep"],10.)
        names="＋".join(("异界誓缚",CONDITION_NAMES["ring_edge"],CONDITION_NAMES["ring_arcanum"]))
        self.assertEqual(scope_of(names),frozenset(("binding","ring_edge","ring_arcanum")))
        with self.assertRaises(AuditError):
            scope_of("＋".join((CONDITION_NAMES["ring_arcanum"],CONDITION_NAMES["ring_other_arcanum"])))

    def test_drilldown_rejects_comparing_a_good_map_with_another_map(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);pub=Publication(folder)
            key=("Wizard",17,"close_burst","基准配置")
            fields=["身份","等级","分项","固定构筑","构筑采用率","部署条件",*PROB_COLUMNS,"条件加权有效%",
                    "本体有效%","部署有效%","同构筑无额外机会%","对该构筑净增pp","稀少条件%","丰富条件%"]
            for v in DVIEWS:fields.extend([v+"路线",*(v+x for x in PARTS)])
            m=relevant_scopes(preparation("Wizard",17,None,"ordinary"),{"ring_edge"},"close_burst")
            data=[]
            for s in (EMPTY,frozenset(("ring_edge",))):
                x=12. if s else 8.
                row=dict(zip(fields[:6],("Wizard","17","近距爆发","基准配置","1",CONDITION_NAMES["ring_edge"] if s else "常态")))
                row.update({c:m[v][s] for c,v in zip(PROB_COLUMNS,ENVIRONMENTS)})
                row.update(dict(zip(fields[10:17],(x,x,0.,x,0.,x,x))))
                for view in DVIEWS:
                    row[view+"路线"]="该场地实际动作"
                    row.update({view+c:z for c,z in zip(PARTS,(x,0.,x,0.,x,0.))})
                data.append(row)
            avg=lambda v:8+4*marginal(m[v],"ring_edge")
            p=[1.,avg("base"),avg("scarce"),avg("rich"),0.,avg("base"),0.,avg("base"),0.]
            for view in DVIEWS:
                x=12. if view in ("Xt","sacrifice") else avg("base")
                p.extend((x,0.,x,0.,x,0.))
            pub.profiles[key]=array("d",p)
            def write():
                with gzip.open(folder/"deployment-profiles.csv.gz","wt",encoding="utf8",newline="") as stream:
                    writer=csv.DictWriter(stream,fields);writer.writeheader();writer.writerows(data)
            write();pub.deployments()
            data[1]["同构筑无额外机会%"]=8.;data[1]["对该构筑净增pp"]=4.
            write()
            with self.assertRaises(AuditError):pub.deployments()
