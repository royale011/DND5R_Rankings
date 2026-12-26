# 海湾的侦察、伏击与步行撤离

> 后续见[本人回去与队友报告](wing.md)。这里保留未接续前的原记录。

[读结果与开场差异](../../docs/work-notes/2026-12-16-dens.md) · [证据目录](../../docs/work-notes/adventure-policy-evidence/dens-20261216/) · [上一段争夺](grasp.md) · [量距与回退](grid.md)

## 哪些条件由项目补充

场景来自 [《Dragon Delves》第七章](https://www.dndbeyond.com/sources/dnd/drde/chapter-7-before-the-storm)。[地图记录](dens_board.json)保存[原图](https://www.dndbeyond.com/attachments/12/98/cobblehook-cove-full-map.jpg)的摘要和本次需要的通道。格心每格 5 尺，向东、向南、向上为正。只处理这条路经过的区域。室内位置、可通行格、局部高度、石柱、警戒位置和追赶范围由项目取定，不能把任意未知坐标当成空地。

[逐格表](../../docs/work-notes/adventure-policy-evidence/dens-20261216/chart.csv)从宝堆侧的转角开始。2 为 B13 入口，21 至 30 为 B12 中央走廊的伏击段，32 至 39 涉过 B9，45 为有条件熄火的位置，51 进入 B6 方向的最后一段，66 经西门下到栈板下方的旧通道，132 到达岸边。路径方向可逆。飞行另计高度。视线与移动分别核实，能从一角看见，不保证身体能穿过。盲视仍要检查遮挡。举例说，原来秘法眼从 `[165,85,5]` 斜移到 `[160,90,5]` 时掠过石柱。新路线从 `[175,80,5]` 经 `[170,85,5]`、`[165,90,5]` 抵达原目标。两种量距分别花 15 和 20 尺，仍在同一次附赠动作内。

规则输入见[原版与中文条目](backup_paths.py)、[西门地形与岗哨](treasury_lane.py)和[本次核验](dens_report.py)。受试席位 `wizard` 可以是法师、野蛮人或普通替补。`warlock` 是诗人，`cleric` 是护卫，`rogue` 是向导。本轮只涉及固定诗人队，沿用 10 级实际角色的施法准备、火场支出、休息和第一次进洞。不能把不同开场或条件的扣费、伤员与物品组合使用。

## 每组从哪一步开始

| 记录 | 条数 | 固定条件与改动 |
| --- | ---: | --- |
| [trail](dens_trials.py) | 864 | 旧步行或西侧对照中，预备反应已经拿到宝石的 96 个条件，各试九种后续。保留在自己行动前失去机会的 6 个条件。 |
| [repair](dens_repair.py) | 979 | 重放此前实际使用秘法眼的 484 与 495 条记录。只替换转角与可见性，核对整个先后状态。 |
| [news](dens_news.py) | 768 | 两批各 32 个开场，不提供位移。法师观察后结束专注、继续观察但不说、继续观察并传话。分别让法师或护卫同行。 |
| [mirror](dens_mirror.py) | 320 | 对照上轮已有的 22 与 18 个折返开场。补测固定西侧，反过来打破黑翼的等距平局，再分别固定两侧或听报告。 |
| [entry](dens_entry.py) | 1,024 | 同样的两批开场，法师与普通替补各自的队友诗人都去试。向导报告后施法。没有传送坐标。变形、受突袭、B6 有专人盯守、隐形分别跑。 |
| [return](dens_return.py) | 312 | 上一组正常先攻中所有进入 B12 的猫头鹰，按两队各 25 与 27 次全部重放。守卫追踪、原地守候、诗人多看一格再退回三组。 |
| [split](dens_split.py) | 768 | 另取两批各 32 个开场，固定额外提供的路线、东侧乘客、预备夺取、同距时优先诗人。不加激励。两队各试三种分工。 |

同一行中出现两个数时依次为固定 5 尺与交替量距。每组保留两套原始结果，不能根据哪种得分高就换量法。任一组固定量距内部出现严重几何冲突，整批停用固定量距，前提是交替组通过。交替组也出错时一起停下检查。缺回执、缺路径或没有决策信号不能靠切换量法解决。

### 实体路线

[撤离](dens_walk.mjs)只在原队员、原场次、自己真正能行动时开始。接着算双方先攻、额外动作时机、生命、受伤后掉落、死亡豁免与交付。诗人如果能独自离开，仍要轮到自己并实际付款。带宝石的人走出海湾以后，要先确认第一颗的持有者。入夜前带齐后按原作平安返程，保留 8,400 秒路程和实际安装。没有瞬移到镇上的步行替身。

- `walk` 在前一段能收好撬棍就收好。B13 门边假设有一支能取走的火把，实际占手。优先脱离接触，火光照清下一小段后可在拐角熄火、躲藏。野蛮人在狂暴时可用原初学识以力量尝试隐匿。使用优势要核对当时还在狂暴。
- `late` 按旧时机收纳，东侧逐条对齐上一版停点。`hurry` 优先疾走。`close` 伏击者优先接近。`glow` 守卫看到光后专门盯路。`exposed` 亮着火把直接跑。`dark` 不假定有可带走的照明，前路未知时保留停点。`quiet` 去掉 B12 伏击。`separate` 在本表里只取消 B13 对持宝人的追赶。
- [两名伏击者](dens_foes.mjs)共掷先攻，按当前轮到的位置插入。不能补用已经错过的回合。各自按 60 尺盲视和遮挡更新位置，移动时查大体型占格。遇到活人时查孢子范围、豁免、中毒状态下的恢复限制、再充能和吸附。步行涉酸池每格多花 5 尺，进入和在其中开始回合分别结算。
- [途中岗哨](dens_guards.mjs)承接原先去检查门的人和开门状态。按能否看到、是否专门盯守、照明、声音与检定分别处理。这里只算守住房间和水池的响应，没有替海盗增加跨区追兵。发现与识破来意分别记。

[新的分路试验](dens_choice.mjs)中，`stay` 留下争取同行，`separate` 是能步行就走，`confirmed` 是事先约好看清同伴仍站立、身上没有暗幕魔兽才走。后两组都保留追兵。没有机会作选择时，三组记录应一致。选择之后，整条结果应与采用同一做法的对照一致。不能先读下一击再决定。有一次急救结束比诗人回岸晚 6 秒，按诗人的上次实际行动检查其回合，仍保留向导后来死亡的原始记录。

### 两种侦察

[法师](dens_news.mjs)先在 30 尺内核实秘法眼能看到握宝位置和两个备选格。传话要双方在场。试验把有效期限制在观察后的 12 秒内，还需没超过法术原有时限。施法前的约定实际花 6 秒。没有有效消息就按原约定。只有东侧够不到而西侧够得到时才换。消息只改变乘客格，不改动黑翼的行动。

[诗人](dens_inbound.mjs)先听向导说完，只得到向导走过的路。沿小径退到离开场地 65 尺处施法。在有遮蔽处尝试躲藏，只有自己知道失败才再试一次。猫头鹰只能按简单分工向北探索，不会替角色测绘。进入伏击段后终止探索移动。下一轮按各自先攻处理，平手由伏击者先动。若受突袭，诗人先攻取劣势。这两种都没有给伏击者额外一轮。低飞掠过酸池，飞越不会引发借机攻击，仍可能被孢子击中。第一次命中足以消耗猫头鹰的 1 点临时生命，余伤归本人。

[撤回](dens_home.mjs)只返回亲自站过并留空的岸边格。先飞到第 17 格能从一角看见入口，本格距岸 420 或 500 尺。再向前一格可以看见入口中心，却距岸 420 或 505 尺。多看一格的对照实际向前飞 5 尺，原路退 5 尺，按原回合余额支付。两名伏击者各自朝最后看见的位置追。重新看见才以诗人所在处为中心使用孢子。变形结束时重算剩余生命和下一次豁免。恢复原形后另付任意门。此处只证明侦察者能回来。尚没把这个印象直接换成下一次进场的许可。

## 读表和复算

[目录](../../docs/work-notes/adventure-policy-evidence/dens-20261216/)内各组同名 CSV 对应逐条记录，`-summary.csv` 是分组计数。先看 `cases` 和真正走到决策点的次数。空白表示没有走到这一步。未触发后续时，后续事件次数记零，不能当作没有人获救或整日失败。生还列只统计实际接续的那一部分，`safe` 记录已确认到达入口外或村内的存活者，`inside` 包括仍然活着和去向未决者，`dead` 只计已确认死亡。守卫与生还不另加权。`landing.csv` 按同一次折返比较落点，`paired.csv` 只对实际夺到的条件比较留守和离开。`division.csv` 以野蛮人队减普通替补队，`openDrop` 标出仍待处理的掉落。

[还原程序](dens_ledger.py)核对输入和程序摘要。数组保存引用，JSONL 保存去重后的实际状态。与此前相同的前缀从归档恢复，不能按表格行号拼接。核验包括[路径、遮挡与费用](dens_grid.py)、[守卫和持有者](dens_audit.py)、[侦察往返](dens_survey.py)以及[成对条件与输出](dens_report.py)。从仓库根目录直接核验公开记录即可，不依赖本机缓存。

```sh
python -B -m strength.adventure.dens_report
python -B -m unittest discover -s tests -p test_adventure_dens.py -v
node --test-reporter=tap tests/adventure-dens.test.mjs
```

从头运行前按[争夺](grasp.md#复算)和[入口](treasury.md#复算)准备两份同步目录外的工作区。下例的 `grasp` 指向含 `escape`、`field` 的目录，`treasury` 指向含 `carry` 的目录。示例使用八个物理核心。

```sh
set -eu
run=$(mktemp -d /tmp/dnd5r-dens.XXXXXXXX)
python -B -m strength.adventure.dens_trials "$grasp/escape" "$run/trail" --workers 8
python -B -m strength.adventure.dens_repair "$treasury/carry" "$run/repair" --workers 8
python -B -m strength.adventure.dens_news "$grasp/field" "$run/news" --workers 8
python -B -m strength.adventure.dens_mirror "$run/news" "$run/mirror" --workers 8
python -B -m strength.adventure.dens_entry "$grasp/field" "$run/entry" --workers 8
python -B -m strength.adventure.dens_return "$grasp/field" "$run/return" --workers 8
python -B -m strength.adventure.dens_split "$run/trail" "$run/split" --workers 8
python -B -m strength.adventure.dens_report --generate "$run" "$run/result"
diff -qr "$run/result" docs/work-notes/adventure-policy-evidence/dens-20261216
```
