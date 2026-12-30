# 能力的触发机会、实际支付与同场贡献

[剑客和两种保护手段](../../docs/work-notes/2026-12-26-ally-defense.md) · [七级矿洞](../../docs/work-notes/2026-12-26-mine-groups.md) · [前次核对](companions.md) · [历次方向](coordination.md)

## 用项目内的证据复算

以下命令从仓库根目录运行，需要公开规则子模块。报告不会写入发行成绩。角色与开局不变的条件对照不能作为新路线或新开局。

```bash
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1
python -B -m strength.adventure.protector_results
python -B -m strength.adventure.skirmish_report
python -B -m strength.adventure.rogue_results
python -B -m strength.adventure.mine_groups
python -B -m strength.adventure.benefit_review
python -B -m strength.road_overview
python -B -m strength.goldwarren_window
python -B -m unittest discover -s tests -p 'test_adventure_ally_defense.py'
python -B -m unittest discover -s tests -p 'test_adventure_goldwarren_teams.py'
python -B -m unittest discover -s tests -p 'test_adventure_benefit_review.py'
```

## 重新执行

按[人物输入](field-kits.md)准备角色目录，路径记为 `roles`。七级取其中的 hands 和 body，核对原来的 6,671 份双等级开场资料。十三级使用全部九个目录。每个工作进程限一个物理核，`n` 不超过可用物理核心数和 16。示例的输出都在同步目录之外。

```bash
w=$(mktemp -d /tmp/5r-roles-XXXXXXXX)
export TMPDIR="$w" PYTHONPATH="$PWD" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export NODE_OPTIONS=--v8-pool-size=1 UV_THREADPOOL_SIZE=1
n=1
python -B -m strength.adventure.protector_trials "$roles" "$w/first" "$n"
python -B -m strength.adventure.protector_results "$w/first" "$w/defense"
python -B -m strength.adventure.shield_witness "$roles"
python -B -m strength.adventure.skirmish_trials "$roles" "$w/melee" "$n"
python -B -m strength.adventure.skirmish_report "$w/melee" "$w/options" "$w/defense"
python -B -m strength.adventure.rogue_holdout "$roles" "$w/check" "$n"
python -B -m strength.adventure.rogue_results "$w/check" "$w/confirm"
python -B -m strength.adventure.mine_groups --write "$roles" "$w/mine"
python -B -m strength.adventure.mine_groups "$w/mine" "$roles"
python -B -m strength.adventure.benefit_review "$w/history"
```

最后一条读取已签收的历史表和工作树内的试算。比较新一轮之前，先验证复算与保存的原始记录和输入版本一致。公开页面仅取评分表里的名称，不从旧成绩计算新结果。

## 哪一项改变了结果

- [保护与起身](protectors.py)和[配对结果](protector_results.py)按开局编号、席位、配法、分工前库存和时钟签收。每个分工看到的起点相同，结局可以不同。通过椭圆门和脱离爆炸范围分别用身份集合验证，过门在撤出内，不能再相加。原始能力关闭时核对旧山路与整条巨像路线。普通替补另有后段凭据。名单与来源逐条核对。
- `firedStart` 按开局去重。每次发放反应、实际改变掷法、增加一次偷袭、免去一次借机攻击机会或支付起身费用都有触发条件。`paid` 是使用反应次数，`removed` 是进入承伤程序前实际扣下的伤害，包含可能由临时生命承受的部分。没有把减免量等同于保住的生命或人数。其他正在狂暴的受击者暂未处理减伤顺序。干扰以外的其他选择及组合和其他尚未接入的能力不计为已复核。
- [近战选择](skirmish.py)只在第一击检查。先看已知危险与通路，按相应量尺逐步付款，路上仍会触发未知陷阱或引发借机攻击。`overlap` 是原有偷袭已经生效，`duel` 是新增偷袭。`saved` 只表示遇到可以省下附赠动作的机会，`dash` 和 `leave` 分别记录确实花在疾走与撤离上的附赠动作。节约一次不保证有别的事可做。[独立复查](rogue_holdout.py)另换两批队友轮换次序和骰序，不借用探索组。两组均未用任务分数挑选动作。
- 三组分别核对 22,176、6,960、7,192 次税站交锋，包括每个已到站开局的首次交锋，不能相加当成独立样本。`road` 的 `first` 以三名巡逻队员分别脱险为准，`finish` 只数实际交石，确认部分为 `(8 × first + 9 × finish) ÷ (96 × n)`。`same` 和 `fast` 按实际交付数除以开局数。后续未决不折算成失败。原队安危独立验收。
- [矿洞](mine_rotation.py)使用察觉、说服、威吓、巧手、速度、附赠疾走资格与敏捷豁免。只有在技能、熟练、保底、行动机会和配法份额等同的范围才复用计算。80 组相同输入覆盖 566 个位置，含普通替补。各职业和三名队友的全部配法按签收的配法份额做笛卡儿积，先在同一组队内按原份额算完，再让 286 组各占一份。位置打平不读取后续巧手数值。
- [条件明细](../../docs/work-notes/mine-groups-20261226/routes.csv.gz)的 `take` 只给本人机会，`pass` 多一次及时接应，`returned` 要先被捡回并实见回收，`follow` 允许即时分工未果后仍有这次巧手机会。四者不相加。`direct`、`early`、`late`、`mixed` 分别对应四种条件下证据已足的拘押概率。`verified` 是可以及时补证时的概率。各列的 `Net` 比同组普通替补。`delay` 和 `withHelp` 以所有开局为分母，若只看成功的开局，再除以相应成功率。用原有听证程序复核 1,852 种条件和结果，原两种固定队 13,584 行逐一核对。该情境不包含从日初走到转盘的机会、交战成本、其余职业支援、无人有空接应时的改道或错过本次听证后的追查。
- [反向复核](benefit_review.py)读取各条件下本队与参照的前后四项。`known` 比较当时已确认量，`bounds` 另查未决部分能否改变方向。七级表内的概率是前提成立时的精确检定概率。两道十三级题的触发与后果按各自开局分开，不能把普通本职和非职业替补混用。历史表用作复核目录，各来源的次数有重复，不能用合计推断桌上频率。

