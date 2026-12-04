import unittest
from dpr.resource_matrix.subclasses.artificer_elements import (
    actions,blows,inventory,timeline,timing_weights,sample_jobs,eligible,schedules,TIMING)
from dpr.resource_matrix.subclasses.deployment import preparation
from dpr.resource_matrix.subclasses.adoption import probabilities
from dpr.resource_matrix.model import Route


class ElementalPlansTest(unittest.TestCase):
    def test_acquisition_and_one_transmutation(self):
        self.assertEqual([len(inventory(l)) for l in (9,10,11,12,13,14,17,18,20)],[0,3,4,4,4,6,6,7,7])
        self.assertEqual(len(actions(inventory(14))),7)
        self.assertEqual(len(inventory(12,armor=True)),5)
        self.assertEqual(inventory(14,armor=True),inventory(14))
        self.assertEqual(actions(inventory(12,armor=True))[-2:],("","气"))

    def test_previous_fight_never_recreates_the_consumables(self):
        a,b=timeline(14,"火",1,8,False),timeline(14,"火",2,8,False)
        carried=timeline(14,"火",2,8,True)
        self.assertEqual(len(a[0][1])+len(b[0][1]),len(inventory(14)))
        self.assertEqual(len(carried[0][1]),len(inventory(14)))
        self.assertEqual(timeline(14,"火",1,0,False)[0],(True,("气",)))
        weights=timing_weights("base")
        self.assertAlmostEqual(sum(weights.values()),1.)
        self.assertAlmostEqual(sum(p for state,p in weights.items() if next(iter(state)).endswith("_1") and "_2_" in next(iter(state))),.2)

    def test_encounter_projection_matches_declared_joint_day(self):
        from collections import defaultdict
        for level in (10,11,12,14,18,20):
            for climate in ("scarce","base","rich"):
                joint={scene:p for p,scene in schedules(level,climate)}
                projected=defaultdict(float)
                weights=timing_weights(climate)
                for (wave,lead,carry),tag in TIMING.items():
                    projected[timeline(level,"火",wave,lead,carry)]+=weights[frozenset((tag,))]
                self.assertEqual(joint.keys(),projected.keys())
                for key,value in joint.items():self.assertAlmostEqual(value,projected[key])

    def test_position_and_turn_ownership(self):
        for form in "气水火土岩":
            self.assertEqual(blows(form,14,"close_burst",5,0),[])
        self.assertEqual(blows("水",14,"ranged_aoe",60,0),[])
        self.assertEqual(blows("水",14,"ranged_aoe",20,0)[0]["targets"],2)
        self.assertEqual(blows("土",14,"ranged_sustained",60,0)[0]["dice"][0][1],6)
        self.assertEqual(blows("岩",14,"ranged_sustained",60,0)[0]["dice"][0][1],8)
        self.assertFalse(eligible(Route("上场自制魔杖",[[{}]],loadout="自制加速")))

    def test_day_face_is_joint_not_resampled_per_attack(self):
        weights=(.25,.75)
        job={"turns":[[{"kind":"auto","flat":1,"replicaFace":0,"replicaWeights":weights},
                       {"kind":"auto","flat":3,"replicaFace":1,"replicaWeights":weights}]]*3}
        def solver(jobs,samples,seed):
            return [[sum(e["flat"] for t in j["turns"] for e in t)] for j in jobs]
        self.assertEqual(sample_jobs([job],256,1,solver),[[7.5]])

    def test_epic_boon_can_coexist_without_another_replica_inventory(self):
        weights=probabilities("Artificer",20)
        self.assertAlmostEqual(sum(w for k,w in weights.items() if "@elements" in k),1/6)
        table=preparation("Artificer",20,None,"ordinary@elements+simulacrum")["base"]
        self.assertAlmostEqual(sum(table.values()),1.)
        self.assertTrue(any(p and any(tag.startswith("sim") for tag in state) and any(tag.startswith("element_") for tag in state) for state,p in table.items()))

    def test_public_labels_round_trip_and_exclude_mixed_encounters(self):
        from dpr.audit_publication import cfg_name,scope_of,AuditError
        from dpr.resource_matrix.subclasses.report import label,DEPLOY_NAMES
        from dpr.review_evidence import physical_path
        name=label("ordinary@elements+simulacrum","Artificer",None,20)
        self.assertEqual(cfg_name(name),"ordinary@elements+simulacrum")
        self.assertEqual(physical_path({"配置":name}),"elements")
        a=DEPLOY_NAMES[TIMING[1,1,False]];b=DEPLOY_NAMES[TIMING[2,8,True]]
        with self.assertRaises(AuditError):scope_of(a+"＋"+b)
        self.assertEqual(scope_of(b+"＋拟像"),frozenset((TIMING[2,8,True],"simulacrum")))


if __name__=="__main__":unittest.main()
