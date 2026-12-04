import csv
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path

from dpr.audit_publication import AuditError, Publication, SCORE, cfg_name
from dpr.resource_matrix.model import CN, LANES, tier
from dpr.resource_matrix.subclasses.adoption import probabilities
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.paladin_paths import (
    career_label, career_shares, control_builds, sheet_path, split_build,
)
from dpr.resource_matrix.subclasses.report import (
    CAREER_FILES, evocation, label, path_delta, raised_evocation, write_paladin_tables,
)
from dpr.review_evidence import comparison_profiles


class CareerPublicationTests(unittest.TestCase):
    def test_evocation_compares_same_training_boon_and_remaining_ordinary_players(self):
        w={"ordinary":.6,"evocation":.1,
           "ordinary@early_dual+simulacrum":.01,"evocation@early_dual+simulacrum":.29}
        data={key:{"base":v} for key,v in zip(w,(3.,5.,23.,27.))}
        p,off,on,d,contribution=evocation(data,w)
        self.assertAlmostEqual(p,.39)
        self.assertAlmostEqual(off,(.1*3+.29*23)/p)
        self.assertAlmostEqual(on,(.1*5+.29*27)/p)
        self.assertAlmostEqual(contribution,.1*2+.29*4)
        self.assertAlmostEqual(raised_evocation(data,w),.05*2+.01*4)

    def test_review_uses_same_physical_training_even_for_a_rune_or_a_rare_conversion(self):
        def record(name,w):return {"配置":"基准配置〔"+name+"〕","中央权重":w}
        child=[record("十三级由重武转双持",.5),record("起步双持·冰霜符文",.4),record("沿用重武·邪恶符文",.1)]
        parent=[record("沿用重武",.7),record("起步双持",.3)]
        self.assertEqual(comparison_profiles(child,parent),(child[1],parent[1]))

    def test_all_oaths_all_six_level_and_tier_tables_rebuild_independently(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp);audit=Publication(directory)
            people={"Paladin":None,**{s.key:s for s in catalog() if s.cls=="Paladin"}}
            paths=defaultdict(dict);deltas=defaultdict(dict);controls=[]
            expected_n=0
            for lv in range(1,21):
                std=probabilities("Paladin",lv)
                specials=control_builds(lv,std)
                weights={who:probabilities("Paladin",lv,s) for who,s in people.items()}
                def datum(code,i):
                    general,career=split_build(code);path=sheet_path(career)
                    return len(general)*.11+len(path)*.071+i*.03+lv*.02
                for who,sp in people.items():
                    display=sp.display if sp else "圣武士";source=sp.source if sp else "XPHB/EFA"
                    audit.names[who]=display
                    options=weights[who];public={o:label(o,"Paladin",sp,lv) for o in options}
                    self.assertEqual({cfg_name(title) for title in public.values()},set(options))
                    audit.adoption[who,lv]={public[o]:w for o,w in options.items()}
                    mixes=[career_shares(lv,sp,variant) for variant in ("central","low","high")]
                    paths[who,display,source,tier(lv)][lv]={
                        career_label(path,sp,lv):tuple(m.get(path,0.) for m in mixes) for path in set().union(*mixes)}
                    for i,lane in enumerate(LANES):
                        parent={o:{"base":datum(o,i)} for o in (*std,*specials)}
                        data={o:{"base":datum(o,i)+(sp is not None)*.6} for o in options}
                        d=path_delta(options,data,std,parent)
                        deltas[who,display,source,tier(lv),lane][lv]=d
                        audit.levels[who,lv,lane]={"来源":source,SCORE:d[0],"底盘未舍入%":d[1]}
                        for o,w in options.items():audit.profiles[who,lv,lane,public[o]]=[w,data[o]["base"]]
                        if who=="Paladin":
                            for o in specials:
                                controls.append([who,"XPHB",tier(lv),lv,CN[lane],label(o,"Paladin",None,lv),0,
                                                 parent[o]["base"],"主手","动作","主手","动作","主手","动作"])
                            expected_n+=len(specials)
            write_paladin_tables(directory,paths,deltas)
            with (directory/CAREER_FILES[1]).open("w",encoding="utf-8",newline="") as stream:
                writer=csv.writer(stream);writer.writerow(["身份","来源","Tier","等级","分项","固定配置","中央采用率",
                    "条件未舍入%","常规路线","常规动作与资源","追加路线","追加动作与资源","含支援极限路线","含支援极限动作与资源"])
                writer.writerows(controls)
            self.assertEqual(expected_n,len(controls))
            self.assertGreater(len(controls),0)
            audit.paladin_careers()
            # A nonzero adopted control would silently double-count a whole career.
            with (directory/CAREER_FILES[1]).open("a",encoding="utf-8",newline="") as stream:
                wrong=controls[0].copy();wrong[6]=.01
                csv.writer(stream).writerow(wrong)
            with self.assertRaises(AuditError):audit.paladin_careers()
