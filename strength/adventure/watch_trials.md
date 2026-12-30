# 复算山路、接战距离和队友轮换

[实测结论](../../docs/work-notes/2026-12-19-lookout.md) · [逐段结果](../../docs/work-notes/lookout-20261219/stages.csv) · [轮换表](../../docs/work-notes/lookout-20261219/rotation.csv) · [三个个案](../../docs/work-notes/lookout-20261219/examples.json) · [来源](watch_sources.json)

本轮比较十三等级的十三张本职底盘与普通替补，检验同级队友能否改变结果。每条路线都按原有开场分布取卡。具名构筑、子职和跨等级名册需另行验证。没有写入正式分数。

## 从头重建

使用有公开数据和子模块的工作树。在仓库根目录按本机物理核心数设置并发，最多十六。运行包和中间文件从一开始就放在同步区外。若已有[上一轮](fort_trials.md)前八份通过检查的输入，可以从 run 数组继续。

```bash
set -eu
w=$(mktemp -d /tmp/5r-lookout.XXXXXXXX)
workers=8
export DND5R_SOURCE_ONLY_ROSTER=1
python -B -m strength.adventure.social_roster "$w/hands" "$workers"
python -B -m strength.adventure.inquiry_cards "$w/hands" "$w/body" "$workers"
python -B -m strength.adventure.tier_three_cards "$w/hands" "$w/casts" "$workers"
python -B -m strength.adventure.chapter_hands "$w/hands" "$w/party" "$workers"
python -B -m strength.adventure.militia_hands "$w/hands" "$w/prices" "$workers"
python -B -m strength.adventure.trail_cards "$w/hands" "$w/stock" "$workers"
python -B -m strength.adventure.station_cards "$w/hands" "$w/controls" "$workers"
python -B -m strength.adventure.fort_cards "$w/hands" "$w/arms" "$workers"
run=( "$w/hands" "$w/body" "$w/casts" "$w/party" "$w/prices" "$w/stock" "$w/controls" "$w/arms" )
python -B -m strength.adventure.watch_teams "${run[@]}" "$w/trios" "$workers"
for label in fixed approach stress
do
  python -B -m strength.adventure.watch_panels "$label" "${run[@]}" "$w/$label" "$workers"
done
python -B -m strength.adventure.watch_swap "${run[@]}" "$w/swap" "$workers"
python -B -m strength.adventure.watch_day "${run[@]}" "$w/day" "$workers"
python -B -m strength.adventure.watch_support "${run[@]}" "$w/day" "$w/variants" "$workers"
python -B -m strength.adventure.watch_pursuit "${run[@]}" "$w/day" "$w/pursuit" "$workers"
python -B -m strength.adventure.watch_cover "${run[@]}" "$w/day" "$w/cover" "$workers"
python -B -m strength.adventure.watch_report "$w"/{trios,fixed,approach,stress,day,swap,variants,pursuit,cover} "$w/report"
python -B -m strength.adventure.watch_examples "${run[@]}" "$w/report/examples.json"
python -B -m strength.adventure.watch_cycle "${run[@]}" "$w/cycle" "$workers"
python -B -m strength.adventure.watch_check "$w/cycle" "$w/check"
cp "$w/check/"* "$w/report/"
diff -qr "$w/report" docs/work-notes/lookout-20261219
PYTHONPATH="$PWD:$PWD/tests" python -B -m unittest test_watch test_fort test_trail_round test_station test_adventure_grid
```

## 先看哪些文件

