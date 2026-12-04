import csv
import gzip
import hashlib
import tempfile
import unittest
from array import array
from pathlib import Path

from dpr.audit_publication import (
    AuditError, DVIEWS, ENVIRONMENTS, PARTS, PROB_COLUMNS, Publication,
    RANK, SCORE, validate_parts, verify_ranged_middle_boundary,
)
from dpr.resource_matrix.subclasses.deployment import preparation
from dpr.resource_matrix.subclasses.deployment_ex import COLUMNS as PROOF_COLUMNS
from dpr.resource_matrix.subclasses.check_ceiling import boundary_candidates


class PublicationAuditTests(unittest.TestCase):
    def test_middle_ranged_line_uses_its_own_neighbors_and_independent_sides(self):
        scores = {"Storm": 46.51, "Bladesinger": 46.90, "Scribes": 47.01}
        stages = {(k,4,"ranged_aoe"): {"范围":"官方子职", SCORE:str(v)} for k,v in scores.items()}
        checks = [{"身份":k,"Tier":"4","分项":"远程范围","主测未舍入%":str(v),"独立种子复测%":str(v)}
                  for k,v in scores.items()]
        selected = boundary_candidates({(4,"ranged_aoe"): [(value,who) for who,value in scores.items()]})
        self.assertEqual(set(selected), {("Storm",4,"ranged_aoe"),("Bladesinger",4,"ranged_aoe")})
        self.assertEqual(verify_ranged_middle_boundary(stages,checks), 2)
        with self.assertRaises(AuditError):
            verify_ranged_middle_boundary(stages,checks[1:])
        checks[0]["独立种子复测%"] = "46.72"
        with self.assertRaises(AuditError):
            verify_ranged_middle_boundary(stages,checks)

    def test_damage_ownership_checks_the_real_totals(self):
        validate_parts((18,12,16,10,2,3),"valid",100,"ranged_aoe")
        with self.assertRaises(AuditError):
            validate_parts((10,12,11,8,2,3),"inflated physical loss",100,"ranged_aoe")
        with self.assertRaises(AuditError):
            validate_parts((60,20,50,10,2,3),"sustained round cap",100,"ranged_sustained")

    def test_deployment_drilldown_rebuilds_central_scenarios_and_rejects_bad_weight(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);pub=Publication(folder)
            key=("Cleric",10,"ranged_aoe","基准配置")
            environments=preparation("Cleric",10,None,"ordinary")
            chance={env:sum(p for state,p in environments[env].items() if "intervention" in state)
                    for env in ENVIRONMENTS}
            fields=["身份","等级","分项","固定构筑","构筑采用率","部署条件",*PROB_COLUMNS,"条件加权有效%",
                    "本体有效%","部署有效%","同构筑无额外机会%","对该构筑净增pp","稀少条件%","丰富条件%"]
            for view in DVIEWS:fields.extend([view+"路线",*(view+part for part in PARTS)])
            data=[]
            for deployed,scope in ((False,"常态"),(True,"当日神圣干预")):
                val=8.+10*deployed;unit=4.*deployed
                row=dict(zip(fields[:6],("Cleric","10","远程范围","基准配置","1",scope)))
                row.update({column:chance[env] if deployed else 1.-chance[env] for column,env in zip(PROB_COLUMNS,ENVIRONMENTS)})
                row.update(dict(zip(fields[10:17],(val,val-unit,unit,8.,val-8.,val,val))))
                for view in DVIEWS:
                    parts=(20.,9.*deployed,18.,8.*deployed,8.+6*deployed,4.*deployed)
                    row.update({view+c:x for c,x in zip(PARTS,parts)})
                    row[view+"路线"]=scope
                data.append(row)
            avg=lambda env:8.+chance[env]*10
            p=[1.,avg("base"),avg("scarce"),avg("rich"),0.,8.+6*chance["base"],4*chance["base"],8.,10*chance["base"]]
            for view in DVIEWS:
                q=chance["base"] if view in ("N","own","A") else 1.
                p.extend((20.,9*q,18.,8*q,8.+6*q,4*q))
            pub.profiles[key]=array("d",p)
            def write():
                with gzip.open(folder/"deployment-profiles.csv.gz","wt",encoding="utf8",newline="") as stream:
                    w=csv.DictWriter(stream,fields);w.writeheader();w.writerows(reversed(data))
            write();pub.deployments()
            self.assertEqual(pub.n_deploy,2)
            data[0]["中央出现率"]+=.01
            write()
            with self.assertRaises(AuditError):pub.deployments()

    def test_named_alternative_classes_link_individually_and_raw_evidence_cannot_promote(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);pub=Publication(folder);proofs=[]
            for name in ("profiles.csv.gz","deployment-profiles.csv.gz"):
                (folder/name).write_bytes(b"test provenance")
                proofs.append({"记录":"输入校验","目标":name,"资源／路线":hashlib.sha256(b"test provenance").hexdigest(),"判定":"同版数据定位"})
            case={"记录":"具名路线","身份":"Wizard / Sorcerer","Tier":"4","分项":"远程范围","等级":"20",
                  "任务":"清除整组","目标":"三个实名目标","资源／路线":"全套","单场或单回合成功率":"0.75",
                  "期望有效HP":"100","期望原始HP":"125","判定":"条件EX"}
            for who in ("Wizard","Sorcerer"):
                pub.levels[who,20,"ranged_aoe"]={RANK:"S+","条件EX见证":"清除整组 · 三个实名目标"}
                pub.stages[who,4,"ranged_aoe"]={RANK:"S+","条件EX见证":"20级 清除整组 · 三个实名目标"}
            def publish():
                with (folder/"deployment-ex.csv").open("w",encoding="utf8",newline="") as f:
                    w=csv.DictWriter(f,PROOF_COLUMNS);w.writeheader();w.writerows([*proofs,case])
            publish();pub.ex_evidence()
            pub.stages["Wizard",4,"ranged_aoe"][RANK]="EX"
            with self.assertRaises(AuditError):pub.ex_evidence()
            case["记录"]="全表原始送验";publish()
            with self.assertRaises(AuditError):pub.ex_evidence()
