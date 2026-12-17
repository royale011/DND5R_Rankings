# 从目击队友到实际送回宝石

[研究记录](../../docs/work-notes/2026-12-17-rendezvous.md) · [接应数据](../../docs/work-notes/adventure-policy-evidence/harbour-20261217/) · [实体送件](../../docs/work-notes/adventure-policy-evidence/courier-20261217/)

两项试验都取 10 级的两批各 64 个开场。沿用[海湾侦察的队伍和资源](cavern.md)，每个开场分别按两套量距回放。地图用官方图 7.2，出处和摘要在 [dens_board.json](dens_board.json)。不把地图坐标、隐藏威胁、下次骰面或评分函数给角色。均非正式重评分。

## 接应

从进入岗哨冲突以前可能改变行动的 203 条分支出发，在每条上跑八种做法。先前的表现另列 before。没有冲突的开场仍保留在各组分母。不是从倒地或发生伤亡的场次倒选。程序核对火场、第一颗宝石、施法者、到岗哨为止的通道、动作、目击和接敌状态，与同一开场的原记录逐项对照。

| policy | 具体决定 |
| --- | --- |
| wall | 只补 B4 厨房墙，仍在会合点内侧看一格，看到人移动就折返 |
| bend | 无掩护时最多沿已知通道走到第一个转弯。原有隐蔽搜索仍看自己的资源和约定 |
| pursue | 在这段看到队友尚在险区且有刚收到的求援或亲眼见到的攻击，可以再观察。重新目击倒地时尝试接近 |
| aid | 同样先观察。再次看到倒地时，如果预计本轮不能及时干预就撤回 |
| ready | 初次就看见伤者也要算本轮剩余的移动、主动作、附赠动作、支付、距离和可见性 |
| reserve | 在 ready 的基础上，规划治愈真言时再留出退回会合点的移动，对隐蔽接近另作判断 |
| covered | 已经有隐形掩护时允许多规划一轮。核对已见路线、已付法术位、本轮能到的地方和下轮仍可用的能力。重新看见人再行动 |
| corner | 采用 covered 的决策，按《城主指南》第 45 页核对 B2 通道中与宿舍、厨房有关的格角视线和掩护。用作本次页面的主条件 |

第 110 格不再提供隔墙视线。B1 约定点是第 111 格。无额外线索时，转弯处的观察以第 106 格为止，这个范围由路径形状预先限定。遭遇、出发、先前传送、看见移动者、听到新请求、目击实际攻击、发现伤者、重新接触和确认通过分别记账。没有目击脱离不自动记遇难，看到通过也不代替实际回岸。contacts 表的 confirmed 只在新增观察中表示目击通过，scoutHome 和 helperHome 分别记真实去向。行动次数可在每一条压缩回放中复查。

地图遮挡修复同时适用于两套量距。用两栋建筑在图上的占格近似墙体。闭门墙体阻断视线，声音沿通道另算。墙脚、门缝、桶堆和站位仍有裁定空间。个人站在会合点只能知道实际听到或看到的消息。藏身于别处的同伴没有自动共享精确坐标。前一组的原位等待结果不追加进新结果。

## 混合队

[另一条出发前选择](courier_trials.py)从小镇火场运行，核对和上一版同一开场的第一颗宝石与队员状态。德鲁伊收好撬棍并比对样品。遇到伏击后正常连续行动，洞内保持安静，到了外侧岗哨仍能求援。在龙巢分开检查样品、辨认、降落、抓取、起飞、折返和掉落。进入 B13 沿用当前回合和先攻。新加入的敌人从可以行动的时机响应。不能从另一个开场借来撤离能力或免费进入龙巢。

