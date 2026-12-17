# 2D　从认出宝石到送回村里

[读结果](../../docs/work-notes/2026-12-17-placement.md) · [动作与汇总](../../docs/work-notes/adventure-policy-evidence/placement-20261217/) · [前一轮的进门时机](threshold.md) · [时限和交付条件](harbor.md)

## 哪些位置可以用格心

[位置和观察](placement_rule.mjs)分开处理三件事。裁判先放物品。角色看地形、样品、剩余移动和自己刚受过的伤，决定是否花动作比对。执行时才查实际位置、照明与遮挡。角色选动作时读不到物件坐标或下一轮的结果。[独立检查](placement_audit.py)以分数计算从观察格四角到物品的射线。能看到宝堆的一部分，不保证能看清宝石。

- 原文给了具体位置就用原位置。只确定了所在格，格内没说放在哪，主条件取格心。位置对照必须在同一格内。没有确定格子时返回尚未定位。隐藏物另走搜索流程。
- [龙巢地图与先前的选格](harbor.md)已经区分下层、坡脚和高台。本次选定 B13 下层宝堆的同一格，中心为 (150, 110, 0) 尺，边角对照向东、向南各偏 2.4 尺。格内偏移只改变看清物件的机会。取物者仍要进到该格，按原规则落地、取物、再起飞。原书没有指定这组坐标。
- [角色的判断](placement_room.js.inc)使用可见宝堆所在格的直线距离估计本轮是否来得及，不提前读取取物路径的实际花费。角色看过样品，认得入口和宝堆，还有动作，近期没有受伤且当前生命与临时生命之和高于自己见过的最高一段损失时，若剩余移动比直线距离短，先尝试比对再等自己的下回合。其他情况继续前进。此处是本题的一种决策，不能当成所有玩家的偏好。
- 从入口前一格和入口都看不见格心，向内一格能看到。查看一次花一个主要动作。看清以后不重复付费，没看清仍然消耗动作。步行者另查火把、敌方行动和手中物品。固定队原先的诗人落点不同，[还原旧记录](recognition_sources.py)后，重新核对了样品、施法、同行、落点、遮挡与比对动作，没有把他挪到猫头鹰的入口。

### 其他题怎么用

对照[二十道题的目标](../../docs/work-notes/2026-12-09-adventure-task-review.md)与[实际交付要求](passage_targets.json)，用以下顺序筛选。这里说明适用范围，未声称重跑了其余十九天。

| 有什么证据 | 例子 | 先检查什么 |
| --- | --- | --- |
| 已放在确定格的散物 | 2D 龙巢宝石，或其他现场已落地的任务物 | 能否看到实物，是否认得，是否能接近、腾手、拿走 |
| 只给出房间、容器或搜索条件 | 1B 补给、1C 卵、2D 的 B6 和 B8、3A 的定位资料 | 先处理入口、展柜、锁和明文搜索条件。未定格不补坐标。知道另有一张地图不能代替把资料带回 |
| 已被持有或发生转交 | 2A 遗物、2B 钥匙、2C 实物见证、2E 钥印、3D 材料、4A 晶体、4E 各章任务物 | 沿记录查每次持有人变化，掉落后才可能转为散物。不替持有人指定新地点 |
| 人员通行、消息或场地设施 | 1A、1D、1E、3B、3C、3E、4B、4C、4D | 人按占地、移动和信息结算，设施按实际范围、可触及部分及操作要求判定。不能把整个人、门洞或法柱抽成物品点 |

例如 [1E 山门](mountain_entry.md)仍要逐个确认队员和守军过线、行动及目击，[4D 分室](passage.md)仍要分别判断 11c 和 13 室的人知道什么。这条规则不能给失联的人提供位置，也不能把一室的消息直接交给另一室。

## 相同开场怎样接到不同后续

[生成输入](placement_trials.py)从 [前一轮](threshold_trials.py)恢复同一批人和开场。[归档](placement_archive.py)核验程序、请求摘要、逐批回复与所有分段。未到达决策点者沿用有摘要的早停记录，保留在分母。[汇总](placement_report.py)检查受影响的开场有没有漏跑。相同编号跨队员、路线和量距会重复，不能按回放条数估算独立样本量。

