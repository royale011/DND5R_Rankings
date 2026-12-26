# 黑龙的情报和第二次入场

黑翼取得宝石后的实际尝试见[持有物争夺](grasp.md)。

[结果与裁定依据](../../docs/work-notes/2026-12-16-vigil.md) · [上一次撤回](perch.md) · [逐场结果](../../docs/work-notes/adventure-policy-evidence/vigil-20261216/cases.csv) · [当时准备的法术](../../docs/work-notes/adventure-policy-evidence/vigil-access-20261216/)

## 起点

从火场开始重放[上一批](perch.md)中法师留守、诗人与向导先取物的路线。只续接归队而未取回第二颗的 273 条。保留先前装备、已付法术、先攻、伤势、声响和物品位置。两地共用时钟。第一次传回洞口以后，急救和守军行动可以发生在同一轮。由当前回合依次处理，不能额外赠送一轮。

洞外守卫未干扰会合、第二颗裸露、地形和驻守方式与上一批相同。旅途中未确定的后果仍然未确定。每组至多一次新入场，结算到装回、空手返回、没有可用落点或已无清醒的巢内行动者。后者要继续核对死亡豁免与稳定，不会自动获得救援。这里也没有把无法定位的队伍写作主动放弃。

## 各组测了什么

| 名称 | 行数 | 只改变哪些条件 |
| --- | ---: | --- |
| [main](vigil_trials.py) | 1,365 | 五种守宝方式分别跑同样的空手回撤。队员按自己得到的情报约好去回程 |
| [notices](vigil_notice.py) | 14 | 七次实际发生移位，遮去黑翼对后来移动的观察。各比一次按目击和读取真值 |
| [shared](vigil_partners.py) | 1,092 | 共同位移对照。法师与替补各试一遍陪同诗人、留在洞口 |
| [healed](vigil_prepare.py) | 1,092 | 上组在会合时允许生命不超过一半的诗人先花三环位自疗 |
| [contrast](vigil_contrast.py) | 546 | 上组的双人路线。黑翼见过具体物品时只看守，未见时优先保住上次拿来的宝石。两种改动各自与原条件逐场比较，不能混成一个玩家选择率 |
| [quick](vigil_sprint.py) | 136 | 法师之手未把宝石拉回、全员清醒且无需留待急救，诗人回岸后按约定发信号。法师独自在下一回合入场 |
| [hands](vigil_hands.py) | 136 | 同样的信号，法师先在等候期间收好撬棍。收纳占上一个回合的物品互动，不能占用入场后捡宝石的机会 |

[额外 156 次准备核对](vigil_spells.py)只查 `hand`。取 `main/secure` 以及两队 `healed/pair` 的同一时点。比较[撤出记录、豁免 DC、准备栏与剩余传奇抗性](vigil_access.py)。程序栏位 `spells` 是实际准备的有环法术。`cantrips` 只列来源提供的戏法候选，不能用来证明已学会。旧执行编号 `warlock` 是诗人，`rogue` 是向导，`cleric` 是护卫，`wizard` 是被替换的位置。看实际职业用 `cls`。

## 怎么读数

- [判断依据](vigil_knowledge.mjs)与[敌方行动](vigil_response.mjs)分开。`secure` 按已见线索行动，知道具体物品后才尝试拿起。`watch` 去同一位置但不拿。`stay` 不移动。`suspect` 缺少具体线索时先查旧宝堆。`oracle` 直接用物品真值，仅供查错。移位对照只删一次观察，保留物理视野记录。实际取得物品必须另有持有权转移。
- [两地时钟](vigil_sequence.mjs)沿用先后顺序。法师留守时未入场，按同一开场原有的骰面加入。黑翼的飞行核对完整占格和每步斜移。没有在巢内的角色不会成为当地攻击对象。未接入新的搜索、藏匿和从持有者手里强取等行动。
- [双人折返](vigil_relay.mjs)按刚才所见而非后台真值选择目标。诗人记得亲眼辨认的宝堆，若自己曾将宝石拉到入口，按入口尝试。两人同意来回后，先动且有能力的队员可以接手。普通替补没有任意门，仍可取物、急救及应战。两人有机会脱离时优先回来，空手也一样。曾经暴露的动机、估计能否取回和是否值得出发尚未用作出发决策。
- [立即折返](vigil_sprint.mjs)只让法师使用已记录的入口位移，选择原来同行者的相邻落点。步行、借机攻击、捡取、随后受击、倒地掉落和回程单独记账。不能同一回合花两个法术位。短讯不能凭空提供完整坐标。
- [回执还原](vigil_ledger.py)从 `inputs.json` 核对程序、来源、任务次序和每批输入输出。各组同名 JSONL 一行对应量距、替补标记、接触、分组、开场、前段摘要、两个从零起的 `pool.jsonl` 行号。前一行还原首次撤回，后一行还原此后所有行动。重复使用同一状态不扩大开场数。
- [独立核对](vigil_audit.py)按先攻、视听、飞行、施法付款、传奇动作、物品交接与安装重新检查。两套量距按全部条件的并集复核，只在一边出现的接触不填零。固定 5 尺有实质矛盾时，隔离该批固定量距，只用通过核验的整批交替量距。交替量距有错也要停下复核。共用错误应先修正再重放。
- [报告](vigil_report.py)中 `summary.csv` 按接触条件拆分，`totals.csv` 用于对账。`cases.csv` 的 `safe` 为在洞口、村里或风向标处活着且能行动或已稳定的人次。`leftAlive` 留在巢内，`dead` 为已死亡。`paired.csv` 和 `net.csv` 按法师队减替补队计算。`pressure.csv` 单查改变黑翼选择的影响。`masked.csv` 和 `quick.csv` 对照漏看与先手。屏蔽观察时只要求读取真值的对照在观察清单之外完全相同。

## 复算

在仓库根目录校验公开材料，无须保留先前的运行目录。

```sh
python -B -m unittest discover -s tests -p test_adventure_vigil.py -v
node --test-reporter=tap tests/adventure-vigil.test.mjs
```

若要从头模拟，先按[交战复算](perch.md#复算)在同步目录外生成 `$work/base` 和 `$work/directions`。以下例子每个物理核心至多使用一个线程。

```sh
set -eu
trial=$(mktemp -d /tmp/dnd5r-vigil.XXXXXXXX)
proof=docs/work-notes/adventure-policy-evidence
python -B -m strength.adventure.vigil_trials "$work/base" "$trial/main" --workers 8
python -B -m strength.adventure.vigil_notice "$trial/main" "$trial/notices" --workers 8
python -B -m strength.adventure.vigil_sprint "$trial/main" "$trial/quick" --workers 8
python -B -m strength.adventure.vigil_hands "$trial/quick" "$trial/hands" --workers 8
python -B -m strength.adventure.vigil_partners "$work/directions" "$trial/shared" --workers 8
python -B -m strength.adventure.vigil_prepare "$trial/shared" "$trial/healed" --workers 8
python -B -m strength.adventure.vigil_contrast "$trial/healed" "$trial/contrast" --workers 8
python -B -m strength.adventure.vigil_report --generate "$trial" "$trial/verified"
diff -qr "$trial/verified" "$proof/vigil-20261216"
python -B -m strength.adventure.vigil_spells "$trial" "$trial/spells" --workers 8
python -B -m strength.adventure.vigil_access --generate "$trial/spells" "$trial/verified-spells"
diff -qr "$trial/verified-spells" "$proof/vigil-access-20261216"
```
