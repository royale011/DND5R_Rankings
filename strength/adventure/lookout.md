# 2D 复算：守卫看到异常以后

[继续到实际搜索与接应](signal.md)。本页末尾的声音距离只代表有机会听见。

[读结果](../../docs/work-notes/2026-12-16-lookout.md) · [逐场回执](../../docs/work-notes/adventure-policy-evidence/lookout-20261216/) · [前次侦察](bearing.md) · [诗人的个人记忆](wing.md)

## 哪些信息能用

[原文指针和摘要](../../docs/work-notes/adventure-policy-evidence/lookout-20261216/sources.json)覆盖海湾的照明、海盗呼援、两个房间的人员、法术和时序。依据《城主指南》2024 第 23、28、34、42 页，探索中可用轮流行动和被动检定，实际进入战斗的时点由主持人判断。这里用已有的六秒回合核对先后。海盗看到一只动物时不自动打断正在进行的动作，先保留看到的地点和经过的方向。[原先的即时拦截和放行](bearing.md)仍保留。

1. 先接回向导实际走过的西门、开锁动静与走到藏宝间检查的守卫。检查者走回岗位需要时间。按项目通常分工，确有异常且到场查看过打开的门，留一回合传话和一回合施法。没有看见入侵者的守卫不能自动知道宝石被谁拿走。
2. [首次察觉](lookout_watch.mjs)沿用原来的隐藏检定。B2 听到动静后不把身份传给 B6。若隐藏已经结束，B6 仍要有视线。第 51 格是本项目采用的北侧亮暗交界，第 66 格是西门，第 67 格在门外，刺客能看见。第 68 格从 B6 各守卫的原位都看不见。沿[原图](https://www.dndbeyond.com/attachments/12/98/cobblehook-cove-full-map.jpg)扩展西门外经过的通道，去程、回程和拦截都使用同一格位。
3. [实际行动顺序](lookout_clock.py)按猫头鹰已经在移动时计算。从先攻低于它的人开始，再到下一轮先于它的人。相同种类共用先攻，平手按预先固定顺序，海盗先于侦察者，法师先于刺客。只有亲自观察到或听到同伴提示的人，才有相应的搜索、施法和追看机会。不能提前使用以后才会出现的行动。侦察者与 B12 的先攻另记。
4. 刺客能提醒附近同伴。只按已知位置接近，绕开桶和同伴，失去视线就检查最后见到的位置。西门被占时，从门口往回依次检查两个相邻格。第 65 格有人，第 64 格仍可能可达。初版有 35 条路线没找到替代站位。[补跑](lookout_reach.py)逐条验证到尝试接近前的经历相同。原记录不进入汇总，无需加权。若两次看见相似动物反向经过，十分钟内同一名观察者有机会再次观察时，可以据此呼援。没有声称它们一定是同一只动物。
5. 一名法师负责魔法检查。首次施放侦测魔法和查看可见目标的灵光分别占用动作。检查三十尺、视线和专注的十分钟时限。发现可疑灵光后可以呼援，不能读出法术列表或所属阵营。荒野形态是否足以显现灵光有不同解释，另将仅明确法术生效列作对照。
6. [呼援和撤回](lookout_edition.py)先扣除确认者和已经行动过的人。其他同伴只能从自己的位置行动。B6 呼援若明确指出猫头鹰，按《城主指南》第 34 页非常响的 2d6 × 50 尺计一次，沿门和走廊量到各听者。B2 在实际看到目标后才能从原位响应。没有给 B2 洞内实时坐标。另查正常音量和只在本地传话的情况。海盗的警报可能比听清具体指令传得更远，不能凭这张表给出发生率。
7. [替补的诗人](lookout_bard.py)仍要自己变形、解除形态、支付返程、实际记住目的地。变化师在明确呼援后解除专注，能用反应时支付护盾术，等到本人回合才用任意门。回岸后再检查是否需要治疗、能否改用秘法眼。完整视野和过期消息分别处理。两种德鲁伊计形态、专注、体力、重新躲藏、回报和后续实际交付。

## 预先声明的对照

| 名称 | 本组只改哪些条件 |
| --- | --- |
| usual | 直接通过，允许离岗，检查过藏宝间后可提前施法。看见灵光或同一名守卫再次观察到反向穿行才呼援。 |
| remain | 检查者留在岗位，仍可观察和施法。 |
| early、unprepared | 法师例行维持，或不因先前的门响准备。仍允许发现后施法。 |
| narrow | 荒野形态本身不显示灵光。仍检查行动无踪、变形术等正在生效的法术。 |
| search、at-post | 给行为判断最有利条件，每次实际能花动作观察后都决定拦截。后者只从岗位查看。 |
| local、voice | 警报只在 B6 有效，或按 2d6 × 10 尺向外传。 |
| local-search | 行为判断一律成功，呼援不传到 B2。 |
| approach、departure、pace | 去程在第 68 格、返程在第 50 格、两边都先结束移动，等下个回合再穿越。只适用于实际经过这一段的角色。 |
| pace-search | 两边都调整步速，并给行为判断最有利条件。 |

没有免费预备动作，没有在检定后挑较好的步速。刺客主动观察后一定识破只是上界。没有专门设计识破变形的统一 DC。这里不模拟整座海湾进入长期戒备、追出房间持续搜索或再次封锁道路。不能把这些局部反应外推到所有模组。

## 怎样读回执

[程序](lookout_report.py)从[索引](lookout_ledger.py)重建全部响应，按请求和结果摘要验收。六组共 3,075 条。决策对照复用开场，不能当作独立抽样。

| 组 | 条数 | 范围 |
| --- | ---: | --- |
| watch | 1,148 | 两种量距先前到达岗哨接触的 82 条路线各 14 种处理 |
| reach | 35 | 守卫接近位置被同伴挡住后的重放，逐条替代对应记录 |
| scouts | 968 | 同一批开场中其余实际飞过的侦察者，含没有被发现的步速对照 |
| bard | 564 | 普通替补和法师两队都由诗人侦察。只走去程，返程用任意门 |
| companions | 104 | 前一组其余实际飞过岗哨的诗人，也按预先调整的步速重放 |
| holdout | 256 | 普通德鲁伊两批新开场各 64 个，两套量距都跑。只做复核，不并入前面 64 个开场 |

- `cases.csv` 与 `windows.csv` 统计时取 `selected=1`。前者按路线给结果，后者一次观察一行。`which=1` 且 `side=inner` 表示此前从未在 B6 看见、此时从暗处飞来。再次看见要另算。持有信息的最后一格和侦察者结束移动的位置可以不同。
- `policies.csv` 和 `paired.csv` 分别按整组和同一开场比较。只取前两批同一组 64 个开场。没有进入这段侦察的沿用已验证的前序结果。没触发相应动作时复用真正走过的路线。`change` 是已确认安装的次数差，`gain` 与 `loss` 分开。两队都能接入龙巢阶段时，才给这段的安全与死亡人数差。`scoutDown` 包括侦察中在岗哨或 B12 倒下的情况，不代表死亡。
- `initiative.csv` 用三颗 d20 精确枚举。只说明刺客先通知法师、法师随后行动的时序机会。它没有给法师免费提供视线、施法或调查的成功率。
- [求援机会](lookout_relief.py)在 `signals.csv` 中另列。只检查第一次警报和德鲁伊随后自己的第一个行动回合。响度骰在移动前后共用。按[本人回合简短说话](https://www.dndbeyond.com/sources/dnd/br-2024/playing-the-game)与[荒野形态保留说话能力](https://www.dndbeyond.com/sources/dnd/br-2024/character-classes#Druid)检查。沿通道或只量直线是声音传播的两种假设。射程只作必要条件，没把听到声音判成看得见伤者、得知精确位置或可以完成救援。
- 两种量距分别验证。固定五尺内部若出现实质距离矛盾，整批切换到验证通过的交替量距。两套都不成立则先修正。缺少观测和付款证据不能通过换量距补齐。

## 复算

已有回执可直接运行 `python -B -m strength.adventure.lookout_report`。如要重新实跑，按[前一轮](bearing.md)准备外部的 `bearing` 和 `wing` 运行目录。这里用一台机器即可复算，各机器每物理核心至多用一个硬件线程。

```bash
set -eu
work=$(mktemp -d /tmp/dnd5r-lookout.XXXXXXXX)
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONHASHSEED=1
python -B -m strength.adventure.lookout_trials "$bearing/passage" "$work/watch" --workers 8
python -B -m strength.adventure.lookout_bard "$wing/bard" "$work/bard" --workers 8
python -B -m strength.adventure.lookout_reach "$bearing/passage" "$work/reach" --workers 8
python -B -m strength.adventure.lookout_pace "$bearing/passage" "$work/scouts" scouts --workers 8
python -B -m strength.adventure.lookout_pace "$wing/bard" "$work/companions" companions --workers 8
python -B -m strength.adventure.lookout_holdout "$bearing/passage" "$work/holdout" --workers 8
python -B -m strength.adventure.lookout_report --generate "$work" "$work/result"
diff -qr "$work/result" docs/work-notes/adventure-policy-evidence/lookout-20261216
```
