# 目标选择、物品接手与谈判机会的复算

[实测结论](../../docs/work-notes/2026-12-20-bell.md) · [切换场景](../../docs/weight-preview/bell.html) · [结果与检查清单](../../docs/work-notes/bell-20261220/progress.csv)

## 核实项目中的结果

在项目根目录使用锁定的子模块与原运行环境。仅复查结果无需保留临时目录。

```bash
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD:$PWD/tests"
python -B -m unittest test_bell test_ritual_attention test_veor test_chime test_adventure_grid
node --v8-pool-size=1 tests/adventure-bell.test.mjs
node --v8-pool-size=1 tests/adventure-attention.test.mjs
python -B -m strength.bell_view
python -B -m strength.attention_view
python -B tools/build_review_skill_bundles.py --check
```

## 从头重建

本轮只用 NERO-FLOW，每个物理核心至多一个计算线程。下例为 Bash，使用一个工作进程。并行时不能超过 16 和实际可用物理核心数中的较小值。每次新建外部工作目录。运行包、完整事件和工作副本均不放进同步目录。4E 前批可复用原先核实过的完整运行目录，不能只拿汇总表复建。

```bash
set -eu
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD:$PWD/tests"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
w=$(mktemp -d /tmp/5r-bell.XXXXXXXX)
n=1
python -B -m strength.adventure.ritual_trials "$w/previous" "$n"
python -B -m strength.adventure.ritual_pickup "$w/previous" "$n"
python -B -m strength.adventure.bell_trials "$w/previous" "$w/live" "$n"
python -B -m strength.adventure.bell_controls "$w/live" "$n"
python -B -m strength.adventure.bell_results "$w/previous" "$w/live" "$w/main"

python -B -m strength.adventure.fungi_parent "$w/source"
python -B -m strength.adventure.fungi_focus "$w/source/held" "$w/B6" "$n"
python -B -m strength.adventure.fungi_choices "$w/B6" "$w/cave"

python -B -m strength.adventure.field_window "$w/sites" "$n"
python -B -m strength.adventure.den_check "$w/sites" "$n"
python -B -m strength.adventure.field_records "$w/sites" "$w/field"

for f in "$w"/{main,cave,field}/*; do
  cmp "$f" "docs/work-notes/bell-20261220/${f##*/}"
done
python -B -m strength.adventure.bell_review "$w/ledger"
for f in "$w/ledger"/*; do
  cmp "$f" "docs/work-notes/bell-20261220/${f##*/}"
done
python -B -m strength.bell_view "$w/bell.html"
cmp "$w/bell.html" docs/weight-preview/bell.html
```

## 4E 的控制条件

[执行包](bell_episode.py)从[前批](attention.md)已经绑定的原队与替补队派生。保留物品、行动、短休、实际施法和伤势。两套玩家计划沿用 `sight` 预见术加近战击昏，和 `change` 五轮内试探抗性加法杖命中计数。只在第 11 章的中央室改变敌方选择。默认情报仍为 `observe`。有钟琴用途预警是 `chime`，两件用途都已知是 `both`。表中没有的组合没有实跑。

| 处理 | 模拟的行为 |
| --- | --- |
| `wait` | 按原条件选敌，不针对地上的物品行动 |
| `guard` | 确实能接近时靠近落点，无自动阻拦 |
| `take` | 按通常交互次数收起匕首，再拾取钟琴。回合开始时地上已有钟琴，可以改花主动作完成第二次交互 |
| `ready` | 同上，第一轮先空手，真正需要挥刀时再拔出 |
| `release` | 专项宽松裁定，假定松开匕首不额外消耗交互机会 |
| `focus` | 只改变攻击目标。有可见接应者就优先压制有事实依据的持杖威胁 |
| `switch` | 仅在无法立即收取且可见接应者仍可能拿到时转攻。按通常成本拾取 |
| `cautious`、`secure` | 分别把上述转攻和起初空手、允许免费松手配对 |
| `relay` | 同 `focus`，同时实际收取可及物品 |
| `-near` | 队友也可以在击昏前拾取身旁可见的钟琴，不让持杖人因此兼顾另一件物品 |

[敌方判断](bell_policy.mjs)只接收可见人物、当前能看到的手持物、已目击的威胁和自身剩余行动条件。接应距离是敌方预估。实际能否移动、拾取、敲钟仍须另算。[敌方回合](bell_turn.js.inc)逐次核对手和剩余移动。[物品交接](bell_custody.js.inc)通过原有场景账本转移保管权。收取一件东西不恢复次数。昏迷掉落按当时真实位置记录。仍未加入夺取手持物、把钟琴藏进包中、强制踢远和破坏物品的操作。

