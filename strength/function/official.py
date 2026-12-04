"""Read the paired official seats and the three original controlled comparators."""
from __future__ import annotations
from collections import defaultdict
import csv
import gzip
from itertools import product
import sys
from .core import *
from .build import CTL_SQL,DAY_SQL,FIELD_SQL,SCORE,encode


def official_tests(w):
    # These import the original extraction functions; no simulation runs.
    sys.path.insert(0,str(PUB))
    import official_func_summary as source
    import official_paid_apply as paid
    from official_paid_control_values import modify_tables,civil_rows
    root=paid.ready()
    if root is None:raise ValueError("the signed paid-card comparison controls are absent")
    wards={}
    alarms={}
    for r in rows(PUB/"official-ward.csv.gz"):
        ix=r["身份"],int(r["等级"]),int(r["保留主动作和专注"]),r["危险"],r["站位"],r["火力"]
        wards[ix]=float(r["综合任务达成"]),float(r["独立护持交付"])
    for path in [PUB/"official-alarms.csv.gz"]:
        for r in rows(path):
            ix=r["身份"],int(r["等级"]),r["任务"],r["站位"],int(r["保留主动作和专注"])
            alarms[ix]=float(r["指定目标全部达成"])
    schools,overlay=source.school_overlay()
    if overlay is not None:
        for r in rows(overlay/"alarm-levels.csv.gz"):
            if r["身份"] in schools:
                ix=r["身份"],int(r["等级"]),r["任务"],r["站位"],int(r["保留主动作和专注"])
                alarms[ix]=float(r["指定目标全部达成"])
    modify_tables(wards,alarms,range(1,5),root)
    civic_before,civic=civil_rows(NOTES/"overall-score-trial",root)
    panels=defaultdict(lambda:[[[None]*4 for _ in range(11)] for _ in range(3)])
    fp=SCORE/"official-parity-probe-cells.csv.gz";sid=w.evidence(fp)
    for r in rows(fp):
        block=panels[r["身份"],int(r["等级"])];i=AXES.index(r["分项"]);j="ABCD".index(r["题目"])
        for s,name in enumerate(("受评","替补","固定诗人")):block[s][i][j]=float(r["本次联合实测"+name])
    joint={}
    for r in rows(NOTES/"overall-score-trial/joint-levels.csv.gz"):
        joint[r["身份"],int(r["等级"]),r["距离"],r["站位"],r["协同目标"]]=[float(r[k]) for k in ("只计本人击破","只计无动作支援","两项同时完成")]
    for r in rows(PUB/"official-paid-joint.csv.gz"):
        who=r["身份"];lv=int(r["等级"]);coord=(r["位置"],r["队形"],r["任务"])
        origin="Fighter" if who==source.SORROW else who
        old=joint[origin,lv,*coord];part=paid.share(who,root)
        if part:joint[who,lv,*coord]=[x+part*float(r[k]) for x,k in zip(old,("本人击破变化","被动支援变化","联合变化"),strict=True)]
    tasks=("普通验签","严格验签","明亮走廊","昏暗走廊","远地无树","远地配树")
    for lv in range(1,21):
        for who in sorted({*w.official,REF,FIXED}):
            original="Fighter" if who==source.SORROW else "Bard" if who==FIXED else who
            who_key=who if (who,lv,0,"箭阵","集中","齐射") in wards else original
            principal=panels.get((who,lv))
            if principal is None:
                common=panels["Bard",lv]
                principal=[common[1 if who==REF else 2],common[1],common[2]]
            if any(v is None for line in principal for axis in line for v in axis):raise ValueError((who,lv,"missing functional comparison"))
            ward=[list(wards[who_key,lv,locked,hz,pos,fire]) for hz,pos,fire in product(("箭阵","光耀"),("集中","分散"),("齐射","集火")) for locked in (0,1)]
            alarm=[alarms[who_key,lv,task,pos,i] for task in ("先攻","豁免","指定一人豁免") for pos in ("集中","分散") for i in range(4)]
            civil=[civic.get((who,lv,t),civic_before[original,lv,t]) for t in tasks]
            joints=[joint.get((who,lv,dist,pos,job),joint[original,lv,dist,pos,job])
                    for dist,pos,job in product(("近位","远位"),("集中","分散"),("三人先攻","三人豁免","关键一人豁免"))]
            w.shards[tier(lv)].execute(CTL_SQL,(0,w.actor(who),lv,0,*(encode(d) for d in (
                principal[0],ward,alarm,civil,joints,principal[1],principal[2])),sid))
    for f in (PUB/"official-ward.csv.gz",PUB/"official-alarms.csv.gz",PUB/"official-paid-ward.csv.gz",
              PUB/"official-paid-alarms.csv.gz",NOTES/"overall-score-trial/civil-levels.csv.gz",PUB/"official-paid-civil.csv.gz",
              NOTES/"overall-score-trial/joint-levels.csv.gz",PUB/"official-paid-joint.csv.gz"):w.evidence(f)


def officials(w):
    official_tests(w)
    # Joint on/off observations are imported by conditional() so the official
    # reference, the paid fixed Bard and the changed subject stay in one run.