- [三人组合](watch_teams.py)从十三个本职中任选三个不同职业当队友，共 286 组。待评席可以与队友同职。[初筛](../../docs/work-notes/lookout-20261219/trios.csv)每组用两批各 24 个开场，四人站位的全部 24 种排列各用一次。替补保留待评席的位置，其余三人不换。各职业的净增为同组本人队伍的结果减去同组替补队的结果。阅读不同组合的差异时先看相应替补。
- [新开场](watch_panels.py)把四种分组放在相同次数和同一批种子下比较。A 是战士、牧师、法师，B 是圣武士、武僧、诗人。balanced 按职业英文名排序绕一圈，分别取偏移量 0、1、4 和 0、2、7。每对职业恰好相遇一次。all 每 286 次轮完全部组合。同一批的外部条件、代入位置和取骰方法一致。fixed 和 approach 各两批，每批 572 个开场。stress 用两批各 208 个开场，只跑 balanced。各条件都另跑交替五／十尺。
- [校准](../../docs/work-notes/lookout-20261219/calibration.csv)用 all 作等权数学参照。two 是 A、B 等权平均。对每个本职，先算该方案相对 all 的净增差。mean 是十三项差的均值，mae 是差的绝对值的均值。centeredMAE 先从每项差扣除 mean，再求绝对值的平均。后者度量各职业额外受益是否均匀。单位为百分点。[逐职业配对表](../../docs/work-notes/lookout-20261219/bias.csv.gz)按同一种子配对。average 行先在每个开场内对十三本职求平均，避免把共享的替补当成十三次独立抽样。标准误只描述当前抽样波动。平衡抽取和重复使用同一批卡仍会引入相关性。
- [逐席替换](watch_swap.py)固定战士与武僧、牧师与圣武士、法师与诗人的三个席位，交叉成八组。压力组从看见敌人时公开冲上去。两个新批次各 96 个开场。[总表](../../docs/work-notes/lookout-20261219/switches.csv)的 n 合计十三本职和四种其他搭档配置，独立开场仍为 192 个。按职业检验时先合并同场四个差值。
- [整段重放后的确认](watch_cycle.py)另用两个新批次，各 286 个开场。第一轮 26 组完全相同，之后 cycle 按每组 13 个职业轮换，repeat 反复重排前 26 组，调用预算相同。两个方案不会根据已得成绩更改抽样。[确认表](../../docs/work-notes/lookout-20261219/confirmation.csv)和[配对差](../../docs/work-notes/lookout-20261219/check-pairs.csv.gz)只对应飞行已结束的分支。后者的 effectPer100 是重复前 26 组相对完整轮换每百个开场的净增变化。比较人次时仍是每百次人次差。

## 距离是怎样得到的

[山路](watch_trail.py)依图 4.1 的五尺格，采用有巨石的低处通路。局部坐标以 (0,64) 为前排东侧格，向北为正。游玩方向取图上两名飞行者向北离开的读法，未假定沿路一直向北。半人马占四格，起始两名人类各 46 HP、半人马 45 HP，前排距第一名民兵 50 尺。这是队伍公开立即介入的分支。先攻重新决定谁先行动。阿布维库可先跳舞再逐爪改选，保守避免波及活着的友军。内侧坡道、高地和隐蔽介入的完整后续仍待核验。

[最后一段路](watch_signal.py)把 2,640 尺作为到达堡垒的局部路程假设，先扣除山路中已走到的集合点和门前两格的距离。两图中间没有全程地形，延伸区仅用于测试。丘陵按 2d10 × 10 尺、山地按 4d10 × 10 尺生成首次辨认门前目标的候选距离。正常、缓慢行进分别为每分钟 300、200 尺。拐弯对照把视线收窄到最近 20 尺。交战动静分别按极响和普通声音测试。听见、看见和实际参战分开计时。没有用旅途消耗直接触发税站无人援助倒计时。

[接战](watch_join.py)的 reach 从看见目标的位置逐格检查。队员有弹药、已准备且支付得起法术，或有近战接触机会时，按自己一次普通移动能到的最早位置宣布参战。先计先攻，再按实际轮到时的情况行动。预估落点不预先扣移动或赠送攻击。投射范围沿已知道路查验，范围法术还要有避开民兵与队友的合法中心。未枚举所有侧移和法术。rush 在目视时就公开冲锋，stand 等到已有原地出手机会。没有按照分数挑选策略。山路上未明确进入战斗的提前声音，不能替代目标视线。只在另外的 buff、quiet 对照里允许先花三轮实际可用的预警时间和资源尝试准备。

