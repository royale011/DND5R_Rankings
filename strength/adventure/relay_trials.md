# 民团救援的完整轮换和战后交接

[结果与判断](../../docs/work-notes/2026-12-19-relay.md) · [核验清单](../../docs/work-notes/relay-20261219/audit.json) · [八个开场](../../docs/work-notes/relay-20261219/examples.json) · [上一轮的地图和队友](watch_trials.md)

范围是《启封奥秘：死亡陷阱》第四章的山路伏击和第 18 号税务站。这里的“全名册”指项目在十三级有公开开场卡的本职、子职和具名构筑路线。案例仍处于评测前的核查阶段。未出发、没有验证的方案、未能确认的伤亡和未结束的交锋均不用于给职业定档。

## 复算

用有公开数据和相应子模块的工作树，在仓库根目录运行。临时文件单独放到同步区以外的路径。已有[上一轮](watch_trials.md)前八份开场输入时可从 run 数组继续。workers 不得超过本机的物理核心数和程序上限 16。

```bash
set -eu
w=$(mktemp -d /tmp/5r-relay.XXXXXXXX)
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
python -B -m strength.adventure.relay_hands "$w/hands" "$w/health" "$workers"
python -B -m strength.adventure.relay_trials earlier "${run[@]}" "$w/earlier" "$workers"
python -B -m strength.adventure.relay_trials fresh "${run[@]}" "$w/fresh" "$workers"
python -B -m strength.adventure.relay_window "${run[@]}" "$w/window" "$workers"
python -B -m strength.adventure.relay_all "${run[@]}" "$w/health" "$w/census" "$workers"
python -B -m strength.adventure.relay_air "${run[@]}" "$w/health" "$w/census" "$w/flight" "$workers"
python -B -m strength.adventure.relay_traits "${run[@]}" "$w/traits" "$workers"
python -B -m strength.adventure.relay_focus "${run[@]}" "$w/focus" "$workers"
python -B -m strength.adventure.relay_repeat "${run[@]}" "$w/repeat" "$workers"
python -B -m strength.adventure.relay_report "${run[@]}" \
  "$w/health" "$w/earlier" "$w/fresh" "$w/window" "$w/census" \
  "$w/traits" "$w/focus" "$w/repeat" "$w/flight" "$w/result"
python -B -m strength.adventure.relay_examples "${run[@]}" "$w/fresh" "$w/result/examples.json"
diff -qr "$w/result" docs/work-notes/relay-20261219
PYTHONPATH="$PWD:$PWD/tests" python -B -m unittest test_relay test_watch test_fort test_station test_trail_round test_adventure_grid
```

[来源清单](relay_sources.json)固定章节、规则、历史测量、装备及职业数据的输入版本。[报告](relay_report.py)核对预先确定的职业、轮换次序、批号、站位、物资和分路。缺记录、重复一次消耗、人员数不能还原、替补不匹配或关键阶段结果不一致都会停止出表。全名册按实际开场合并分片，以 whole.json 校验，分片数不影响结果。

## 用哪些开场查什么

- [决策和消耗](relay_trials.py)的 earlier 沿用 408937、408953 两批的全部轮换，每批每职业 286 次。fresh 用 762713、762721 两批及新站位。每个批次的三人搭档组合各出现一次，四个位置每 24 场换遍。待评席可与队友同职，普通替补只替换它，按实际队伍再次决定谁出手。
- [生命骰和魔契位](relay_hands.py)从 4,366 张原始开场卡提取。按职业、生命上限、具体职业等级和原有名称核对 [807 种对应关系](relay_profile.py)。伙伴职业从起始生物的生命骰数量算起。兼职沿用具名构筑的分职业记录，先用面数大的骰子。同环有魔契位可用时先付魔契位。恢复不得超过原有容量。没有新增物资时不要求读取其他职业的普通补给表，不能由此推定额外物品也能带上。
- [全名册](relay_all.py)以 fresh 常规组为参照。相同开场只复用完全相同的已建模状态。比较键保留生命骰、技能、付费能力、武器、准备选择和执行所需的其他字段。除护卫和向导的特殊分支外，当前基础程序不根据子职名称猜测能力。单纯改名称没有得到新攻击。每个本职和替补的关键计数还须与十三本职专项一致。
- [武僧等队友不变时，单独改待评席的动作](relay_traits.py)用同一批 fresh 开场。legacy 对照必须复现全名册中本职的六项逐场结果。先给双方本职应有的能力，再查子职。没有把这组修正只替换进某两篇的榜单结果。
- [十二批另测](relay_repeat.py)每批轮换 286 组。稳定瞄准、按力量投掷手斧的狂暴和鲁莽攻击同时用于待评席和其他队员。刺客、狂战士与各自本职逐次配对。onlyBase、onlySub 和 both 分别表示只有本职、只有子职、两边都发生的次数。fighterDead 表示待评席本人死亡，无论该席是什么职业。死亡按停止时已确认的状态，不默认失能者死亡。
- [集中开场复查](relay_focus.py)固定 7627210048 的队友与位置。same 为原开场。trail 只换山路交锋与急救的骰序，initiative 只换税站最初的先攻骰，fort 换税站战斗骰序，fights 同时换两场战斗的骰序。前三种只改指定阶段的骰子，角色的后续选择、伤势和耗时会随实际结果改变。new 连开场卡、旅途和恢复抽样一起换。两批各 192 次。mean 是合计的十三本职记录，除以其 n 才是均值。挑选这个开场是事后排查，不增加它在全名册里的权重。
- [屋顶飞行](relay_air.py)逐场核实所有已经引来屋顶敌人的交锋。敌人抵达前的状态要和全名册一致。过期、至多仍对法师生效、至多仍对骑士生效分别算，沿用单次专注与可达落点。early 是仍有可能赶上飞行术的次数，earlyWin 是其中在飞行已结束的假设下取得的结盟。every 和 any 分别是三种已测条件的交集和并集，不能解释为置信区间。

