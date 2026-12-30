# 玩家怎么选，评测怎么记

[结论与数字](../../docs/work-notes/2026-12-15-agency.md) · [适用判据](passage.md) · [量距与回退](grid.md)

## 接入顺序

先确定人物实际持有的资源、个人情报、能看到的危险和事先约定。队伍成员分别依当前合法选项行动。事后才看哪些承诺已经履行、哪些能力有同一状态下的完整重放作证。原队与替补各自执行。两边对外部信息和行动条件的要求相同，不要求交出相同的动作序列。

[4D 的决策程序](table_policy.mjs)不导入评分器、战斗裁判和随机数。输入按字段逐一检查。只有已认出本体且两室预先约好时，才允许另约开始轮次。未知目标对照中，11c 组不向身份未明的人出手。没有为这些情报虚设获取概率。13 室有人听见一柱停响便停止继续解除。最后一次尝试后仍可使用剩余移动。各轮优先处理可接触的伤员。单个患者优先用低环附赠动作治疗，多名患者才优先考虑范围治疗，较低成本办法仍在菜单内。无需拖行就能背走的队员可直接搬运。施法、搬运、反制、行动消耗与后续接应都由原执行器核准。

[执行计划](table_trials.py)含两个位置、第二席为牧师或同级普通替补、六个预先指定的计划。每个输入先完成所有实际行动，再另起完整重放，只有已登记的同一动作结算后才改变撤离选择。新加入的骰法也用于替补。十六个旧开场、两批各 32 个探索开场和四个封路开场都不参与最后确认。最后另取四批各 64 个种子。1,360 组输入共 8,160 条主路线，同一开场在不同条件下重复使用。起点仍为两室已经到达，未测进场率。

[结算程序](table_report.py)中 `respond` 是本片段的常规比较。`appointment` 和 `late` 分别等一轮和两轮，`hold` 在施法当轮不走，`checkFirst` 先尝试急救，`unknown` 缺少身份情报。使用 `confirmation` 查四批合计，`test1` 至 `test4` 分开查看。先前两批 `newA`、`newB` 和合计 `new` 仅为探索对照。不能将小计和总计再相加。

