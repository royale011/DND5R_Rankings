# 接到情报以后，谁能实际动手

[本轮结果和限制](../../docs/work-notes/2026-12-23-handoff.md) · [逐场记录](../../docs/work-notes/handoff-20261223/receipts.csv.gz) · [程序和来源](../../docs/work-notes/handoff-20261223/evidence.json)

## 何时可以分工

先看原作把条件写给谁。允许协助的事，把知情者、实际操作人、持物人和最终接收人分别记下来。每次换人都要有一次可行的传达或交接，保留这段时间内发生的事。别人亲眼看见过什么，可以给角色一个行动理由。需要本人辨认、持有、施法或完成的部分，由接手者另行满足。替补队按同样条件重新分工。

- 3A 先核实游荡者查门、翻板和桶的记录。回营说明后，魔契师亲自调查。失败时有具体线索才尝试接触。视线、施法、30 尺距离、法师之手存续时间和目睹穿过影像缺一不可。观察到真桶的开口后，按实际动作开盖、取出一份地图、运回、阅读、交给向导。脚本中的目睹是本处的可见接触裁定，不能推到所有幻术。严格对照沿用同一开局的个人调查。只在实际试探的分支增加锁，试探完成前的记录逐条相同。见 [D33 的位置与计时](steading-roads.md)。
- 1C 的替补、13 个职业和两种三人同伴均为一级。第一组同伴是法师、牧师、战士，第二组是诗人、圣武士、游侠。个人对照由参评席独自搜查、取石、换物，仍需全队脱身。合作组按能用的检定加值、工具和位置分工。平手看开局与座位。队友能接手时允许小队逐人检查，同一人不因为读到了检定结果在同一面墙反复刷骰。两面墙有各自的观测位置和骰序。
- 1C 白天在 V13 查看展台一分钟，发现防护。DC 12 奥秘成功才知道锁门效果。暗门按一个动作、DC 12 察觉。V9 柜锁要求有盗贼工具，按敏捷及实际工具熟练计算。奇械师、游荡者使用这次选取的职业起始工具，另测无工具或由同伴带一套。看过展品的队员到 V9 比对，回去说明。闭馆后再开锁或砸柜，取石、交给接手者、到展台换物各自耗时。V13 的 DC 10 巧手失败仍然拿到蛋，锁门后可从各自所处一侧开锁或破门。必须确实交给接头人。剧情时限、两处暗门、守卫人数和展品见原作，入口、步行时间、守卫经过时点和可用退路沿用本项目的局部布置。旧记录中耗时五分钟的调查和安静开扣只作对照。
- 2E 先走完整的 [33 至 31 区限定路线](doomvault_approach.md)。入场说明包含门的用途。本组设定须再从 Phaia 和获救的 Kelson 取得对应内容，故第一趟路过 33 区时不能凭题目要求提前干扰黑门。传方法、递钥印、到门边、解除魔法提供限时优势、干扰、返程、再交钥印和后队实际开新门通行分开核验。黑门每次尝试按门和尝试序号取独立骰。有人倒地后先核对下次个人行动窗口，治疗不能自动拾回掉落物，也不退还错过的回合。再次出手的人要有自己的位置、资源与消息。
- 2E 比较两种处理 35 区的方式。消灭眼前军团成员后离开，或先继续打眼前仍站着的巨魔。巨魔倒地后可能再生。先把它打倒不保证从此安全。法师在门内侧维持通路时，按每人的实际动作撤离。允许追击时，巨魔须亲眼看到过门者，在门边、原侧无可见活动对手、六秒内有机会且能合法过门，才用 10 尺移动追入相邻的 32 区。白门重新激活就得有自己的可用钥印。后续没有授予隔门追踪能力。留守对照改变的只有是否跟过门。
- 32 区分别比较离开最初接战点和继续处理已出现的援军。预先设定不同倾向，未现身的敌人不会被提前选作目标。使用项目的六秒守军行动顺序、房间和路线，不能从这项结果推断所有先攻或任意格图的表现。暂未覆盖塑能法师等敌人的完整法术选择、其他房间、长期补员、替代情报、自由穿行、减员后重新组织远征或全队的职业能力。出现停点，只认已完成的部分。

## 如何看表

