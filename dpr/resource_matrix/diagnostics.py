"""Generate high-target two-round windows and named EX stress tests."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from .__main__ import write_csv
from .boundaries import checks
from .case_checks import knight_comparisons,peak_comparisons
from .engine import SEED
from .scoring import EX_MIN_SUCCESS_PROBABILITY
from .model import CASES,OUT
from .windows import windows


def publish_named(out):
    choices=checks()
    tagged=[]
    for row in choices:
        if row[2]=="斩首机制对照":label="机制对照"
        elif row[11]<EX_MIN_SUCCESS_PROBABILITY:label="未达单回合50%击杀率"
        elif row[1].startswith("泰拉斯奎"):label="受援预启动条件EX"
        else:label="通用物品条件EX"
        tagged.append([*row,label])
    write_csv(out/"named-targets.csv",["配置","实名目标","用途","巨化药水","预警术","神圣武器",
              "加速术","八环CME","攻击数或效果次数","原始伤害","有效削血","击杀概率_0至1","有效削血标准误","限制","条件复核"],tagged)
    return tagged


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,default=OUT)
    p.add_argument("--workers",type=int,default=5)
    p.add_argument("--samples",type=int,default=24576)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        futures=[pool.submit(windows,c,lv,768,a.samples,SEED) for c in CASES for lv in range(1,21)]
        rows=[row for f in futures for row in f.result()]
    write_csv(a.out/"burst-windows.csv",["职业","等级","距离","资源情形","冷启动两轮方案","高难目标HP",
              "首轮原始期望","第二轮原始期望","两轮原始均值","两轮有效均值","有效占比%","两轮击杀概率%",
              "有效DPR标准误","射程尺","动作资源"],rows)
    choices=publish_named(a.out)
    write_csv(a.out/"knight-actions.csv",["等级","单只CR","单只HP","口径","打法","原始总伤害","有效总伤害","整组削血%","全灭概率%","标准误","动作资源"],knight_comparisons())
    write_csv(a.out/"melee-peaks.csv",["案例","资源","目标麻痹","最高原始期望打法","原始单轮","有效削血","削血%","击杀概率%","有效伤害标准误","动作资源"],peak_comparisons())
    print(f"{len(rows)} two-round windows, {len(choices)} named checks, 2 comparison audits")


if __name__=="__main__":main()
