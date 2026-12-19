# 搬运、擒抱与出发清单

[玩家能看见的结果](../../docs/work-notes/2026-12-17-burden.md) · [逐场证据和复核表](../../docs/work-notes/adventure-policy-evidence/burden-20261217/) · [旧条件对照](life-trial.md)

这批是新版冒险日的局部重放，使用独立的执行包。保留历史回执，不更改正式权重和综合档位。新任务沿用[通用搬运判断](burden_move.mjs)和[实际装备](burden_sheets.py)，先根据场景绑定需要携带的物品、已使用的资源和能说明的动作，再比较同开场的普通替补。尚未接入的题不能直接引用本批分数。

## 谁带了什么

1. 读取 [2024 玩家手册起装](https://www.dndbeyond.com/sources/dnd/br-2024/character-classes)与本项目固定的 EFA 奇械师。普通本职用起装 A，敏捷战士用 B。把可选装备固定为一件具体物品，包含法师三磅法术书、德鲁伊的长棍法器和明确的一种乐器。除起装已含长袍的法师外，另购旅行服。未给未选背景发钱。按成套售价、重量记整个物资包，内部绳索、口粮等不再叠加。窃贼套组采用[装备表](https://www.dndbeyond.com/sources/dnd/br-2024/equipment)的 42 磅，原索引 47.5 磅另见山门的出发核对。
2. 普通替补、护卫、向导是项目设定的位置。分别给 125 GP 的普通装备预算，足以支付三种岗位各自的起装。普通替补力量 12、敏捷 14，明示中甲训练，不增添职业、专长或技能。起装买鳞甲、矛、匕首、短弓、20 支箭、箭袋、探索套组和旅行服。护卫力量 16，向导力量 12。护卫的盾牌与向导的盗贼工具按自己的清单核对。登记物品不自动开放攻击、工具熟练或施法资格。
3. 有原作限定或实际旅途中取得的物品先按原作。没有逐件历史的高等级入场，单独试用[高等级起装](https://www.dndbeyond.com/sources/dnd/br-2024/creating-a-character)的最低额外预算，5、11、17 级分别从 525、5,250、20,250 GP 起。须能在事前购买。以胸甲替换鳞甲时原甲不再随身，没有卖甲收入。未支配的预算不算已经背在身上的几万枚金币，也不能用于场内临时购物。余下起装现金以每 50 枚重一磅核算。山门另按出发账本共同采购，余款与物资包留在营地。
4. `travel` 带上整套物资。`cache` 要有可用的寄存点，整包留下，武器、法术书、防具和其他随身物保留。`scale` 比较能产生相同 AC 的较重中甲。三者都是事前安排。没有估计现实采用率。跨题移用时先查实际地点与来回时间。
5. `sheets.csv` 展示普通本职、替补及两名固定队友的逐级装备。对比栏只看原卡第一种配置的 AC。另查 `variants.csv`，从原始成长选择重新生成并核对完整人物卡指纹。卡面相同的不同成长顺序各保留自己的权重。不得从属性调整值反推出唯一力量值。`knownMinimumLb` 在普通装备外只加有明确重量的本职造物。没有重量依据时保留清单。只有在余量足以判定或补齐资料后，才可把相关结果送入重评。
6. 物品清单是装备假设的证据。需要施法才生效的防御另验实际支付。德鲁伊选择卫士才会从原初职能获得中甲训练。术师的额外戏法与智力检定加值不能和卫士的训练一起领取。圣武士的本次卡按防御战斗风格处理。职业起装和旧投影不合时标出差异，不静默改写旧发行。没有虚构新法术、书册、物品交易或同调记录。

## 怎么搬

[负重、擒抱和昏迷](https://www.dndbeyond.com/sources/dnd/br-2024/rules-glossary)分别适用。场内的同伴按中型处理。四个位置的身体试验重量依次为 145、150、140、125 磅，不含装备。按百分之一磅记两人的物品、伤员身体和已占的载重，搬运者自己的体重不计入负重。搬运者能空出双手且没有超重时，可以原速背负伤员。手数要求、接应位置和拐角属于项目条件。在这批任务里，背负或抓起同伴都花一次主动作。选择擒抱时用一次攻击，主动放弃其余攻击。不得把这一简化推广成额外攻击失效。

- `normal` 为本轮确认的擒抱裁定。伤员昏迷、体型和距离允许，搬运者有一只空手时可尝试擒抱。昏迷者自动失败力量或敏捷豁免。移动该同体型伤员每尺再花一尺，疾走增加的移动同样付费。这个动作单按生物擒抱判断，不用普通货物的重量上限阻断它。搬运者本人原本就背不动的货物不能因此过关。
- `strict` 为严格负重对照。超过正常负重时速度最多五尺，双手可改拖拉，一只手只能按擒抱移动另付费用，超过最大拖拉重量则没有这条路。能否采取某个动作和会不会采取它各看一遍。工坊的常规组会优先急救难以立即带走的伤员。
- 接手、到达掩体、失去行动能力、伤员恢复或死亡后，重新检查位置和接触。已越线但伤势未稳的人仍要结算。三道题都保留原任务目标，独立报告本人、另三人和全队相对普通替补的生还净增，不把上述三个数字相加。

## 不同现场

- [1E 山门](burden_gate.py)重建开场补给。搬运者与伤员沿原通道的实测折线路径前进。若有擒抱或俯卧，两项移动费用各自增加。复用普通速度、原有决定、两批各 64 个开场，观察首次进攻。得到同伴可撤回的证据及被原队接走分别核算。后续被俘和长期寻找不自动补全。沿用最初的装备借用和起装替换条件。采购以已知山区、八天、能补水为限，替补以自己的探索套组参加。拆出的口粮和绳索在其他人处只计一次。
- [2A 街道](burden_street.py)对同一套实物登记核重。原物资借用中已有的物品不再重复发放。当地发的额外武器和材料包另列。弓、剑掉落与箭矢支出随当前保管人更新。未施放法师护甲时，法师用原生未着甲防御。保留之前两组各 16 个开场，144 秒记录一次，仍在活动且没有执行缺口时最长继续到 480 秒。固守、交战和动线没有重做整个镇子的剧情。
- [4D 工坊](burden_room.py)在两室开场前给法师一次实际施法选择。法师护甲需已准备、有材料包、空手和一环位，同一人先支付再入场。双法师不共用资源。六秒进场准备不挤占已约定的五轮窗口，进场后的回放记录以进入时刻为原点。护甲、手上装备和持盾 AC 分开核对。临时掉落在原处记账。沿用[上一轮工坊](life-trial.md)明确的转角、碰撞条件和对手，在现有 30 尺站位重放。只认实际路线上的三项交付。没有给未尝试的路线补发能力证明。
- [护盾术对照](burden_shield.py)只接入铁魔像自己回合的剑击。法术必须在法师本人的准备表里，触发时复核反应、空手和法术位。先判断命中，再选择反应，不向玩家披露之后的伤害或攻击。用实际施法权限和支付模块。效果持续到本人下回合开始，包含触发攻击。敌人只能在同室看得见、距离足够且可用反应和槽位时反制。另有魔契师为护盾术反制敌方反制的限定义务。保留铁魔像的魔法抗性与真实施法者 DC，施法被截断的人失去本次反应，被截断的法术不扣位。没有加入对其他法术的通用反应规划。
- 反应试验分别为 `hit` 只知道命中，`announced` 公开攻击总值和重击，`support` 只告诉命中并允许魔契师支援，`reserve` 敌人不在挥剑时反制因这次攻击而施展的法术。另用替补队单独核对保留反应且公开总值的情况。这里观测到的损益不代表哪种团风最常见。

## 如何复算

只用仓库中的回执时运行下列命令。完整复核还会按当前固定规则源和原选择重新生成普通装备与成长记录。

```bash
python -B -m strength.adventure.burden_report
python -B -m unittest discover -s tests -p test_adventure_burden.py -v
node tests/adventure-burden.test.mjs
```

从原人物卡重新开始时，先加载本项目固定的公开资源。每个试验都只写新建的外部目录。下方示例用四个不同物理核心。

```bash
export PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 UV_THREADPOOL_SIZE=1
root=$(mktemp -d /tmp/5r-burden.XXXXXXXX)
workers=4
python -B -m strength.adventure.burden_room "$root/initial" --legacy --workers "$workers"
python -B -m strength.adventure.burden_room "$root/observed" --workers "$workers"
python -B -m strength.adventure.burden_room "$root/fresh" --confirm --n 256 --workers "$workers"
python -B -m strength.adventure.burden_gate "$root/gate" --workers "$workers"
python -B -m strength.adventure.burden_street "$root/street" --workers "$workers"
python -B -m strength.adventure.burden_shield "$root/fresh" "$root/shield" --workers "$workers"
python -B -m strength.adventure.burden_shield "$root/fresh" "$root/reserve" --reserve --workers "$workers"
python -B -c 'import sys; from pathlib import Path; from strength.adventure.burden_shield import factor; root=Path(sys.argv[1]); factor(root/"fresh",root/"factor",int(sys.argv[2]))' "$root" "$workers"
python -B -m strength.adventure.burden_report --root "$root" --out "$root/out"
```

[逐项核对](burden_audit.py)检查出发状态、支出、轨迹、放下伤员、受到借机攻击而未能迈步、撤离与后续伤亡。[汇总](burden_report.py)还核对相同队友、同批开场和共同骰点。街道的两套量距完整配对，若固定五尺的路径、射程或范围自相矛盾，隔离整批并只采用已核验的交替量法。两边都错就停止，修好共同实现后再算。山门原定的连续折线和工坊的直线不按斜格切换。

工坊 `initial` 为保留旧急救判断的第一次执行。`observed` 用相同开场，只修正看见同伴已经救稳后不该再次稳定伤员的问题。`fresh` 是另一批 512 个开场。`reactions` 沿用这 512 个开场，其他三组不参与它的分母。表中 `returned` 为四人及时通过，`peerDeaths` 为其余三人的死亡人次，`shield` 为护盾术尝试，`paid` 为成功施放后的实际耗位次数。配对表的三个 Y 分别代表停柱、退路、压制本体，状态码顺序见 [4D 生还试算](life-trial.md)。
