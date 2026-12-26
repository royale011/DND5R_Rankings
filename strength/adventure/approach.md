# 1A 洞口观察、会合与第一轮

[本次判断](../../docs/work-notes/2026-12-21-approach.md) · [按时刻查看](../../docs/weight-preview/approach.html) · [时间线与交锋清单](../../docs/work-notes/approach-20261221/evidence.json) · [章节与规则定位](approach_sources.json)

## 两种范围

- 整日延续[上一轮四人同行和另外三人进洞](convoy.md)的已清理外围条件。进洞以前新增观察与实际会合，保留途中事件和原来收到的警报。
- 外围对照恢复 H1、H2。重新从官道启动，到第一名队员的先攻位或第一轮结束为止。H2 士兵仍在，未判定全队已经通过或撤离。两个范围均不能替换正式发行。没有把两种环境的最佳动作拼成一次试验。

## 队伍怎样得到结果

1. [分队名单和场景](approach_runs.py)读取签名分工记录。两组各 256 个开局、两级、两套量距、两队，共 4,096 条队伍记录。只重放上一轮宽松条件下真正分队的 2,921 条，每一种安排各自完整重放。没有分开的 1,175 条一律沿用同一批真实结果。部分开局只有一种量距或一队分开，固定比较时按全部开场对齐，不能删掉单边分队。
2. [入口决定](approach_clock.mjs)只读当下可观察的事。被射击或已经互相发现，先结算接敌。目击伤害或有可信的最后介入时刻，且本人有能力及时出手，允许三人先行。被堵住、撤不出来或会合点不安全，不能直接调用会合。原书没有给 H6 人质附八小时时限。`urgent` 是项目对照，限时约束三人决定开始行动的时刻。是否真的来得及救出和返村，另用真实时间表核实。未计提前奖金或超时惩罚。
3. [同时行动](approach_meet.js.inc)在带有现存站位、权限和物资的同一场景上执行。洞口观察用时 60 秒。走过的路线能沿路返回，不让已离开的向导无条件再带路。两支队伍在不同地点各自取得真实休息凭据。司机在镇里接受交货后按约定步行折返，实际碰头前不能参与洞口一侧的操作。两队在路口会合后，司机当天已走四小时，其他队员刚开始行军。司机若在洞中死亡，余下队员返回时不继承他独自行走的四小时。
4. 同一批出发信息、观察、交付和逃兵时钟绑定三个候选。`assemble` 在能等时会合，只承认实际报信。`urgent` 向三人公开必须抢在八小时内开始行动的条件。`alert` 在会合后另假设守军会因巡逻队次晨失约而警惕。没有二次惩罚已报信的记录。前两种与第三种的差异没有加权成某种 DM 的出现概率。
5. [先前执行的审核](approach_verify.py)和[校正重放](approach_travel.py)保留早期引擎的原始指纹。初次运行仅用于识别受影响的路径。在发生死亡且可能开始返程的所有开局中，无论有没有送回、是否正好误差三秒，均用实际移动名单重放。整队先交货的受影响开局也重放。[复核](approach_current.py)比对新旧输入、交战、返回名单与每次修正。未经这一步生成的时间不能替换新表。其他历史工作记录保留当时的读数。
6. [独立复算](approach_audit.py)检查赶车、询问、警报、行军支出、轮班、出发时间、行动与消耗。相同身体资源和敌情下，四人都先送货与侦察后会合，检查到人质洞时是否仍一致。若有差异，追查陷阱发生在长休之前还是之后。相同任务结果不能直接推断同一伤势或生命骰余量。
7. [汇总](approach_metrics.py)按角色、等级、开场和同一套量距逐一对齐。`regular` 为之前的分队后直接进洞，`noSplit` 为整队自行选择先后，`deliver` 和 `pursue` 是两个指定顺序。`known` 仅在收到地点口供或发现拖痕时会合，`window` 则在原先伤势会让队伍过夜且现有带路机会时保留三人先行。后两项用于检查选择条件，不给任何任务增加份额。

## 读表