[独立检查](bell_check.py)从每次观察、支付和物品转移记录重新核实攻击对象、移动、预算、主人变更、真实施法与成功。原序和无预警两组在受影响条件下逐场核对旧程序。预警下 `switch` 的严格抗性另从开场重放，处理不同的地方再核付款前快照。法师之手只检验[下一次操控机会](bell_controls.py)，施法时让出整个动作。未设定重量、敌人收取成功或后续自动保护，在比较表中不给任务分。

- [汇总](../../docs/work-notes/bell-20261220/summary.csv)中 `n` 是实际决战次数，`won` 是确认完成，`death` 是有死亡的场次，`dead` 是死亡人次。`wonNoDeaths` 统计确认完成且无人死亡的场次，脱险需另外核实。`took`、`release`、`recaptured`、`kept` 分别为维克那拿到过、此后松手、他曾拿到而玩家最终完成、停表时仍由他持有的场次。最后一项不代表他此后永远持有。
- [逐席净增](../../docs/work-notes/bell-20261220/paired.csv)同时保留全部出发、各队进入决战和共同到场三种分母。只有 `both` 内的同一批开场用于配对相减。严格对照只在 `strictFull` 或 `strictRef` 非零时读取。
- [变化](../../docs/work-notes/bell-20261220/choices.csv)中 `own` 和 `ref` 是原队、替补队分别换条件后的变化，`net` 是二者之差。`repeat` 要两批和合看均属于相同变化类型。不能把这些多次使用相同开场的对照解释为独立玩家样本。

## 1B 的控制条件

[人物](fungi_parent.py)从既有来源与准备用正式构建器复建，核对三个版本与 3,200 条输入。三个条件都用相同的敌方独立骰序，按敌人、轮次、动作及具体骰子分开。若只看目标选择的影响，应在本批内比较。原来的整场日志不替换。角色行动仍可能在受伤和站位改变后分歧。

[选敌](fungi_aim.mjs)保留本例原来的连续距离与误差容限。先按原顺序，再只对距离平手取骰，最后允许龙兽在移动后重新选择吐息方向、火蛇在第一击打倒人物后重新检查尾击对象。已选方向仍然同样好时不为第二次随机而改变方向。吐息中仍计算盟友与倒地者，方向选择只数能行动的对手。火蛇只有在没有其他威胁的对应对照里才继续攻击倒地者。

[逐条检查](fungi_choices.py)还原距离、锥形覆盖和选敌骰面。全队从未一起失能时，停手组和继续攻击组共用该条实际历史。若最后一人正被第一击打倒，从是否继续尾击处分开。19,200 行是条件记录数。每种职业准备在每种护甲条件下各与原替补队逐项匹配，不能按配法条数给替补额外权重。收礼、交还、活着回到神殿和死亡分别看。

## 十个场景与 H6

[程序入口](field_edition_choices.py)核对旧程序内容后再生成子版本。仅在实际候选中运行[同等条件选人](field_picker.mjs)。原角色、原场景按同种子分别执行。1C 和 2B 分开保留常规行程以及多人在守卫面前的短接触，后者不外推整日分。2E 还处理了追赶首人和最近者的差别。3A 观察前 360 秒。3B 新旧选择组都使用付费起身，原程序抛出的移动不足没有折为失败。

[跨题记录](field_records.py)中 `ties` 统计遇到平手的开场数。`draws` 为去重后的选择请求数，可能包括待确认的行动。`state` 只看生命、死亡和法术位。`goal` 是所取目标记录变化，`definite` 是明确结果间变化，`open` 说明包含未决。3A 与 3B 未出现平手，保留为未验证分支。其他测试也不能替代全部入口和敌方战术的重放。

[人质答复](den_checkpoint.mjs)逐个核对拒绝和愿意交谈两条路径。原生步骤日志含答复后的整回合动作，不能拿拒绝后已经治疗的状态判断能否回应。先对齐回合前的历史，再用实际当回合死亡豁免和立即停在答复处的交涉路线确认行动能力。战败后进入观察期末时的生命值只用于检查恢复记录。没有把醒来自动解释为获释。

本轮没有改变几何定义。既有网格主条件为每格 5 尺，斜格交替 5、10 尺保留为对照。若出现实质性的距离或范围错误，按[原有规则](grid_policy.py)整批核验后回退。没有拿中央室的一维距离或菌洞的连续坐标代替整张地图的双量距核验。
