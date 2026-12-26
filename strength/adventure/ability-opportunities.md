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