- search 采用一次辨认动作。match 假设样品足以让人一眼认出。两组都要求目标松放且可见。按题卡把这件物品计为一磅。猫头鹰的负重、肢体和能否交互分别核对，不把搬运物件扩大为任意操作。本次没有测必须先恢复人形的处理。
- 650 条进入 B12 的路线在两个条件下分别重走。另有 82 条第一颗已回岸、侦察者未到 B12 的路线在前段重走一次，确认没有进入两种辨认办法的分歧。第一次拿取失败的开场直接保留原记录。普通替补队按自己的第一颗回岸名单重跑，不借用德鲁伊的到达率。
- 替补队分别试向导和护卫。working 是沿通道连续前进，watched 是岗哨见移动火光便起疑，bank 是过酸池前先停一步，match 也在岸边停步并允许直接认出。工作表中 cleric 和 rogue 是席位代号，各自实际角色为护卫和向导。paired 表按同一开场、同一辨认条件分别与两种岸边停步的尝试比较。看见岗哨、通道受阻、倒地和未验证的后续均单列。没有由单人抢运失败推出整队失败。
- 当敌人进入通道交界，按整个身体占格和相邻步扫过的格子检查。龙巢与通道的相交处使用图 7.2 的格子近似，不把龙巢外的低顶误加到 80 尺高的房间。先试每个可用的格角，再检查范围、目标中心和掩护。已跨过门槛的目标仍可能受击。追击限于本次入口一带，走过第 17 格后不再让龙巢的敌人追过弯道。其他房间的敌人照常行动。这个边界和原作要求敌人战斗至死是两件事。
- [重新检查追击路径](courier_replay.py)把原始移动的可行候选收紧。原先每个已选步骤仍然合法时，原有排序不变。受影响的 145 条全部重跑，另抽 32 条两套距离、角色、准备、批次和辨认方式都覆盖的对照。公开原始页保留查错线索，必须应用 clearance.json，不能直接汇总修正前的记录。校验器逐步比对第一次分歧，并检查未改动路线的行动回执。校验通过后的结果在 delivery 表。
- 未实测的接手、别的路线、追击超过本次边界、宝石落下后的再次争夺和失去行动能力后的后续不补成成功或死亡。delivery 的 down 是本次最后一次看到人物时处于零生命，不能当死亡人数。为展示确定完成的次数，installed 只计已实际装回。所有界面和汇总都保留了共同分母。

## 复算顺序

有仓库和相同的来源数据时，运行下面三个命令可离线核验，不需要访问网页。新增试验输出在两个独立证据目录中，旧目录可继续还原旧程序。

```bash
python -B -m strength.adventure.harbour_report
python -B -m strength.adventure.courier_report
python -B -m strength.weight_preview --check
```

要重新运行现场，先按[前一轮](cavern.md)取得 ordinary 工作目录，将该目录路径放入 `ordinary`。输出只放在同步目录外。各批按可用物理核心调节 workers，每个核心最多占一个硬件线程。

```bash
set -eu
work=$(mktemp -d /tmp/5r-rendezvous.XXXXXXXX)
export PYTHONHASHSEED=1 DND5R_SOURCE_ONLY_ROSTER=1
python -B -m strength.adventure.harbour_trials "$ordinary" "$work/watch" --workers 8
for mode in ready covered corner
do
    python -B -m strength.adventure.harbour_trials "$ordinary" "$work/$mode" --"$mode" --workers 8
done
python -B -m strength.adventure.harbour_report --generate "$work" "$work/harbour"
python -B -m strength.adventure.courier_trials "$ordinary" "$work/courier" --workers 8
python -B -m strength.adventure.courier_trials "$ordinary" "$work/outside" --early --workers 8
python -B -m strength.adventure.courier_walk "$ordinary" "$work/ground" --workers 8
python -B -m strength.adventure.courier_walk "$ordinary" "$work/bank" --bank --workers 8
python -B -m strength.adventure.courier_walk "$ordinary" "$work/match" --match --workers 8
python -B -m strength.adventure.courier_replay "$work/courier" "$work/clearance" --workers 8
python -B -m strength.adventure.courier_report --generate "$work" "$work/transport"
diff -qr "$work/harbour" docs/work-notes/adventure-policy-evidence/harbour-20261217
diff -qr "$work/transport" docs/work-notes/adventure-policy-evidence/courier-20261217
```