[距离校验](watch_signal.mjs)按坐标核对攻城恶魔每格的通视、南侧站位、移动和触及。[山路校验](watch_track.py)用[独立程序](watch_track.mjs)另算十位参与者的相互距离和低路通行。地图外延、墙角和路径缓存都按各自可用格子隔离。选择规则沿用[整批回退](grid.md)。固定五尺内部发生严重冲突才改用独立验证通过的交替五／十尺，比较组也异常时停止出表。

## 谁付了资源，谁完成了交付

1. [连续状态](watch_day.py)保留全部开场。山路清场后继续死亡豁免和急救，另查四人是否实际能行动、到达集合点。失散、无人能走、无法证明能到场、超过观察时限都单列。没有假定已牺牲或倒下的同伴能瞬移到税站。表中 n 包含全部开场，continued 和 arrivals 是四人继续出发的次数。未接通的路线不能按失败写入正式评分。
2. [结转](watch_carry.py)核对生命值、临时生命、消耗、同伴状态与现有法术位。武僧运转周天只有在先攻时仍有已花的功力才尝试。raw 保留急救和正常先攻资源。treat 在集合后至多治疗六轮，只为负伤到一半及以下的队员花回气、圣疗和至多三环的治疗法术。prayer 允许在相同伤势触发下先花神圣干预，spareDice 不为替补另加生命骰。fresh 为相同到场资格下恢复整张开场卡的对照。high 以山地路程复核 prayer。对照均从同一场山路结束状态分开执行。
3. [治疗祷言](watch_recovery.py)只给在范围内全程受益的四人，用原环级，一次长休内每人最多一次。短休利益按各职业重获的资源和实际花掉的生命骰结算，不触发另需特定活动的能力。假定这一天从山路开始，没有此前用掉的生命骰。普通替补缺少职业成长表，另测 13d8 和无生命骰两个条件。法师奥术回想、法术换备、额外装备和未登记的法术没有因为治疗祷言自动开放。
4. [协防与飞行](watch_support.py)检查剩余伤势、集合和出战的时机。closed、mage、knight 为冒险者独立迎战，escort、escortMage、escortKnight 加入仍能行动的巡逻民兵。后缀对应十分钟飞行上限内最后有效的单一目标。飞行接敌假定 20 尺抵达塌顶、40 尺下降并找到无人占用的空格。没有默认一位施法者维持两份专注。every 和 possible 是三种已测分支的交集和并集，不是成功概率区间。
5. [失去接触后的处理](watch_pursuit.py)让敌人在实际丢失视线后沿公开入口搜索，弹尽的民兵能靠近，堵在塔梯出口的人能在门内行动。[外围掩护](watch_cover.py)保留同样的敌方处理。民兵在三人撤完、庭院清场、自己负伤至半血或弹药耗尽时开始撤离。消耗撤离动作并实际走到约定接应线，脱离近战触及后停止参战。没有模拟追出接应线或此后的长期安置。
6. [三种命令放在一起](../../docs/work-notes/lookout-20261219/orders.csv)。alone 为四人，screen 为外围掩护，assist 为持续参战。onlyHere 和 onlyAlone 是同场结果不同的次数。dead 计算四名冒险者，patrolLoss 只计算参战的山路民兵在税站新发生的死亡。两项都不等于全体参战方和居民的最终伤亡。窗口结束时已稳定、濒死和已经死亡的状态仍有区别。
7. [原始对照及签收](../../docs/work-notes/lookout-20261219/audit.json)保留输入版本、两个量距决定和逐批计数。另有[独立确认](../../docs/work-notes/lookout-20261219/check.json)与[案例](../../docs/work-notes/lookout-20261219/examples.json)。挑出的个案用来解释机制，不进入抽样。结果保持待复核状态。
