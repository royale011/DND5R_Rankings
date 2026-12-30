# 复算山路救援的撤离时机

[切换时机、交涉与十三级路线](../../docs/weight-preview/lifeline.html) · [实测与判断](../../docs/work-notes/2026-12-20-lifeline.md) · [评审规范](../../.codex/skills/official-dnd-ranking-review/references/module-reviews.md#还能不能再等一轮) · [源文及输入指纹](lifeline_sources.json)

## 从现有记录核验

这是民团救援的局部试验。没有改正式评分。需要已锁定的资料子模块。临时运行包、缓存和分批结果均放在同步目录外。只查已提交的数据可以运行下面几项。

```bash
export PYTHONPATH="$PWD:$PWD/tests" PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
python -B -m unittest test_lifeline test_relief test_timely test_secure test_adventure_grid
python -B -m strength.lifeline_view
python -B tools/build_review_skill_bundles.py --check
```

重新生成页面用 `python -B -m strength.lifeline_view --output docs/weight-preview/lifeline.html`。沿用项目预览中的公开名册名称，不读取其分数作为决策依据。

## 从角色卡重新开始

按[税站的输入步骤](relay_trials.md#复算)准备 `run` 数组和 `$w/health`。下列命令在仓库根目录依次运行。`workers` 取可用物理核心数和 16 中较小的值。保留上面的环境变量。全名册只有在运行代码的指纹一致时才可从原来的独立目录补跑。核准的结果目录必须是新目录。

```bash
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 NODE_OPTIONS=--v8-pool-size=1 UV_THREADPOOL_SIZE=1
t=$(mktemp -d /tmp/5r-window.XXXXXXXX)
args=( "${run[@]}" "$w/health" )
python -B -m strength.adventure.lifeline_trials panels "${args[@]}" "$t/panel" "$workers"
python -B -m strength.adventure.lifeline_follow "${args[@]}" "$t/panel" "$t/turns" "$workers"
python -B -m strength.adventure.lifeline_fresh "${args[@]}" "$t/fresh" "$workers"
python -B -m strength.adventure.lifeline_appeal "${args[@]}" "$t/fresh" "$t/appeal" "$workers"
python -B -m strength.adventure.lifeline_bank "${args[@]}" "$t/verified" "$workers"
python -B -m strength.adventure.lifeline_report "${args[@]}" "$t" "$t/main"
d=docs/work-notes/lifeline-20261220
diff -qr -x approach -x consent "$t/main" "$d"
python -B -m strength.adventure.closing_distance "${args[@]}" "$t/fresh" "$t/moving" "$workers"
python -B -m strength.adventure.closing_report "$t/moving" "$t/fresh" "$t/approach"
diff -qr "$t/approach" "$d/approach"
python -B -m strength.adventure.patrol_consent "${args[@]}" "$t/appeal" "$t/requests" "$workers"
python -B -m strength.adventure.patrol_ruling "$t" "$t/requests" "$t/consent"
diff -qr "$t/consent" "$d/consent"
```

## 什么可以影响当时的决定

- [局部判断](lifeline_choice.py)只接收决策时刻的证据。[观察](lifeline_sight.py)保留最近一次看清的伤害回合，按单个敌人对一个目标造成的最大可见生命值损失估计。对同一施法者，分别检查能在他之前到来的威胁。比较实际损失与生命值和临时生命之和。伤害估计可能被倒地、减伤和不同的目标选择改变，不能当作下一回合一定会损失的数值。
- 现场出现失能、多人半血或以下、或操作者本人半血且已见敌人造成伤害时，才开始评估。要有可见敌人、能确认四人位置的操作者和实际可用的退路。只有一个人能行动且看见眼前的威胁时也可撤。若有独立且来得及的备用施法者，或有办法救起能在危险前出手的队友，可以继续等。时序不明不能算已经赶得上。正式的先后仍由当轮实际行动结算。
- [集合路线](lifeline_map.py)优先避开可见拦截，再比能带走的已同意者与距离。三名民兵都愿意的对照需要确认都能听见、能理解。靠拢仍由每人用自己回合执行。半人马按全部四格判断视线与范围。新实现查每个落脚点，逐步保留交替斜行进度。能带走部分民兵时，余者继续原有战斗。
- [支付和落地](lifeline_trip.py)区分同一张卷轴与不同人物的七环位。角色亲自预备时先占用主动作，保留原有重要专注的角色不尝试。预备次数上限为这次交锋一次，是本题的搜索范围。触发约定为三名清醒、明确同意的民兵都已靠拢且有人刚结束移动，原队能一同离开。持有法术期间按受伤、失能、专注、竞争反应和下一回合开始处理。专注中断或时间耗尽没有退费。未用上的卷轴和法术位才带到税站。
- [放过这次机会](lifeline_play.py)固定第一个原队准备单独离开或带走部分民兵的决定。继续按原队策略作战，在原操作者下一回合结束前找第一条可用的传送路线，并从实际位置重新执行。之后恢复原有决策。若起初没撤走但战斗已打赢，单列清场。替补、原队、留下的民兵以同一口径重放。
- 及时脱险与整日状态分开。`delay.csv` 的 `operator` 是该轮没赶上且后来没有按清场归类，其中 `laterAfterNoOperator` 表示更晚传送成功。`recovered` 只算及时带回当时仍活着的人，`nextIntactHandoff` 是其中另一人接手的次数。`again` 与 `handoff` 不限于第一次窗口。伤亡和付费按实际情况，不能用这张表中的局部人数直接算职业净增。
- 量距核验见[判据](grid_policy.py)和[独立测距](lifeline_grid.py)。主条件固定斜格五尺，交替五／十尺另查。固定五尺内部发现重大、可复现的距离或范围矛盾，整批隔离并采用核验通过的交替量距。交替量距有问题时停止。尚未覆盖、检定失败、接应时机或不同尺子导致的结果差异各自处理。

## 记录与口径

[主验收表](../../docs/work-notes/lifeline-20261220/audit.json)登记原始输入、代码、列顺序、两种量距及结果指纹。旧开场为 915211、915229，复验为 932231、932239。新开场 938347、938359 用于独立核对敌人站位和沟通代价。全名册 762713、762721 另跑。每批 286 种三人搭档。开场号为批号乘一万加组序。共用队友和骰序，不能把所有路线当成独立团。

| 表 | 怎样读 |
| --- | --- |
| `openings.csv.gz`、`batches.csv.gz` | 位置 0 至 3。待评席由 `subject` 登记。三人搭档和两批记录均能单独核对。 |
| `actions.csv.gz`、`roster.csv.gz` | 各条件的完整分母。原队四人、本人、同伴三人、民兵三人及结盟分别比较。净增的分母与对象一致。上下界只反映未决人员的影响。 |
| `registry.csv`、`seats.csv.gz`、`shared.csv` | 逐开场校验。十六进制还原字节后按开场、验收表 `full.plans`、`full.fields` 排列。生命去向按原队或民兵各自的位掩码保存。共享表只证明列出的观察序列相同。 |
| `windows.csv.gz`、`delay.csv` | 第一次决定前的行动者、见过的威胁、下一次传送与最后结果。前者保留决定前证据的指纹。 |
| `control.csv`、`enemyTurns.csv.gz` | 先选出确因群体控制准备撤离的场次，再查等待时敌人实际施展、施法者受控或倒地的时点。 |
| `casting.csv`、`spells.csv.gz`、`confirmation.csv.gz`、`choices.csv.gz` | 每次实际预备、失去专注或反应、后续补救与是否由另一个人支付。 |
| `fresh.csv`、`approach/` | 仅用新开场验证能否从可见敌方站位判断危险。后者在原本会预备的同一时点增加敌人移动的检查，重新核对整组净增。 |
| `requests.csv.gz`、`consent.csv`、`consent/` | 每次影响动作、对象、距离、熟练与结果。子目录额外允许先靠拢再决定是否同行。 |
| `history.csv`、`opposite.csv.gz`、`comparisons.csv` | 顺次接入主试验、移动与靠拢对照。最后的累计数见 `consent/history.csv`。三个目录各自保留反向明细。`both` 查同一个反向关系能否在两批分开读时成立。 |

[原有及全名册策略](lifeline_trials.py)中 `stand` 坚持，`unanswered` 不默认民兵同意，`respond` 明确愿意后靠拢，`ready` 允许在先后有把握时预备。全名册的这四组仍采用最早的控制威胁判断。`last` 等到只剩一人有正生命值。`early` 提早警戒，`late` 愿意承担未知的先后，`unseen` 和 `declared` 对照没有先后信息与公开可见者顺序。`single`、`noCare` 分别忽略备用通路和及时治疗。`all` 不顺带只接部分民兵。`prepay` 放宽预备条件。只影响是否用这些办法，不把不同走法混成一个总分。

[新开场](lifeline_fresh.py)把已展示的范围控制与可能波及的同伴一起看。`decline`、`scene`、`hold` 对应未确认同意、明确愿意、再允许预备。另跑 `offer` 放宽预备、`protect` 预留反应。`defer`、`noDealWait` 放过眼前的机会。用 `broad`、`loss` 对照见过控制就警惕和只考虑伤害。敌人走近只在[追加重放](closing_distance.py)里检验，没有把这项追加条件倒灌进旧的全名册。

[交涉](lifeline_appeal.py)以 `scene` 的同意条件为参照，另设确实需要说服的场面。每人各自决定时，按实有角色卡的说服调整值和保底检定，一轮内一个人至多花一次主动作。小队不向同一人反复尝试同一请求。优先把机会给有把握、能及时出手且无眼前救治任务的人，另测有空的先开口。沟通范围沿用六十尺和可见，属于题目条件。只带走确认同意且在施法范围内的人。没有按角色出身猜测已学语言，尚未接入翻译、预先结交和其他社会资源。