1. air、foot 分别让德鲁伊和两名普通替补尝试格心、边角。moon 只给有授予的 10 级月亮结社，格心条件下用一次[月光飞步](placement_moon.py)，分别在去程或回程使用。必须已经比对，仍有附赠动作和次数，30 尺内看得见且目标未被占据。逐次检查实际移动、对角步序、持有、临时生命和再次变形。
2. [掩护](placement_cover.py)修正后，alarm 重跑原本遇警的全部 14 条路线。以同一份冲突前记录替换首次齐射及后续。原始 air、moon 保留作复核输入。不能把首次齐射和修正后的接应拼接。其余追击从开始就用修正程序。
3. [酸池边](placement_exit.py)的 exit 和 window 从两次已知躲藏失败处继续。每次都过一轮，核对失去视线的追兵、充能、可用动作和下一步。只要自己已藏好就走。window 从约定会合时刻扣除按来路实走距离每轮飞 60 尺的时间，再看能试几次。剩余移动不用来换额外动作。
4. [倒地后](placement_revival.py)的 revive 仅重放 B12 飞返时首次倒地、确实能醒来并行动的情况。quiet 与 spores 分别让敌方停手或继续使用可用的孢子。复核坠落、毒、死亡豁免、敌方先后次序。起身 15 尺，再次变形花附赠动作，拾起掉落物花当轮免费交互，然后实际付起飞和离开占地的代价。无变形次数时先花真实的一环位使用荒野复苏。二次掉落不能沿用第一次捡回的结果。
5. [护卫接手](placement_relay.py)的 relay 与 ready 只改变何时收起撬棍。护卫先实际看见伤者，伤者稳定且手中有空位、能触及物品时才尝试捡起。这里按伤者重 160 磅、护卫合计负担 193 磅、负重上限 240 磅处理，属于特定负重假设。护卫带回稳定的伤者后，若两颗宝石分别在护卫与向导手里，另留一人陪护，两名携带者继续送件。分开核实出发、8,400 秒路程、两次实际安装。没有给留守者补上返村记录。
6. [岗哨](placement_witness.py)的 witness 只改已经发现返程猫头鹰时的识别条件。刺客须在自己的回合仍看得见它，花动作观察才认出有物品。其他守卫另查自己的视线、距离和实际收到的警报。鸟公开携物飞过时的目击不能用来解读玩家暗号。重放从当天开场执行，发现之前的记录须相同。
7. [返程站位](placement_pace.py)的 pace 在月光飞步去程组单测。剩下 5 至 30 尺、已疾走、在来路上看见大型敌人，且继续前进马上会进入其周围 10 尺并在里面结束移动时，允许提前停一次。10 尺是这一组采用的避让距离，角色不知道敌人的充能骰。close 只在同轮确有接近机会时让一名敌人主动上前，查占地、酸池、阻挡、40 尺移动与两击。[判定复核](placement_distance.py)从进入前的位置、可见目标与已付动作核对停步条件。

## 数据入口

| 文件 | 含义 |
| --- | --- |
| episodes.csv、walkers.csv、groups.csv | center 和 edge 是格心和格内偏置，in 和 out 是去程和回程飞步。installed 为两次躲藏失败即停止观察时已装回的数量，timed 包含改用会合时限的后续，watched 再计入哨兵看清即报警的对照。后两列均保留各自的倒地记录，不含首次倒地后单独试验的再起身。guide、guard 对应同批各自步行的交付，netGuide、netGuard 只与 installed 直接配对 |
| positions.csv | 7 个观察位置，每个位置看格内 25 个点。偏移用十分之一尺，rays 是能看到该点的观察格角数，不给各点分配概率 |
| falls.csv、wake.csv | 两种敌方反应与首次倒地的独立计算，前表的 paidEscape 只计当场已执行的逃生，后表是醒来以后真正执行的结果。不能用它替代龙巢内的倒地 |
| exits.csv、clock.csv | 原地两次失败后直接走、再试一次就走、按照会合钟尝试。direct、relay、ready 分别为原先不另捡宝石、迟腾手、早腾手。Split 指分批送件。marginIfSafe 仅计算假设能在岸上不受干扰地再等四小时后，距入夜还剩几秒，不是另一次成功 |
| sightings.csv | 已藏好但仍被发现的实际事件。每一行只与自身的原分支比较。不同分支不能相加 |
| movement.csv | 同一月亮结社进门开场各两条，in 用足移动，pace 允许停步。pursuit 开头的字段表示敌人主动追近。该表单列，使用两次躲藏的旧观察边界，stopped 表示仍有余地。不能拿这一表的成功补入其他路线 |
| summary.json | 来源、程序指纹、各批规模、量距决定与全部文件摘要。只有固定五尺内部出现真实空间冲突且交替量距全批通过，才切换整组。若交替也有冲突，先修复再复核 |

## 复核

从公开归档恢复每条记录并逐字节比对报表，无需本机缓存。

```bash
python -B -m strength.adventure.placement_report
python -B -m unittest discover -s tests -p test_adventure_placement.py
node --test-reporter=tap tests/adventure-placement.test.mjs
```

从头运行时先按[上轮说明](threshold.md)生成 edge、foot。将 prev 设为这两个目录的父目录，work 指向同步区外新建的空目录。已封存的输入选择表在重建报表时按真实触发条件复核。下面以单进程为例。

```bash
export PYTHONHASHSEED=1 DND5R_SOURCE_ONLY_ROSTER=1
for tag in air moon
do
  python -B -m strength.adventure.placement_trials "$prev/edge" "$work/$tag" --tag "$tag"
done
python -B -m strength.adventure.placement_trials "$prev/foot" "$work/foot" --tag foot
for tag in alarm exit window
do
  python -B -m strength.adventure.placement_exit "$prev/edge" "$work/$tag" --tag "$tag"
done
python -B -m strength.adventure.placement_revival "$prev/edge" "$work/revive"
for tag in relay ready
do
  python -B -m strength.adventure.placement_relay "$work/exit" "$work/$tag" --tag "$tag"
done
python -B -m strength.adventure.placement_witness "$prev/edge" "$work/witness"
for tag in pace close
do
  python -B -m strength.adventure.placement_pace "$prev/edge" "$work/$tag" --tag "$tag"
done
python -B -m strength.adventure.placement_report --generate "$work" "$work/report"
```
