# 一次救援在哪里结束

[本次观测](../../docs/work-notes/2026-12-26-rescue-episode.md) · [首次脱险与持续护送](rescue-window.md) · [按行动付费的前置试验](road-checks.md)

## 哪些判断可以共用

[救援判定](rescue_episode.py)逐个核实同一路线上的每个受益人。先交给 [Rescue](rescue_window.py) 核实实际安全，再检查是否另有指定终点。救到一人以后，该人自愿回防的伤亡另记。剩下两人按各自的时间和救援机会继续，不能因为有一人在安全区就宣布全队成功。

| 观察到什么 | 此次目标如何处理 |
|---|---|
| 同一人已经满足安全条件，或明确要求的护送已经完成 | 保留在实际时点取得的成果。后来收集到的死亡记录不能覆盖这一条证据 |
| 原作直接判定目标落空，或实际期限已过 | 先复核此前是否已经办到，按原文判断最后一刻是否有效。对没有核过的前段仍留缺口 |
| 有行动能接上，包括已经安排且赶得上的接应 | 按先攻、资源和威胁继续行动。实际生效时点晚于期限的手段不算在内 |
| 当次救援确已中断，所有适用手段都已用尽或赶不上 | 这次没有救到人。没有死亡证据时，仍按安危未决记录 |
| 只有结算停点，或还有人、位置、时限、行动等没有核实 | 未决，保留上下界。不得删去这批开局或默认失败 |

`Episode.complete` 指当前时点以前的事实已经核实。每项 `Check` 说明核了谁、可能何时生效和依据。多人同属一个渠道时，须查完所有人才能给出该项的否定判断。实际救援中断需要独立依据。没有后援、不能自己恢复、无其他队员能回来、没有原作认可的整备机会都须在这条路线成立。任务期限只适用于明确规定的目标，不能借用另一项任务的时限。不同目标分开调用。价值份额另由 [OutcomeRule](outcome_shares.py) 处理。

## 本次具体采用的条件

- [山路](patrol_episode.py)限定原四人、三名民兵和已声明的后手。敌人仍然控制现场、全体死亡豁免都已结算、无人能行动，且未保有有效外援时，这条连续行动结束。原队若已传走，不能按上述情形关掉，先看[落地、救治和折返](../../docs/work-notes/2026-12-25-second-sortie.md)。本次没有把另外一条折返的结果拼回来。余下的撤离者、未确认的复活条件、守军反应及仍可回访的地点保留缺口。
- [原停点](interrupted_patrol.py)与[重新走位](patrol_support_runs.py)都从同一开局重放。地面组没有部署坐骑。另设一处后方等候区，按原队友优先分配一匹天界坐骑，预先用掉圣武士免槽施放的机会。主人仍活着且失能时，按其回合结束后的真实先后行动。若原停点略过了机会，下一轮从队首继续，绝不从治疗直接跳到主人的下一次行动。再次全倒时另取现场证据。
- 原地往返方案 `first` 要求全程无人占位，`alone` 另等到其他冒险者也无法出手。[新版路径](mount_passage.py)的 `cross` 允许通过友军占地，治疗位置和终点仍须空着。坐骑用撤离动作和一次附赠动作，计入整段移动和斜格。原路返回后仍只在后方等候。另一组 `stay` 回不去时允许停在合法的邻格。两种路线都只给一次治疗。没有预设停在前排一定安全。有人进入坐骑占地、范围效果或舞蹈可能波及时，整条受影响的观测留作待核，不能从中挑出成功的片段。
- [税站接续](paired_intervention.py)限定坐骑只支援山路。原来就没有这种部署或没有实际触发且无冲突的场次，逐条核对原始行动。发生治疗且无冲突的场次，从出发起重跑到能确认的终点。税站不另得坐骑、治疗、移动或额外行动。[交付核验](intervention_results.py)检查同一队原本分到的传讯石、接替者、会面、守候与实际交付。全队在山路已失去干预条件或原队全灭时，这次原队行动不能再交付。新成员加入、场外接应和另行出击按各自条件记录。
- [跨题检查](episode_examples.py)沿各自的旧记录复核。1A 检查护送见证。1B 只检查明确有两种后续的记录，次晨赠礼需要实际收到。2A 仅在袭击者已经离开的撤离路线检查苏醒、站立、避火及最后一段行走。2E 以第一次接触伤者为观察点。敌人靠近、看见、辨认和决定做什么各需依据。不同题的条数不相加。
- [分段复查](intervention_trials.py)仅改动税站内通过行动地址取骰的项目，沿用山路和旅途、后续未改址的随机输入。原骰为第一次，第二至第八次按重复编号隔离。每次核对进站前的生命、法术位、实物和去向。不同条件各用自己的入场状态。只改变有实际治疗且没有冲突的 `cross` 路线和同场无坐骑版本。没有改变行动的队伍给同一变化量零，未抵达一侧按原结果保留。以这里的固定起点观察波动，不能用来估计普遍发生率。