- `teams.csv` 是两队分项，`paired.csv` 以全部开场给出法师队减普通替补队的百分点。`first` 和 `second` 分别是同组的 128 个开局，`all` 是该组 256 个。脱险、死亡和安危未决按人数分别结算。`changes.csv` 与 `history.csv` 记录队伍分数与净增方向。未决区间只用于检查缺失结果的影响。
- `routes.csv.gz` 按分队记录展开三个条件。秒数均从伏击起算。`parties.csv` 只看这批分队，`windows.csv` 按观察时刻累计实际交货、到场、解除束缚、活着返村的次数。时点含当秒，不能把晚交付回填到早时点。`warnings.csv` 另查是否有真实报信及仅一种走法完成的次数。
- `matching.csv.gz` 对照同一开局四人先送货与先探路后会合。`sameSurvivors` 比较人员位置和死亡情况，`samePeople` 还比较剩余资源。`movement.csv.gz` 记录返程复核、真实计费段数、新旧签收和护送时刻。部分校正虽改变用时却不改变最终状态。
- `post.csv.gz`、`contact.csv` 是[岗哨](approach_watch.js.inc)开始接敌至第一个队员先攻位之前的记录。根据原图格心校验摆位，计算射程时转为尺。受突袭的守卫和未受突袭的同类守卫分组掷先攻，同先攻值沿用角色先动。选敌只看能射到的站立者，优先打近处，同距离才单独取骰。不把接敌等同于一定打完这一战。
- 取四段种子的前 16 个编号，保留此前决定分队的记录。使用同一批条件对照普通涉水、谨慎涉水和扎营。扎营还分别试短弓、反向掩护和射手没有暴露。格心取自 H1 和 H2 的地图区域。具体队形、敌人藏身位置和看清射手的时点是模型条件。`contact.csv` 不把这些部署当成自然频率。
- `response.csv.gz`、`first-round.csv` 另计实际急救与原位闪避，核对接触首个决定以前的所有攻击与前一段完全一致。队员可以用治愈真言后再闪避。医疗包须由实际持有人用动作，另有能接触的医药检定。[核对行动与资源](approach_first.py)。
- `ready-detail.csv.gz`、`ready-summary.csv` 测试两种涉水开局下，牧师在该回合没有现有伤员要救且仍有敌人可能发射时，能否[用动作先准备疗伤术](approach_ready.js.inc)。预先支付一个法术位，不能已有其他专注，若自己受到伤害则实际检定，按触发当刻的反应和触及重新核实。[预备核验](approach_trigger.py)保留首轮末尚在维持、已释放、专注丢失和失能四种情况。没有将仍在维持的法术当成最终浪费。
- `formation.csv.gz` 和 `cycle-check.csv` [按次序轮换](approach_rotation.py)同一支队的三名队员，0、1、2 表示按隐匿从高到低排列后依次由谁领队。位置和人同时换，人的伤势、先攻及他的装备随本人保留。对同一站位再比较急救和提前预备。测试中不进攻、不脱离，不能得出消灭哨兵、通过该区或救援整日的保证。

## 复算命令

沿用[上次分队复算](convoy.md)的环境和目录。工作副本、完整轨迹、试验包放在同步目录外。沿用已核实的物理核心数 `n`，每核只用一个线程。以下用新目录，不要把旧指纹的文件覆盖成新结果。

```bash
j="$w/approach"
mkdir -p "$j"
run_adventure_module approach_runs "$w/convoy/routes" "$j/routes" "$n" 0
run_adventure_module approach_verify "$w/junction" "$w/priorities" "$w/wagon" "$w/convoy/routes" "$j/routes" "$j/first"
run_adventure_module approach_travel "$j/routes" "$j/first" "$w/junction" "$w/wagon" "$w/priorities" "$j/current" "$n"
run_adventure_module approach_current "$w/junction" "$w/priorities" "$w/wagon" "$w/convoy/routes" "$j/routes" "$j/current" "$j/reviewed"
run_adventure_module approach_post "$j/routes" "$j/post" "$n" 16
run_adventure_module approach_report "$j/reviewed" "$j/current" "$j/routes" "$j/post" "$w/junction" "$j/out"
run_adventure_module approach_response "$j/post" "$j/round" "$n" 16
run_adventure_module approach_first "$j/post" "$j/round" "$j/out"
run_adventure_module approach_ready "$j/round" "$j/ready" "$n"
run_adventure_module approach_trigger "$j/round" "$j/ready" "$j/out"
run_adventure_module approach_rotation "$j/ready" "$j/rotation" "$n"
run_adventure_module approach_formation "$j/round" "$j/ready" "$j/rotation" "$j/out"
diff -qr "$j/out" docs/work-notes/approach-20261221
python -B -m strength.approach_view
python -B -m unittest test_approach
node --v8-pool-size=1 tests/adventure-approach.test.mjs
```

不同压缩库可能产生不同的文件字节，逐场数据与汇总可独立核对。上游控制组和新版本分别锁定。遇到固定五尺有实质几何冲突时整批核对另一套规则，交替量距通过才能切换。两边一起失效就先隔离复算。
