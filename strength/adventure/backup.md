# 海湾的接应与分项结算

> 新一轮的主评条件见[伤员同行](shore.md)。此处保留当时的清醒同行对照。

[读结果](../../docs/work-notes/2026-12-15-backup.md) · [任务和接应记录](../../docs/work-notes/adventure-policy-evidence/backup-20261215/) · [改变信号](../../docs/work-notes/adventure-policy-evidence/backup-signal-20261215/) · [诗人尝试侦察](../../docs/work-notes/adventure-policy-evidence/backup-paths-20261215/)

## 先定分工，再由各人行动

沿用[上次海湾的角色、任务和同意规则](attempt.md)。法师或普通替补占第一席，另有护卫、诗人和向导。记录键 `wizard`、`cleric`、`warlock`、`rogue` 指这四个位置。村民获救占 65 分，入夜前带齐两枚宝石离开海湾并实际装好占 35 分。消除海盗威胁、生还与资源使用另列。这里的生还下界只认已经到达入口或回村的存活者，上界还包括没有确认死亡的人。

[接应约定](backup_order.mjs)在先遣队出发前确定。诗人带向导进巢。若角色已有足够的情报、准备了任意门且还能支付往返，就可以按下列约定行动。先遣队先回到入口时，取消尚未出发的接应。救人者在自己的先攻位置施法。前一轮靠另一种约定拿过的宝石、用过的法术和伤亡都不会搬过来。

| 记录名 | 留守者依据什么行动 |
| --- | --- |
| `stay` | 不派人接应，保留先遣队自己的返程。 |
| `observe` | 保持秘法眼，亲眼看到伤情才考虑出发。 |
| `overdue` | 留出正常取物和返回的时间。约定窗口过后仍无人回来，才在自己的回合出发。 |
| `standard` | 两种依据都接受，先有哪种就用哪种。它是本轮常规接应的候选。 |
| `cover` | 按原计划，在预定拉回宝石的阶段派法师跟进。不等洞内消息。 |
| `follow` | 有第二名能传送的人时直接带护卫跟进。这一组不预先给护卫变形。 |

项目把同行表态、查看宝堆、施放法师之手、控手并接物、施法返回各放在计划的一轮。第一次传送是零点，正常返回窗口包括第 24 秒。这是特定打法的时间预算。没有从伤亡曲线反推最有利的出发时刻。新场地应根据实际要执行的动作另定。

[现场代码](backup_edition.py)让法师在完成秘法眼的原有侦察后继续专注，或按原计划结束。维持观察时，眼留在有遮挡的入口，只看同伴所在的小片区域。不会听到声音，不会传递生命数值、死亡豁免或宝石位置。另查魔法黑暗、实际距离、施法时间和维持期限。观察者进入后结束观察。等在外面的法师会占自己的先攻位置，不会先承受洞里的攻击，也不会为黑龙额外创造一次传奇动作。

到场后沿用[原有接应动作](split.md)。法师进场要花一次任意门，回程另付。先检查落点有无人占用。乘客要清醒、能行动，能互相看见、相距不超过 5 尺，重新表示同意，返回时仍须满足条件。愿意带走的人倒地后不能沿用先前的同意。队内事先同意在队员倒下时交接任务物品。接应者可以接手物品、协助稳定伤者或自己撤离。此处没有给法师凭空加治疗法术。

## 两种情报与三类样本

- `earned` 沿用向导带回第一枚、法师实际换备和施放秘法眼、走过每一段并记录位移、告诉诗人的过程。替补队缺少这条侦察办法。
- `briefed` 由受助的镇长额外给两队同一落点。没有在本组中启动秘法眼，故不重复没有可用信号的观察组。这个安排仅作对照。
- `replication` 的 128 个和 `fresh` 的 64 个开场沿用此前样本。`confirmation` 是本次预先选定的 64 个新开场。各批均延续原来的向导条件，不代表随机跑团。另有 64 个新开场只用于比较两种观察信号。

[主批次](backup_trials.py)实际执行 7,168 条。两种量距每种各有 256 个开场。法师队在自行侦察时跑六种约定，得到落点时跑四种。替补队在两种情报下分别跑两人行动和允许第二对跟进。替补与护卫没有可用的任意门。逐场验证没有第二名施法者、没有接应行动且两种分工的战斗、传送和交付一致后，各种留守约定共用同开场的替补结果，不扩充样本数。

[信号对照](backup_signal.py)保留上述 256 个开场，再加 64 个开场。旧组只重跑变化的做法。新组分别执行不接应、看到伤情或超时、看到倒下或超时。两种量距共新增 896 条。这里对比的是同一法师的选择，不把另一次做法加进职业净增。

### 愿意同行要不要花动作

上述主批次和信号对照保留原先的保守条件，临场同意跟法师走要用一个主动作，最先表态的人占用唯一的预约名额。它们用于量出旧条件的影响。后续采用下面的修订。只在已重放的条件下比较，不能把改后收益倒填回没有重跑的路线。