- [3A](../../docs/work-notes/handoff-20261223/casks.csv)中 `probe` 是 8 个开局与两种出征路线。另 3 个 `touch` 是早期条件重放。锁只在需额外试探的场次出现。时刻单位为秒。比较时用同一开局、同一路线的 `strict`。
- [1C](../../docs/work-notes/handoff-20261223/museum.csv)中 `wall` 采用原书检查，`1C` 保存旧题卡的条件。按相同开局、同伴、选择与替补配对。选择 `team=both`、`batch=both` 查看合计，其余为拆分，不能再加一次。已交付且脱离得 100，只脱离得 25。守卫接战尚未完成时，两项留空，各自未来的可能总分按 0 至 100 保留。净增下界取参评一侧下界减替补上界，上界反之。区间反映尚未完成的路线，没有抽样置信度含义。仅按确认交付数相减无法得出净分。替补与自己比的净增恒为零。
- [2E](../../docs/work-notes/handoff-20261223/vault.csv)中 `level=0` 汇总九、十级，`batch=both` 汇总两批开局。两处干扰各占 45，后队收件占 10。`both` 只计三项都确认的记录。尚未走通的路径不能用已确认下限替代整日得分。伤亡按[各自的停止时刻](../../docs/work-notes/handoff-20261223/stops.csv)列出，不能据此推算最终生还。保存了各人的位置、倒地、死亡豁免、治疗和掉落物的重新拾取。
- 2E 的 `2E`、`rescue`、`reserve` 用于核对原人物包的交接，后两者是按原结果选中的局部复核。`door`、`pursuit`、`equipped-*`、`aid-*` 是排查过程。旧包存在未接的倒地、共用战斗骰、缺少起始武器或戏法、敌方法术伤害和多重攻击结算问题。不得在版本间相减归因。看守军反应请只用 `guards` 的[同场比较](../../docs/work-notes/handoff-20261223/pairs.csv)。其中 `post` 留守，`chase` 追过门，`hold` 先在兵营迎战且允许追击，`hold-post` 迎战并留守。`defend-` 前缀表示队伍继续迎击眼前的庭院援军。`unassisted` 与 `chase` 只在途中抢救倒地者的决策上不同，保留平时照顾伤员和黑门旁的紧急处置。
- 分开保存两次行动引起的真实时差和无关掷骰。守军对同距目标的选择取决于开局、守军、已实施攻击的次数和这一击的序号。查询可选动作不改骰序。法术按施法者、目标和法术区分，攻击和伤害分开。守军连续攻击逐击扣血，目标倒下只考虑当时够得着的其他对手。各表只覆盖列明的策略和条件，不代表玩家选取率。

## 如果研究的是交涉和幸存者

先看[两种庭院走法最后的可比次数](../../docs/work-notes/urn-20261223/outcomes.csv)。每套决策都有 128 个相同开局。先处理原有敌人就继续走用 `chase`，有机会时继续迎击已现身的援军用 `defend-chase`。巨魔都可以在符合条件时追过门。`old` 保留三四环的后续限制，`self` 允许法师另选实际剩余的手段，`team` 还允许同伴在现场见到威胁时出手一次。没有向角色展示敌人的确切生命值。只在威胁仍可见、法师仍在场且能行动时，牧师或魔契师按当时的动作机会提供支援。

[交涉复核](../../docs/work-notes/negotiation-20261223/plans.csv)的 512 次运行包含 99 对没有进实验室的开局。进入实验室、伙伴赶到、开始交谈、同意交易和完成交接是不同事件。表内 `eligible` 指原先已走到交涉判断或黑门的记录，`entered` 包含先头进门后队友尚未跟上的情况。此表仍有抵门环节的中断。

[最后一次续跑](../../docs/work-notes/urn-20261223/continuations.csv)覆盖 11 条中断路线和 4 条未触发的对照。只有实际目睹队友化灰，才在这一局把他从过门名单中移除。仍处于麻痹中的队员必须等到恢复并实际走到门边。停战仍有效、同伴还在视野内、没有可见活动威胁、有剩余时间，才在原处等。每次按实际时间和原来的豁免结果继续，检查接应者和两处节点。原有限制组只复用到同一停点为止记录完全一致的续跑。后续切换决策时逐项比较各自的已确认交接次数和停点，不把不同版本当成多批样本。

## 重建与核验

在项目根目录运行。完整重建请使用同步目录外的空目录。以下示例使用 8 个物理核心，按机器下调。重跑时可沿用同一临时目录和通过校验的中间记录，汇总目标须另用新目录。

```bash
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1
python -B -m strength.adventure.after_urn
python -B -m strength.steading_choices
PYTHONPATH="$PWD:$PWD/tests" python -B -m unittest test_handoff_report test_bargain_report test_after_urn
node tests/adventure-handoff.test.mjs
```

从头重复采样时另执行以下步骤。

```bash
set -eu
work=$(mktemp -d /tmp/dnd5r-handoff.XXXXXXXX)
export TMPDIR="$work" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
root="$work/native"
mkdir "$root"
for module in handoff_cask gallery_trials gallery_conditions handoff_gates handoff_recover handoff_backup handoff_door handoff_follow
do
  python -B -m "strength.adventure.$module" "$root" 8
done
for mode in post chase hold
do
  python -B -m strength.adventure.handoff_arm "$root" 8 "$mode"
  python -B -m strength.adventure.handoff_aid "$root" 8 "$mode"
done
python -B -m strength.adventure.handoff_aid "$root" 8 unassisted
python -B -m strength.adventure.handoff_guard "$root" 8
python -B -m strength.adventure.handoff_report "$root" "$work/export"
cmp "$work/export/evidence.json" docs/work-notes/handoff-20261223/evidence.json
python -B -m strength.adventure.bargain_probe "$root" 8
python -B -m strength.adventure.bargain_report "$root" "$work/parley"
cmp "$work/parley/evidence.json" docs/work-notes/negotiation-20261223/evidence.json
python -B -m strength.adventure.after_urn run "$root" 8
python -B -m strength.adventure.after_urn publish "$root" "$work/urn"
cmp "$work/urn/evidence.json" docs/work-notes/urn-20261223/evidence.json
```

同一工具链内核对清单和逐行结果。压缩库变化时另查解压后的表。若出现固定斜格 5 尺无法自洽的移动、触及或范围，先隔离整批，按交替 5／10 尺重放并确认修复，再决定切换。本轮分别用实际空间坐标、房间连线和行动耗时，没有发现需要切换斜格的证据。
