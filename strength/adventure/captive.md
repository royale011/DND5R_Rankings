# 怎样复算 1A 的官道与岗哨

[裁定与结果](../../docs/work-notes/2026-12-21-captive.md) · [切换已跑条件](../../docs/weight-preview/captive.html) · [全部方向记录](../../docs/work-notes/captive-20261221/history-all.csv)

## 读哪一组

每队、每级 256 个开场，沿用井道复核的两批各 128 个种子。这里比较法师与同级普通替补占同一席的结果。牧师、魔契师、游荡者各有实际装备、准备和行动预算。一级对应原章，二级检验同阶变化。两把尺子用相同输入。除非固定五尺出现严重几何矛盾且另一套完整通过，否则保留固定五尺。若两套都有问题，先查共同原因。

- [同类怪物共用先攻](../../docs/work-notes/captive-20261221/order.json)是这批的主规则候选。读取 [group-teams.csv](../../docs/work-notes/captive-20261221/group-teams.csv)、[group-paired.csv](../../docs/work-notes/captive-20261221/group-paired.csv) 和 [group-effects.csv](../../docs/work-notes/captive-20261221/group-effects.csv)。带 `group-` 的行使用该规则。同行动条件下，角色各掷，敌人按同类和相同的先攻优劣势归组，使用本组首个成员原有的掷骰。每名敌人仍有独立回合。普通地精、地精老大、熊地精、狼、人质各自区分。
- [逐只先攻](../../docs/work-notes/captive-20261221/proof.json)保留此前的单独掷骰。另见[逃兵对照](../../docs/work-notes/captive-20261221/runner.json)。`ordinary` 在首个合格近战终结时留活口，`blunt` 限钝击且不换武器，`adapt` 在钝击限制下尝试临时钝器或徒手，`close` 主动接近。主动接近须认出马匹、四人能行动、可见敌人至多两名。临时钝器仅在目标已浴血时考虑，按力量、无熟练、1d4 结算。徒手改用攻击者自己的力量与熟练。只收一名俘虏。
- `able` 在只剩一个能战斗的地精时撤走，其他条件沿用只剩一名活着才撤的原文读法。默认逃兵回 H6，后缀 `-post` 表示留在外围，`-chief` 表示向克拉格报信后返回外围。后两种显式走完五英里。报信另按 300 尺去程、说话一轮、300 尺返回核对，时间为项目假设。没有让报信者在两个地方同时作战。旧版直接回 H6 的时间没有细拆洞口至 H6 的距离，核查限于其实际先到的本组开场。
- `unguided` 保持交涉，仍由队伍自行探路。`silent` 不交涉。`clear` 沿用清好陷阱的旧路线。后两项只在逐只先攻下保留。每名角色先核实自己的武器是否掉落。离开原位前实际捡取。交涉与施法从同一行动时钟支付。已持有的医疗包耗次数，不消耗医药骰。地点、施救者、伤员和尝试序号相同的战后医药检定共用同一颗骰子。
- [法术位选择](../../docs/work-notes/captive-20261221/cost.json)只改变法师在已留活口、四人均能行动、剩一个对手且在 60 尺内时的选择。实际施放冷冻射线，继续追踪命中、伤害、减速、后续开支。替补队没有这项法术选择。只在两路都到场时比较余量，送回次数包含全部开场。
- [H2 条件概率](../../docs/work-notes/captive-20261221/sentries.csv)从两队实际一级与二级人物读出隐匿修正和护甲。取所有先行者中的最低总值，再在这个共同难度下枚举三名守卫各自察觉。表中存精确分数。单独派游荡者、受测席跟游荡者、四人全上三种组织方式分别计算。`armor-control` 只关掉鳞甲隐匿劣势，用于解释差异。未给任何人免费换甲，也没有让未靠近者免费获得开场行动。

汇总里 `full` 与 `ref` 分别是法师队和替补队，`part` 的 `c`、`d` 对应两批开场，`all` 合并两批。`open` 是尚不能确认护送结局且有人可能继续的场数。`gain`、`loss` 只看同一开场哪一队单独确认送回。上下界把未决向两端放开。生还、死亡和安危未定以人次统计。重复用到同一开场不增加样本数，确认差也不是最终评分。

## 复算

先按[井道复算](well.md)完成当前版本。下列命令接着使用同一个同步目录外的 `w`、物理核心数 `n` 和 `run_adventure_module` 函数。若一次只核对现有产物，可直接跳到下一段。

```bash
run_adventure_module captive_runs "$w/home" "$w/road" "$n"
run_adventure_module captive_report "$w/home" "$w/road" "$w/road-results"
run_adventure_module captive_alarm "$w/road" "$w/runner" "$n"
run_adventure_module captive_signal "$w/road" "$w/runner" "$w/road-results"
run_adventure_module captive_initiative "$w/road" "$w/groups" "$n"
run_adventure_module captive_alarm "$w/groups" "$w/messages" "$n"
run_adventure_module captive_order "$w/road" "$w/groups" "$w/messages" "$w/road-results"
run_adventure_module captive_resource "$w/groups" "$w/reserve" "$n"
run_adventure_module captive_resource report "$w/groups" "$w/reserve" "$w/road-results"
diff -qr "$w/road-results" docs/work-notes/captive-20261221
```

脚本会在外部工作目录保留执行包、问卷与逐场记录。相同开场只在真能触发新选择时重放。未发生逃跑的场次不因改报信路线另建一场，仍在两队的分母中。保留项目内的来源指纹、程序摘要、逐例清单及汇总，均为条件试测。

```bash
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD:$PWD/tests"
python -B -m unittest test_captive test_well test_lane test_shaft test_crag test_adventure_grid
node --v8-pool-size=1 tests/adventure-captive.test.mjs
python -B -m strength.captive_view
python -B -m strength.well_view
python -B tools/build_review_skill_bundles.py --check
```
