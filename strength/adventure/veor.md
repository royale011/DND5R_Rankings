# 4E 决战的裁定和生存代价

[操作记录与结论](../../docs/work-notes/2026-12-20-veor.md) · [配对表](../../docs/work-notes/veor-20261220/paired.csv) · [试算页](../../docs/weight-preview/chime.html) · [历史程序与来源](chime.md)

本次保留原先签收的程序。新执行包只在外部运行目录内组装。第 10 章从原表复核实际放逐和取得消息的记录。第 11 章沿用印记城起点，先跑严格规则，再对同一笔支付应用章节触发。只在 `VEoR / 4E / 20 / 11 / 51f` 选择后者。没有整日评级资格。

## 直接校验

在项目根目录，使用项目锁定的资源版本与运行环境。

```bash
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD:$PWD/tests"
python -B -m unittest test_veor test_chime test_continuity test_adventure_dismantle test_adventure_grid
node --v8-pool-size=1 tests/adventure-chime.test.mjs
python -B -m strength.chime_view
python -B tools/build_review_skill_bundles.py --check
```

## 从头重放

不要把执行包和原始逐回合记录写进同步目录。脚本使用物理核调度器，并发上限取可用物理核数与 16 中的较小值。下例使用一个工作进程，末尾比较两次独立汇总及项目中保存的结果。

```bash
set -eu
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD:$PWD/tests"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
d=$(mktemp -d /tmp/5r-veor.XXXXXXXX)
n=1
python -B -m strength.adventure.veor_trials "$d/fresh" "$n"
python -B -m strength.adventure.veor_targets "$d/fresh" "$n"
python -B -m strength.adventure.veor_results "$d/fresh" "$d/first"
python -B -m strength.adventure.veor_results "$d/fresh" "$d/second"
diff -qr "$d/first" "$d/second"
diff -qr "$d/first" docs/work-notes/veor-20261220
python -B -m strength.chime_view --output "$d/page.html"
cmp "$d/page.html" docs/weight-preview/chime.html
```

## 程序与记录如何对应

- [veor_trials.py](veor_trials.py)固定种子、探索顺序、敌方行动和策略。每个开场只走一条前段路径。旧批次保留 16 轮上限，新批次使用 24 轮。立即进场时，第 0 轮用来进入中央室。预见术要实际花一分钟和一个九环位。延期只影响法师和游荡者的入场，不能跳过自己所在区域的嗡鸣。
- [veor_choices.js.inc](veor_choices.js.inc)只用参与者能看到的情况。试探一轮无需抗性读数。三次与五次组按已宣布的消耗停手。警告组由自己还能行动、已到中央室且生命不超过一半的队员在自己回合发出约定信号。另有预先约定击昏后由法师尝试五次解离术的能力对照，不能与清醒时主动消耗抗性的策略混同。
- [veor_costs.js.inc](veor_costs.js.inc)在实际执行完成后读取进入决战和停止时的队员状态。已经敲钟时以实际支付动作结束前的角色状态为界，避免把同一秒内后续行动的伤亡挪到施法之前。伤害记录扣到零为止，死亡和能否恢复另查。未敲钟时以该路线停止为界。
- [veor_results.py](veor_results.py)复核[旧验收表](../../docs/work-notes/chime-20261220/audit.json)与原文指纹，逐项验证人物资源、按动作独立取骰、反制、传奇抗性、伤势、禁疗和停表。发生判法分歧时用 [chime_boundary.mjs](chime_boundary.mjs)另从头实跑并比较敲钟前的行动、时钟、队员、目标与付款。没有把抵抗后续状态覆盖成另一条分支的结果。
- [veor_targets.py](veor_targets.py)从实际进入决战的种子出发，重跑所选九套打法的完整行程。只在法师和诗人并列为可见、正生命值且最近的目标时，交换优先次序。它不改变先攻顺序，不能由这一次敏感性检查推定敌人的常规选敌概率。

## 策略名

| 记录 | 进攻前或进攻时 | 准备敲钟的条件 |
| --- | --- | --- |
| `plain`、`change` | 直接进攻，或先争取消耗五次抗性 | 目睹四次法杖命中，沿用旧版的伤害控制 |
| `knock`、`probe` | 直接进攻，或施压一轮 | 近战确实击昏 |
| `three`、`five` | 争取消耗三次或五次，至多五轮 | 同上 |
| `warn`、`parallel` | 听到危险信号就转攻，或让持杖人始终攻击 | 同上 |
| `prepared` | 先施放预见术，再尝试消耗五次 | 同上 |
| `sight`、`wait`、`cover` | 只用预见术、只推迟两人进场、两者都做 | 同上 |
| `rays`、`guarded` | 直接进攻，或同时用预见术与推迟入场 | 击昏后还要施放五次解离术，均假定目标选择抵抗 |

## 怎样读结果

[结果目录](../../docs/work-notes/veor-20261220)只保留表格与清单。原始记录可由上述命令重建，按 `audit.json` 中的运行摘要、程序指纹和各表校验值核对。原文和临时角色包不随表格发布。

- `summary.csv` 按打法、敌方行动和批次分组。`n` 是出发数，`entered` 才是决战数。`main` 和 `strict` 是两种口径的确认完成数，`stopped` 是严格抵抗使结局改变的场数。`used` 是敲钟数，`early` 是敲早的场数。`spent` 和 `empty` 在敲钟之前计算，分别为消耗的抗性次数与耗尽抗性的场数。`casts`、`counter` 只看试图逼出抗性的施法与反制，`high` 是六环以上的实际施法位支出，含预见术，不含单纯支付的拆解费用。
- `injured` 是有人降至零的场数，`losses` 是每场按角色去重的倒地人次，`fall` 包含同一人再次倒地。`dead` 是有人死亡的场数，`deaths` 是死亡人次，`wiped` 要四人确实死亡。`whole` 和 `intactStrict` 要相应目标已完成且无人死亡。无一项代表已全员脱险。`harm` 是队员实际被扣除的生命合计，`ticks` 是持续伤害触发次数，`active` 是停表时禁疗仍未解除的人次。
- `outcomes.csv.gz` 每对判法共用一行。`receipt` 标记判法分歧时核对的动作，`after` 标记其后同一时间点队员状态又有变化。首次死亡的相对时刻在 `firstDeath`，缺失表示在当前观察期内没有记录到死亡。没有进内室的行仅计入出发数。
- `paired.csv` 在同一条件下由 `baseline` 改为 `plan`。各列 `Added`、`Lost` 分开记录新增与失去的场数。`until` 是逐场较短观察时间的总和。`sharedOld`、`sharedNew` 只加总严格早于这道界线的伤害，`oldLoss`、`newLoss` 加总两条路线各自的全部已观察伤害。共同观察窗只用于核实差异出现的时间。
- `targets.csv` 按初始顺序和交换后的顺序列出各角色的倒地、死亡及遭到腐烂命运的次数。两行共享的 `gained`、`lost` 都按换序相对原顺序计算，只读一次。`history.csv` 单独核对禁疗修正前后的历史任务结果，两种判法共用一份敲钟前的禁疗记录。

本轮没有改变量距。第 19 级继续读取固定每格 5 尺与斜格交替 5、10 尺的配对验收。若出现重大距离、范围或同一地图口径不一致，仍按已有回退条件处理。中央室当前使用同一套简化距离，不能把它当成整座迷宫都通过了两套量距。