## 先攻、抗性与井道

[先攻和伤害](../../docs/work-notes/2026-12-26-order-and-damage.md) · [用绳与下层回援](../../docs/work-notes/2026-12-26-line-priority.md) · [改变一项分工](../../docs/weight-preview/ropes.html)

基于同一版角色卡。两次先攻和各段交锋独立执行，限制特性只在现场生效。仅比较预先登记的两题和所列配法。分开统计检查、触发、扣减、改换行动、已完成目标以及离开危险区，不按触发数量给分。抗性抵掉的点数可能包含过量伤害。交付按实际到达终点查验，生还与任务仍分别记录。

在仓库根目录按已保存的材料检验。首次冷启动曾发现新建巨像程序和旧版山路程序同名。已恢复旧文件并改用 `carrier_*`，单独重验旧井道输入与新程序。脚本和模块导入的校验键使用同一文件名。

```bash
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD:$PWD/tests"
python -B -m strength.adventure.defense_review order
python -B -m strength.adventure.defense_review resistance
for check in initiative_impact carrier_review carrier_yield carrier_outcomes carrier_costs carrier_witness
do
    python -B -m "strength.adventure.$check" || exit 1
done
python -B -m strength.carrier_preview
python -B -m unittest test_adventure_damage_and_order test_adventure_rope_check test_shaft test_well
```

如需冷重放，沿用本页「重新执行」的角色目录和线程安排。以下每个输出目录首次执行时均应不存在，临时目录在项目和同步目录外。后续核验依赖项目里已核实的上游凭据。更换基础人物卡后，先重新审核适用条件。

```bash
w=$(mktemp -d)
n=1
python -B -m strength.adventure.initiative_arms "$roles" "$w/initiative" "$n"
python -B -m strength.adventure.typed_wards "$roles" "$w/wards" "$n"
python -B -m strength.adventure.defense_review order "$w/initiative" "$w/order"
python -B -m strength.adventure.defense_review resistance "$w/wards" "$w/resist"
python -B -m strength.adventure.initiative_segments "$roles" "$w/phase" "$w/order/cases.jsonl.xz" "$n"
python -B -m strength.adventure.initiative_impact "$w/phase" "$w/orderSummary" "$w/order"
python -B -m strength.adventure.carrier_line "$roles" "$w/line" "$n"
python -B -m strength.adventure.carrier_rolls "$roles" "$w/line" "$w/attempt" "$n"
python -B -m strength.adventure.carrier_review "$w/line" "$w/attempt" "$w/initial" "$w/order"
python -B -m strength.adventure.carrier_grip "$roles" "$w/visible" "$n"
python -B -m strength.adventure.carrier_yield "$w/visible" "$w/switch"
python -B -m strength.adventure.carrier_control "$roles" "$w/independent" "$n"
python -B -m strength.adventure.carrier_outcomes "$w/independent" "$w/check" "$w/switch"
python -B -m strength.adventure.carrier_return "$roles" "$w/return" "$n"
python -B -m strength.adventure.carrier_costs "$w/return" "$w/final"
python -B -m strength.adventure.carrier_witness "$roles"
```

- `same` 与 `fast` 分别用原来的取件安排与行动较快者优先。取件前的人物、装备、行动和位置有相同的现场凭据。取件后只按已有先攻顺序行动，执行时不会读取计分结果。可见动作发生变化才继续调整。角色未到某阶段时不重造该阶段。
- 攀爬的 `round` 按原来的轮次，`attempt` 为按本人实际尝试次数另抽的对照，`matched` 将第一轮原骰、第二轮原骰依次给同一个人的第一次、第二次尝试。连续从第一轮开始尝试时两者一致，缺轮时才需重放。抓凹槽另用独立事件，每人一次。不能用同一颗骰替代两人的检定。
- `base`、`give`、`hold`、`share` 依次为原顺序、原顺序加让绳、持件人优先、持件人优先加让绳。后两项并不保证一定换人。独立批使用 362191 和 362197。按每个开局的真实库存和对应队友、替补重放。没取件或顺序不变且无行动差异时可复用原过程。新一组的 `totals.csv` 每行按起始队数，`front` 是三项已确认结果中仍未被其他安排同时胜过的标志。它不决定正式排名，也没分配选择率。
- `additional.csv` 中 `complete` 只含实际补交付，`descent` 是其中要用到仍然牢固的下段绳索的子集，`blocked` 表示坠落通道被人占用，`upper` 标出仍有碎片在上层的记录。未取得碎片的来源另查，不能和上层合算。供给、动作、生命和过门各自核实。即便在同一开局也不能重领已救人员和已交物件。
- [两个开局](../../docs/work-notes/2026-12-26-line-witness.json)的 `queue` 记录初始持件人和行动顺位，`hit` 记录守卫的攻击编号、目标、伤害前后生命，`move` 与 `guards` 记录实际行动后谁占用绳子以及队伍状态。人员用 0 到 3 标识，`terminal` 依次为四人离场、仍有生命、稳定、死亡、实际过门和未进本区的身份集合，每项以四位掩码保存。