1. [先只改动作成本](backup_consent.py)。按[2024 交流规则](https://www.dndbeyond.com/sources/dnd/br-2024/playing-the-game#Communicating)，在本人回合做一个对方能看见的手势，不花主动作、移动或物件互动。这里只测试已经相邻、可以彼此看见且清醒的乘客。仍沿用一人表态后不再接受第二人的旧限制。
2. [再允许分别表态](backup_handoff.py)。每人只能表态一次。真正施法时取仍然符合全部条件的人。若两人都合格，按表态先后选择。不能使用已倒地者在另一条路线中的行动。
3. [复核](backup_consent_report.py)同时查到场时间、实际动作、同行条件和每件物品。`action`、`gesture`、`open` 分别对应原主动作、简短手势但单一预约和简短手势且可分别表达意愿。`DownNearExit` 仅统计已经发生的法师独自返程中，五尺内至少有一名活着但为零生命、没有被暗幕魔兽附着的同伴。没有假设同意、负重、视线、治疗或最后脱险。它也没有统计另择时机的可能。

## 读表时怎样处理空白

[分项结算](attempt_resolution.py)保留原任务权重。逐项目标判断如下。

| 字段值 | 含义 |
| --- | --- |
| `met` | 已实际完成。 |
| `failed` | 已逾有效时限、成果已不可取得，或[这次连续尝试](attempt.md)确已结束且必须再次行动才能完成。 |
| `withdrew` | 本次已进入龙巢，又实际选择撤回。海湾要求四人离开、走完返程并确认只装好一枚。不能据此断言没有其他打法。 |
| `missing` | 有能力或路径尚未实现，或程序只观察到这里。缺办法和缺记录分别写在原因栏。 |
| `open` | 仍有已识别的后续，例如入口处还有知情的任意门施法者。只够单程和足够往返分开记。 |

`cases.csv` 给出每支队伍的结果。只有已锁定的成果进入下界。没有走通的办法不发分。未决目标保留可能上限。`pairs.csv` 按同开场对照。`net.csv` 每组取完整分母。若本队为 [a, b]，替补为 [c, d]，则 `confirmed` 为 a − c，`participantRoom` 为 b − a，`referenceRoom` 为 d − c，净增在 [a − d, b − c]。原程序只照所走路线结算的范围另保留在 `routeLow` 与 `routeHigh`。这些界限没有拟合胜率。还不能把其中任何一个端点直接换成正式等级。

`groups.csv` 中 `passengers` 统计实际随法师传送回来的同伴，`extraPassengers` 排除不接应时也已回来的同一人。`scoutGain` 和 `scoutLoss` 对照两名先遣者各自有没有脱险。`rescuerDead` 数法师确认死亡的场次。`debits` 是法术位支出次数，含护盾术，不作环阶加权。改变分工时还需查护卫和法师各自的结果。不同对照的净增不能相加。

[现场复核](backup_audit.py)和[交战复核](backup_battle.py)检查第一枚物品、情报来源、可见信号、实际先攻、收支、落点、伤害、死亡豁免、乘客、村中安装及逐场对照。按[整批量距规则](grid.md)先跑固定 5 尺，再跑斜步 5、10 尺交替。只有空间冲突才触发回退。证据缺失不会切换量法。

## 诗人的两种替代办法

[替代施法](backup_scout.py)将两支队伍都放回向导带回第一枚宝石时。先让向导花六秒告诉诗人自己走过的路。诗人再分别对自己使用隐形术、变形术。相同开场的付款从相同的原始状态分开。两套量距、两支队伍、两个法术、64 个开场，共 512 次施法。实际执行到施法为止。**尚未取得龙巢坐标，也没有把原来秘法眼走过的路交给诗人。**

[条件表](backup_paths.py)核对 2024 规则数据。隐匿表只计算在入口全掩护处、满足躲藏前提时通过 DC 15 的概率。第二、三次尝试要求知道前次失败、仍有时间和安全条件。没有将它当成穿过全洞的概率。`exposure.csv` 只复查 B12 选定位置的盲视，按体型取最近占格，分别列全掩护、掩护不明和暴露。`initiative.csv` 用同类敌人共用一个先攻骰的规则穷举优势、正常、劣势的组合。平手单列。未决定哪方受突袭，也未把先动算作一定能通过。

## 复算

直接核对归档数据可运行以下命令。

```bash
python -B -m strength.adventure.backup_report
python -B -m strength.adventure.backup_signal_report
python -B -m strength.adventure.backup_paths
python -B -m strength.adventure.backup_consent_report
python -B -m unittest discover -s tests -p 'test_adventure_backup*.py'
node --v8-pool-size=1 --test-reporter=tap tests/adventure-backup.test.mjs
```

若要从头重跑，先照[连续尝试的复算方法](attempt.md#复算)准备 `lab` 下的 `extend` 目录。新目录应在同步目录外。并行数不超过可用物理核心数。

```bash
work=$(mktemp -d)
run_adventure_check() { module=$1; shift; python -B -m "strength.adventure.$module" "$@"; }
run_adventure_check backup_trials "$lab/extend" "$work/orders" --workers 8
run_adventure_check backup_report --generate "$work/orders" "$work/backup"
run_adventure_check backup_signal "$lab/extend" "$work/alerts" --workers 8
run_adventure_check backup_signal_report --generate "$work/alerts" "$work/backup-signal"
run_adventure_check backup_scout "$lab/extend" "$work/scout" --workers 8
run_adventure_check backup_paths --generate "$work/scout" "$work/backup-paths"
run_adventure_check backup_consent "$lab/extend" "$work/gesture" --workers 8
run_adventure_check backup_handoff "$lab/extend" "$work/handoff" --workers 8
run_adventure_check backup_consent_report --generate "$work/gesture" "$work/handoff" "$work/backup-consent"
for report in backup backup-signal backup-paths backup-consent
do
    diff -qr "$work/$report" "docs/work-notes/adventure-policy-evidence/$report-20261215"
done
```