## 救援条件

[急救](relay_rescue.py)从清场当轮尚未行动者继续。每名死者有轮数和先后顺序。回生术的一分钟按十轮对齐到同一先攻位置，恰好第十轮时只有仍在原时点以前的行动来得及。记录灵魂愿意回来的条件。按本题已模拟的死因，遗体能找到，没有缺失维生器官。神圣干预可以按[项目的动作施法解释](../../.codex/skills/official-dnd-ranking-review/references/open-effects.md#复制法术节省施法时间)及时改用死者复活，保留检定罚值。事先明示拒绝的分支不再尝试。没有将同一次神圣干预同时用于复活和治疗祷言。

[时间对照](relay_window.py)将尚未行动的队员延迟到下一轮再施救，保留本轮应有的死亡豁免和控制恢复。另重建旧版等待。laterExpired 是还在一分钟内却在旧版等待结束前已超时的人次。dropUsable 从中查实际可救的人，dropPaid 只算实际消费钻石的情况。只比较施法次数会忽略已经通过急救避免的死亡。

[补给](relay_stock.py)按实际找到、保留和可取用的份数。ordinary 没有额外物品。diamond 假定已经成功变现一颗黄玉并购买一颗符合条件的钻石。two 有两瓶药水，其余药水对照有八瓶。按席位轮流分配。own 只用自己保管的，party 允许冒险者间取用，asked 还允许附近听到明确请求的民兵取用，marked 假定民兵能认出标记并获事先许可。after 只在山路战斗结束后开放同一批物资，both 加入实际购得的钻石。假设药水挂在可直接取用的位置。取用他人腰带上的物品要求双方相邻且仍有当次交互机会，另付喂药的附赠动作并核对伤员距离。没有把背包深处、双手被占或未经许可的取物自动等同于这一条件。

[分工](relay_march.py)按谁能到位分配留守者，核对能否同时接近多名稳定伤员。亡者只验证有人留守遗体，不等于已经送回。传讯石初始由第 0 席保管，改派时计接触、取回和归队时间。direct 在指派后仍需四人都能出发。常规组允许其余成员继续。按实际旅途结转短期效果与恢复次数。

[税站](relay_station.py)保留原作目标。首先掩护庭院民兵，视伤势、撤离进度、弹药、能看到的同伴情况和近身压力判断撤走时机。被抓住时每次花动作尝试逃脱，成功后等能安全撤开的时机。previous 为上次的外围策略，alone 为不追加巡逻队员，assist 为有条件持续协防。treat 不额外尝试治疗祷言，mountain 用山地视距与速度。其余主条件按丘陵、飞行已结束、低路公开介入。斜格五尺是主规则，交替五／十尺作独立对照。只有同一量法内部出现严重距离或范围矛盾时才[整批回退](grid.md)。

## 读表时注意

- [进度](../../docs/work-notes/relay-20261219/progress.csv)中 trail 是清除山路敌人，allWalk 是冒险者全员恢复行动，four 是完成分工后四人出发，continued 还包括分路。court、roof、joined 分别记录解决庭院、引来屋顶增援、确认结盟并交付。没有嫁接其他路线的成功。added、lost 都与该批 ordinary 逐场对照。
- casualties 统计原四名冒险者到观察结束时已确认的死亡，随行民兵的额外死亡记在 patrolLoss。两者受是否继续作战影响。没有统计所有后续时间里的最终死亡率。netPP 类列按本队和同条件替补的各自分母相减，计数差按列名核对。ledger 中 Bits 按批次位置逐位保存六种观察的真值。
- [全名册筛查](../../docs/work-notes/relay-20261219/routes.csv)不含新能力试验的覆盖替换。shared 只说明当前输入在此执行器里无法区分。matches 只说明在这两批中六项二值记录恰好相同，不能证明职业在实桌上等价。openings 按每场汇总受测路线数。每个批次的所有角色共用外部条件，重复出现的结果不会增加独立开场数。
- [额外结果](../../docs/work-notes/relay-20261219/paired.csv)中按新批次配对比较本职和子职。正负方向均按指标原意解读，死亡次数增加不能说成得分提高。施法、一次行动和整次任务分别看。[八个例子](../../docs/work-notes/relay-20261219/examples.json)从完整记录中挑出，沿用当时的物资与裁定。