- [逐场结果](../../docs/work-notes/adventure-policy-evidence/agency-20261215/cases.csv)中 `delivered` 仅认实际越线，`verified` 还允许同一状态下的通行证明。`crew` 和 `payments` 分别是实际人员结局与队员支付法术位的笔数。伤员被带出不保证已脱险，晚到者也可能在后续得到救治。
- [换人表](../../docs/work-notes/adventure-policy-evidence/agency-20261215/net.csv)中 `bothWorse` 检查两队都退步而差值增大的情况。`referenceLossOnly` 表示原队未变而替补退步。`teamRisk` 与 `referenceRisk` 提醒该队能力分不降，但实际交付比较分或全员安全比例下降。标记只触发复核，不用于选计划，也不另增减分。
- [敌人反应](table_reserve.py)只记这个敌人本轮或前一轮实际尝试反制过的施法者。现场仍看得见对方、在反制距离内、对方还能行动、自己确实付得起，才放弃眼前的借机攻击。没有读取下一招。[因果核对](table_cause.py)比较同一个施法已经结算后的首个行动差别。两边已成功的，双方各自的完整重放必须能复现对方的实际结局。若先失手，随后谁挨打、谁有空接应或反制都可能不同，不能把后来两条路的成果拼在一起。
- [旧窗口的八例](table_shift.py)从旧版同回合共用骰序的异常记录中选出，只检查原因，不能反推发生率。[新版本](table_edition.py)让法柱检定按时刻、出手席位和目标另取骰。反制成功时仍不会有后续检定。参见[反应](https://www.dndbeyond.com/sources/dnd/br-2024/playing-the-game#Reactions)及[原工坊的反制和行动规则](workshop_exit.md)。

## 哪些骰要对齐

[入口清单](../../docs/work-notes/adventure-policy-evidence/draws-20261215/inventory.csv)按 23 个执行入口列出原程序实际调用。每个程序用自己的冷构建和独立进程运行原有检查。[观察程序](draw_observer.mjs)只在测试进程记录每个原生骰子对象的取数位置。返回原随机数，另在副本核对状态转移。`calls` 是取数次数，`streamsUsed` 是使用过的对象数，`multipleSites` 是在多处被调用的对象数。多个位置可能服务同一项规则。单个位置也可能反复承担不同任务。按名称取数的独立散列序列不经过这一观察口。

| 范围 | 已做的对照 | 没有据此放行的部分 |
| --- | --- | --- |
| 1C、2C、4B | [报警](draw_watch.py)、[搜查、记忆和交涉](draw_social.py)分别在同一后续场景重放。按真实任务、尝试号和本次骰序号配对。 | 如较早的选择实际改变了时间窗口、目击、站位或准备权限，仍按改变后的情况走。 |
| 2A、4A | [两张地图](draw_edition.py)按轮次、先攻位置、世界或个人骰序和已接入的动作与对象分别取数。另做一次无后果取骰的负对照和真实换人。 | `other` 只分开到本回合和本人的序列，未当成每个动作都已配对。 |
| 2D | 向导检定仍用[原来的岗位骰](harbor_rolls.mjs)。另查 4,252 条争夺和 4,608 条分队路线。对连续动作按[实际尝试次序](draw_strike.mjs)分别取骰。 | 只对原确认组的 128 个条件开场完整重走争夺与倒地后续，不把旧分队结果当成新版。 |
| 4D | 法柱与反制分开。两室、两种敌方反应、旧版反例和常规行动各自核验。 | 外围、其他传送通道、其余法术与不同构筑。 |
| 1A、1B、1D、1E、2B、2E、3A 至 3E、4C、4E | 重建并运行原有入口，记录实际耗骰位置。1E 已有[山路独立取骰](stone_tooth.mjs)。 | 仍需逐项改变一次无关行动，查角色换人、交付和结局。4E 从 17 级到 20 级分别验。 |

[负对照表](../../docs/work-notes/adventure-policy-evidence/draws-20261215/checks.csv)中的 `shared` 是原程序，`separate` 是分开取骰。每条各配一次负对照，先攻确定后、第一人行动前，额外取一个数，绝不交给角色或裁判作决定。[核验](draw_report.py)对齐全部普通记录，逐次重算已分开的随机数。额外取数本身除外，其余完整记录包括所走路径都要相同。[换人表](../../docs/work-notes/adventure-policy-evidence/draws-20261215/roles.csv)比较同一任务的净增向量，`named` 为已登记且双方都做过的同一尝试数，`shifted` 查第一次取数是否错位。`changedGoalNet` 只数原队、替补和各自的负对照均已结算时，任务成果差有无改变。不能把负对照的额外一次取数解释成真实玩家遇到问题的概率。

2A 的 `goals` 依次为北、南两批实际到达的存活平民人数、是否守住遗物、来路消息是否送达。4A 依次为巨龙存活且解缚、战场威胁解除、实际交接。观察上限、未判人员和明确阵亡分别记录。2D 仍按救人 65%、修复 35% 结算，平息海盗威胁单报。[比较表](../../docs/work-notes/adventure-policy-evidence/cove-draws-20261215/comparisons.csv)中 `watch` 与 `replication` 共享开场，`pairedVane` 与 `pairedPirates` 分别统计新旧程序均有明确结果的路线。新版第二次出手不再向后借用第一次的优势或劣势骰。两种量距在整批验收前均不进入正式发布。

## 集合点还能做什么

[2A 的接应程序](street_return.py)用本人看到的受伤同伴、敌人和行动条件判断。到集合点后最多主动折返接同伴一次，再以[另一组条件](street_residents.py)查是否能为仍可见的居民额外返回一次。只要有敌人重新进入视野，便不再沿用“眼前没有敌人”的接应决定。实际救治、追击、受伤和付款继续走原时钟。[负重](https://www.dndbeyond.com/sources/dnd/br-2024/rules-glossary#CarryingCapacity)计算包括携带物，不知道伤者何时自然苏醒。三个开场来自前面暴露问题的记录，只用于验证可行性。未覆盖双人协同搬运、收起手中装备、长时间等待和完整火势。有人已送达而其他人仍无结局时分别记录。

[整批量距与回退](grid.md)仍按固定 5 尺主条件、斜步 5 与 10 尺交替对照。核查所有位置、步费和作用范围。严重错误、同一规则内不一致或范围冲突时，隔离受影响的整批固定 5 尺结果，使用核验通过的交替组。两组都有问题就停下修复。两种规则导致的合理差异不触发回退。

## 复算

检查仓库里的记录，不生成新的角色评分。

```bash
python -B -m unittest discover -s tests -p test_adventure_agency.py
python -B -m unittest discover -s tests -p test_adventure_draw_controls.py
node --test-reporter=tap tests/adventure-agency.test.mjs
```

从锁定的子模块与项目输入冷构建，使用同步目录外的空目录。并发数不超过物理核心数。下列 `base` 是按[分队重放说明](split.md)生成的原争夺父目录，含 `release`、`extra`、`reference`。不要混用早于占位修正的旧包。

```bash
w=$(mktemp -d)
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=1 DND5R_SOURCE_ONLY_ROSTER=1 NODE_OPTIONS=--v8-pool-size=1
run_day () { python -B -m "strength.adventure.$1" "${@:2}"; }
run_day draw_inventory "$w/inventory" --workers 8
run_day draw_inventory "$w/inventory" --scan --workers 8
run_day draw_social "$w/social-final" --workers 8
run_day draw_watch "$w/ward"
run_day draw_trials "$w/dice" 4A --workers 8
run_day draw_trials "$w/dice" 2A --workers 8
run_day draw_report --generate "$w" "$w/draws"
run_day street_return "$w/dice" --workers 8
run_day street_residents "$w/dice" --workers 8
run_day street_report --generate "$w/dice" "$w/draws" "$w/street"
run_day draw_cove "$base" "$w/cove" --workers 8
run_day draw_cove_report --generate "$w/cove" "$w/cove-draws"
run_day table_trials "$w/table" --workers 8
run_day table_report --generate "$w/table" "$w/agency"
run_day table_reserve "$w/table" --workers 8
run_day table_cause --generate "$w/table" "$w/agency" "$w/reaction"
run_day table_shift --generate "$w/prior" "$w/window"
for study in draws street cove-draws agency reaction window
do
    diff -qr "$w/$study" "docs/work-notes/adventure-policy-evidence/$study-20261215"
done
```
