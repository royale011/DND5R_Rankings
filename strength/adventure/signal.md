# 2D 的求援、搜索和接应

[后续重放](tabletop.md)给岸边队员补上敌方警报、交战声，并分开比较桌上消息、主持方式和接应意愿。

[读结论](../../docs/work-notes/2026-12-16-signal.md) · [查回执](../../docs/work-notes/adventure-policy-evidence/signal-20261216/) · [接回前一段岗哨行动](lookout.md)

## 哪些信息已经传到了岸边

[模组与规则位置](../../docs/work-notes/adventure-policy-evidence/signal-20261216/sources.json)包含海湾、守卫、职业、法术与行动。依照 2024 [荒野形态](https://www.dndbeyond.com/sources/dnd/br-2024/character-classes#Druid)和[回合中交流](https://www.dndbeyond.com/sources/dnd/br-2024/playing-the-game)，德鲁伊可以在自己的回合发出简短信号。以下暗号、会合点、等候时限、声音沿路线传播和搜索终点属于本题设置。

1. 向导和队友先用六秒约定记录入口。向导实走 21 格，逐段记录位移。带着第一颗宝石回到岸边，四人都能参加时，用六秒交代会合点 B1、失联时限和接应者。B1 相对岸边的位移为向西 105 尺、向北 50 尺。事先同意由这位施法者在这次行动中接回原岸，与没有同意分开跑。
2. 侦察者遇警后，在自己仍有行动机会的首个回合发声。对照回合开头、移动结束和不发声。[声音记录](signal_hail.mjs)用同一组 2d6 × 50 尺，分别核对传播路径。项目约定的内容只有“到会合点接应”。不知道暗号的听者只听见动静。守卫自己在 B6 发出的警报另算。警报只传到本室时，B2 要有自己的依据才会针对这只猫头鹰行动。听懂后也不能追溯到更早的位置。
3. [接应决定](signal_messages.mjs)只读取约定、已经听到的内容和目击。最早在收到暗号六秒后轮到自己时出发。没收到则等约定后五分钟。人已回来就停。诗人能用任意门去实测的 B1。护卫或向导要走到那里。没有见到人时，沿已知路线往回找，最深到第 60 格。现场看得见的未隐藏伤者可被认出。门、拐角、视线分段和最后见到的位置都要核对。遇到已移动的伤者重新定位，不能直接读裁判保存的坐标。
4. [接应者](signal_party.mjs)按实际移动、起身、接触、拉人和施法机会行动。治疗真言要求看见，传送同行另验距离和同意。按[有环法术的支付限制](https://www.dndbeyond.com/sources/dnd/br-2024/spells#OneSpellwithaSpellSlotperTurn)核对每回合的法术位支出。普通队员能尝试医疗、稳定、拖带和撤回。各自继续死亡豁免，记录自行苏醒。此处按原岗哨留守、不主动攻击已经失能的人处理。没有模拟俘虏、后续处置和整座海湾的长期动员。
5. [现场](signal_scene.mjs)继续结算守卫与接应者的先攻、伤害、形态和专注。回岸后仍能亲口传回实测方位，才接入后续传送。诗人若曾改为给自己隐形，或已经失去专注，不能把旧效果算给向导。[补施](signal_reset.mjs)按原路走 65 尺，实际施法，核对声音再返回。核验给向导的目标、施法编号、时限和法术位。全员清醒回岸且确有接手者才继续这条送件路线。

## 怎样核对变化

- [组队](signal_crew.py)在开场就确定。固定队有护卫、诗人、向导。混合队将诗人换成普通替补，测试席也可以换成普通替补。两队的向导技能加值相同。法师保留隐形术时核对实际准备列表。短休换入秘法眼时，只能从已经掌握的法术选择，一次换掉一个已准备法术。行动无踪影响向导实际躲藏时的检定。离开光环不再给新检定加值，先前已经确定的隐藏 DC 仍保留。
- [门边视线](signal_sight.py)只改 B6 锁旁操作者所站一格是否被各守卫看见。开锁声音在相邻的锁上。原条件与按图核对视线都跑两套量距。没有把视线假设混入斜格的费用。固定五尺出现实质矛盾才整批切换到已通过的交替量距。两套都出错先修。缺资料不能通过切换解决。
- [接应方案](signal_trials.py)中，code 在移动后呼援，immediate 在移动前，missed 只等逾期，no-sortie 留守岸边。decoded 让有理解能力的敌方听者也懂暗号。room 和 room-decoded 把守卫自己的警报限在 B6，分别不给、给敌方暗号。first、last 将接应者的行动顺序移到侦察者紧前、紧后。walk 改为步行，no-assent 没有预先同意同行，cloak 可先给自己隐形，greater 可付三环治疗。混合队另试 guide 由向导接应。岗位、治疗与费用只在实际行动时生效。
- [有限搜索](signal_limit.py)只限制未看见人时可以走多远。lip 从第 111 格的会合点进入 B2 一格，corner 到棚屋拐角附近的第 100 格，covered-lip 由诗人尝试先隐形再进一格。到达后仍未发现目标就用剩余移动折返。已经看见伤者可以继续接近。对照的远端第 60 格、两个近端观察点都是项目选定的模拟条件。
- [整组重放](signal_roster.py)和[门边对照](signal_gate.py)按每组 64 个开场预先决定。行动代价和成果保留在各自路线里。角色在 B12 承受的伤害、是否维持专注、回程再躲藏都可不同。仅当接应之前的实际经历相同时，才用一个角色的记录核对另一个角色。
- [独立核验](signal_audit.py)按行动编号、位置、先后和付款重建。原始记录按[索引](signal_ledger.py)保存，恢复时核对每页、请求与整批响应的摘要。每页解压上限 4 MiB。补施后的重放保留两个程序版本各自的开场日志摘要，逐项比较提交的行动与状态，只有通过才替换后半程。

## 复算

在仓库根目录运行 `python -B -m strength.adventure.signal_report` 可直接核对已提交的记录和汇总。重跑模拟前，按[上一轮](lookout.md)准备外部运行目录，将其路径放入 `lookout`。每个物理核心至多一个硬件线程。下面的目录均位于项目和同步目录之外。

```bash
set -eu
work=$(mktemp -d /tmp/dnd5r-signal.XXXXXXXX)
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONHASHSEED=1
for job in crew pressure sight
do
    python -B -m strength.adventure.signal_"$job" "$lookout/reach" "$work/$job" --workers 8
done
python -B -m strength.adventure.signal_trials "$work/crew" "$work/rescue" --workers 8
for job in roster gate restore
do
    python -B -m strength.adventure.signal_"$job" "$work/crew" "$work/$job" --workers 8
done
python -B -m strength.adventure.signal_report --generate "$work" "$work/release"
diff -qr "$work/release" docs/work-notes/adventure-policy-evidence/signal-20261216
```

复用同一套规则资料、Node、Python 和压缩库。不同版本的压缩字节可能变化，先核对各程序的输入、输出摘要和表格内容。不能把多次对照合并成独立开场。单独查表见[结果说明](../../docs/work-notes/2026-12-16-signal.md)。
