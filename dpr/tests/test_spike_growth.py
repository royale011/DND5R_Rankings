"""TCE Gathered Swarm and XPHB Spike Growth. Set DPR_SPIKE_GROWTH_KERNEL during staged release."""
import os
import unittest
from pathlib import Path
from types import SimpleNamespace

from dpr.spike_growth import grapple_sensitivity,node,routes
from dpr.resource_matrix.martial import weapon_routes
from dpr.resource_matrix.model import Access,Route,attack
from dpr.resource_matrix.subclasses.catalog import catalog

SPEC=SimpleNamespace(short="Swarmkeeper",name="Swarmkeeper")
OFFICIAL=Path(__file__).resolve().parents[1]/"resource_matrix"/"simulate.mjs"
PHYS=bool(os.getenv("DPR_SPIKE_GROWTH_KERNEL")) or b"if(e.swarmGrowthRound)" in OFFICIAL.read_bytes()

def dummy(turns):
    return Route("持短剑",turns,Access(),5,"","双持")

def hit(n=0):
    return attack([],n,80,weapon="main",rollFloor=20)

def new(source,level=11,lane="close_sustained",geometry="full",pre=True):
    return routes("Ranger",level,lane,SPEC,[source],geometry=geometry,precast=pre)

def measure(route,save,trials=16384):
    target=dict(hp=2000,ac=15,count=1,saves=dict(str=save))
    return node([dict(target=target,salt=31,turns=route.turns,report=True)],trials,64317)[0]


class TestSpikeGrowth(unittest.TestCase):
    def test_source_and_concentration(self):
        source=next(s for s in catalog() if s.short=="Swarmkeeper")
        basic=weapon_routes("Ranger",20,"ranged_sustained")
        rows=routes("Ranger",20,"ranged_sustained",source,basic)
        self.assertTrue(rows)
        self.assertTrue(all(r.conc and not any(t in r.name for t in ("印记","微元素")) for r in rows))
        self.assertTrue(all(not r.turns[0][1:] for r in rows))
        self.assertFalse(routes("Ranger",4,"close_burst",source,basic))
        self.assertFalse(routes("Ranger",20,"close_aoe",source,basic))
        self.assertFalse(routes("Ranger",20,"ranged_burst",SimpleNamespace(short="Hunter"),basic))
        self.assertFalse(any(e.get("edge") for r in rows for turn in r.turns for e in turn))
        r=basic[0].variant(name="别的专注",conc=True)
        self.assertFalse(new(r))
        self.assertFalse(new(dummy([[dict(hit(),onceBonus={"key":"集群打击","dice":[[1,8]]})]])))

    def test_edge_drag_spell_owner_and_action(self):
        r=grapple_sensitivity(9,4,1,3,2)
        self.assertEqual(r["grapple_dc"],16)
        self.assertEqual(r["grapple_success"],.6)
        self.assertEqual(r["owner_spell_damage"],9)
        self.assertEqual(r["weapon_attacks_replaced"],1)
        both=grapple_sensitivity(9,4,1,3,0,owner_inside=True,already_grappled=True)
        self.assertEqual(both["dragged_feet"],10)
        self.assertAlmostEqual(both["owner_walk_damage"],7.75)
        self.assertAlmostEqual(both["concentration_lasts"],.55**2)
        ally=grapple_sensitivity(9,4,1,3,0,owner_inside=True,already_grappled=True,owned_ground=False)
        self.assertEqual((ally["owner_spell_damage"],ally["field_owner_damage"],ally["concentration_lasts"]),(0.,10.,1.))

    @unittest.skipUnless(PHYS,"staged physics kernel required before release")
    def test_save_and_hit_are_both_required_and_one_push_per_turn(self):
        raw=dummy([[hit(),hit(),hit()]]*3)
        row=new(raw)[0]
        self.assertEqual(measure(row,80)[0],0)
        self.assertAlmostEqual(measure(row,-80)[0],15,delta=.12)
        # A rollFloor-20 weapon still only adds the independent terrain dice.
        half=new(raw,level=11)[0]
        self.assertAlmostEqual(measure(half,4)[0],7.5,delta=.14) # DC15, fail 10/20
        noinitial=dummy([[dict(hit(),triggerChance=0)],[hit()],[hit()]])
        trace=measure(new(noinitial)[0],-80)
        self.assertEqual(trace[4],0)
        self.assertAlmostEqual(trace[5],15,delta=.14)

    @unittest.skipUnless(PHYS,"staged physics kernel required before release")
    def test_successful_exit_changes_later_choices_and_failure_does_not(self):
        raw=dummy([[hit(),hit()]]*3)
        row=new(raw,level=5,geometry="edge10")[0]
        tr=measure(row,-80)
        self.assertAlmostEqual(tr[4],10,delta=.1)
        self.assertAlmostEqual(tr[5],3.5,delta=.05)
        self.assertAlmostEqual(tr[6],3.5,delta=.05)
        self.assertEqual(measure(row,80)[0],0)
        # One failed save at the edge removes subsequent melee that turn.
        rr=new(dummy([[hit(),hit(20)]]*3),level=5,geometry="edge10")
        self.assertLess(measure(rr[0],-80)[4],11)
        self.assertGreater(measure(rr[1],-80)[4],29)
        voluntary=new(raw,level=5,geometry="walk_out5")[0]
        self.assertAlmostEqual(measure(voluntary,-80)[5],8.5,delta=.09)

    @unittest.skipUnless(PHYS,"staged physics kernel required before release")
    def test_cold_paid_action_then_no_enemy_is_forced_to_wait(self):
        rows=new(dummy([[hit()]]*3),level=5,pre=False)
        tr=measure(rows[0],-80)
        self.assertEqual(tr[4],0)
        self.assertAlmostEqual(tr[5],15,delta=.15)
        left=new(dummy([[hit()]]*3),level=5,pre=False,geometry="leave")[0]
        lost=measure(left,-80)
        self.assertEqual(lost[4],0)
        self.assertAlmostEqual(lost[5],3.5,delta=.05)