## 如何读数

[山路](../../docs/work-notes/patrol-episode-20261226/seats.csv)的 `rescued / ended / taskOpen` 按当次任务，`observed / dead / physicallyOpen` 按原现场记录，两组各为三倍开局数。发生干扰时，现场记录仅供查错，任务三个名额均保留未决。扩大核对范围时，`unknownIfExtra` 额外保留可能已有其他盟友的局面，只作警示。预备表上有法术无法证明现场已部署。

[交付](../../docs/work-notes/intervention-20261226/day.csv)的 `n` 是全部开局，`own` 是本队两种处理都能核实的开局，`common` 还要求替补的两种处理也能核实。后两项只表示没有这次指定的站位干扰。任务仍可未决。按山路三人共 25%、结盟并交付 75% 试算，救下一人占十二分之一，交付占十二分之九。对所有开局保留 `low` 和 `high`。检查更宽松的后续时看 `broad`。税站后续未决和伤亡缺口不能当作确定失败。相对替补的差用本队下限减替补上限、上限减下限。替补与自己逐场相减始终为零。

[波动表](../../docs/work-notes/intervention-stability-20261226/net.csv)只看同场确认值的变化。每行按 `matched12 − reference12 = paired12` 核实，三列分别是本队变化、替补变化和相对替补的变化。除以 `denominator`，乘 100 得到共同可核对照内的百分点。每人每次只算一个开局的相应份额。不同批次不重复累加。检查删去一个开局能否改变方向只用于诊断，不把它从样本中剔除。

## 复算

在带项目子模块的仓库根目录执行。复核已提交的结果无需原机器的工作缓存。

```bash
export PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
export PYTHONPATH="$PWD:$PWD/tests"
python -B -m unittest test_adventure_patrol_episode
python -B -m strength.adventure.intervention_stability
python -B -m strength.volunteer_choices
```

从头计算时，按[人物卡说明](field-kits.md)先准备 `$roles`，以下目录放在同步树外。默认一个工作进程，增加时限每个物理核心一个，最多 16 个。

```bash
set -eu
w=$(mktemp -d /tmp/5r-effort-XXXXXXXX)
export TMPDIR="$w" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
n=1
python -B -m strength.adventure.interrupted_patrol "$roles" "$w/break" "$n"
python -B -m strength.adventure.patrol_support_runs "$roles" "$w/walk" "$n"
python -B -m strength.adventure.patrol_episode_report "$w/break" "$w/walk" "$w/road"
python -B -m strength.adventure.paired_intervention "$roles" "$w/road" "$w/played" "$n"
python -B -m strength.adventure.intervention_results "$w/played" "$w/road" "$w/day"
python -B -m strength.adventure.intervention_trials "$roles" "$w/road" "$w/day" "$w/again" "$n"
python -B -m strength.adventure.intervention_stability "$w/again" "$w/road" "$w/day" "$w/check"
python -B -m strength.adventure.episode_examples "$w/scenes"
```
