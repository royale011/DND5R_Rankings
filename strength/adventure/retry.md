# 哪些失败可以再试

[结果和取舍](../../docs/work-notes/2026-12-17-retry.md) · [证据目录](../../docs/work-notes/adventure-policy-evidence/retry-20261217/) · [任务目标](card_contracts.mjs) · [观察边界](attempt.md)

## 先分清发生了什么

[共同判断](retry_rules.mjs)核对当事人、办法、地点、目标、反馈次序、时间和当前能付出的行动。它只回答能否尝试。结果仍须在原场景执行。角色队和普通替补使用相同的判断，分别按实际角色、先攻、物品和余量行动。

1. 已成功就保留第一次成功的实际结果。已经藏好不能因为总值低而再试。没有得知失败的依据就不自动重试。伙伴另有线索、换人、换工具或现场发生变化，重新检查当前机会。
2. 不受干扰时，常规组不另设耐心上限。若每次条件独立不变，成功概率为 p、耗时 t，首次成功平均耗时为 t / p。不能把平均值当成某一条路线的实际耗时。后续依赖骰面时保留首次成功的条件分布。不能成功时不套除法。
3. [再次尝试的规则](https://roll20.net/compendium/dnd5e/Rules%3AResolving%20Outcomes?expansion=33359)没有给所有检定规定统一次数。有警报、受伤、追兵、冷却、接应时刻或限量资源时，逐次通过原场景。付清已经发生的代价，给其他人保留行动机会。每次重新选择。
4. 程序暂停不代表角色主动放弃。曾经用过的短耐心组仍可比较。改变策略时按同一批开场重新执行，不能拼接不同分支的资源、生还和交付。

## 逐题适用范围

[场景登记](retry_days.mjs)将 46 类机会对应到 20 天、23 种等级条件。每一项只约束表中指明的机会，例如一次引开守卫的机会用尽，并不阻止另一人另找办法。表中“判断”表示只核共同条件和反例。“回放”表示另外执行了所指的现场片段。冻结的旧发行和历史试验保留原样。

| 题 | 核对的机会 | 到哪一步要重新判断 | 验证 |
| --- | --- | --- | --- |
| 1A | 同伴给向导急救 | 要能接近且人仍需急救。稳定、已死、目标被带走分别处理 | 判断 |
| 1B | 清理通气口、取得补给 | 施工保留进度，另看潮汐、空气和实际交付时刻 | 判断 |
| 1C | 调查、开机关、穿通风道 | 未获线索、亲眼看见未开、被守卫拦截各自处理 | 回放 |
| 1D | 正门和后门的引开行动 | 本题这一次机会已用掉。不能刷新破门和封路时钟 | 判断 |
| 1E | 推门、从内侧再开门 | 先查力量上限和个人反馈。内侧有人、看到了门打开、队友仍有行动是不同事实 | 回放 |
| 2A | 追还遗物、居民通过 | 按正在移动的持有人和接收窗口核对，不能回到上一轮的拦截位置 | 判断 |
| 2B | 说出口令、过桥 | 新的名字是新尝试。已错过的居民不能补过上一段路 | 判断 |
| 2C | 回忆、纠正 | 不知道自己遗忘了什么。新的报告需真实传达并被接收 | 判断 |
| 2D | 躲藏、开锁、营救 | 掩护和成功反馈、开锁动静、接应和倒地后的实际处置各自核对 | 回放 |
| 2E | 扰乱黑门、交接通路 | 失败受伤。重新判断人、钥印、触及和解除魔法优势的剩余时间 | 回放 |
| 3A | 找地图、拦住两支队伍 | 查无所获不等于查出漏项。超出拦截窗口不能回填 | 判断 |
| 3B | 物资、感染与源头 | 已送到的批次保留。治病后另看实际感染和灾源 | 判断 |
| 3C | 建路、拦船 | 仪式和资源按当前状态，两船分别看是否还来得及 | 判断 |
| 3D | 开门、撤退、关门 | 复核中断、仪式是否可续和最后一人的返程 | 判断 |
| 3E | 阻止仪式、带走囚犯 | 按连续轮次和每个执行者的行动处理，不能重新开始整场 | 判断 |
| 4A | 解缚、交接晶体 | 重新看目标生死、执行者与剩余法术位。交接遵守当时窗口 | 判断 |
| 4B | 请求和牢门 | 失败影响检定有冷却。同一把锁另看工具、看守、授权和时限 | 交涉回放 |
| 4C | 多批运送、护卫撤退 | 逐批核对已经转移的人数和载力，通路、专注和下一次支付连续 | 判断 |
| 4D | 停柱、退路 | 听见当地柱子停响就不再为停柱重复施法。另查两室位置和实际撤离 | 回放 |
| 4E | 17 级找秘门、18 级追赶与情报、19 级封印、20 级钟琴 | 分章判断。19 级还要保留已付的回气、米斯卡干预和原物保管 | 19 级拔杖回放，其余判断 |

## 如何读海湾记录

[执行器](retry_edition.py)保留原有队伍。混合队取物按格心比对。出发时先查向导本人，第二次出发另查德鲁伊、普通队员或固定队的诗人。开锁仍受巡逻和接触约束。返程给会合时限预留按来路飞回所需的时间，计算每次额外的六秒。[两套量距](grid.md)都跑全组。只有主条件内部出现真实矛盾才隔离整组，另一套也有问题则先修复再复核。

- [开场明细](../../docs/work-notes/adventure-policy-evidence/retry-20261217/openings.csv)中 usual 是常规，short 是去程每处最多两次。fork 标出有第三次去程尝试的开场。没有走到分歧点时，短耐心组沿用完整的相同历史，reused 记 1。
- lead、depart、returnHides 和 locks 分开计次数。extraSeconds 只加总各处首次之后的躲藏动作时间，不表示全队多走了同等时间。first 是第一颗回岸，reached 是实际进入龙巢，installed 是原记录已装回，afterRelay 还包含[实物重新拾取](retry_relay.py)的真实安装。
- 固定队的替补由诗人侦察，混合队分别交给向导与护卫。vsBard、vsGuide、vsGuard 是这条路线已确认的安装次数之差。不能为每个种子挑最好的方案。
- [核对程序](retry_audit.py)检查首次成功、法术位、视线、追兵、物品保管、恢复意识和两次安装。旧核验把首次撤离和救援期的荒野形态混在一起，还假定只有普通替补队的诗人才可能只剩一次任意门。新开场触发了这两项检查。现分开验死亡豁免后的实付。若诗人只有一发、没有其他传送者，也没有启动往返，保留未完成的任务。

## 工坊和其他现场

[工坊明细](../../docs/work-notes/adventure-policy-evidence/retry-20261217/workshop.csv)沿用相同开场、站位和救助计划。control 为 True 时换成普通替补。13 室的柱子停响只更新当地判断。11c 的游荡者照自己的安排进攻。两室使用各自的先攻窗口。被反制、检定失败和法术位实付分别记录。

- usual 与 short 分别允许试到第四轮和每人两次。前三轮自己停柱后下回合走。observed 只读实际结果，verified 另认同一时刻有证据的通路。[退路复核](retry_proof.py)只在已有成功停柱且全员未能按时撤出的 153 条历史上比较立即动身。这里不另给没有停柱的路线补发未经证实的退路。
- [停柱即走](retry_leave.py)的四种方案是 move-short、move-third、move-usual 和 move-wounded。前三种分别允许每人两次、三次和到第四轮为止。后一种在首次之后仅本人生命值高于上限一半时再试。所有人仍要有可支付的动作。每组使用全部 96 个开场，各保留两种救助顺序和两种分室位置。
- [博物馆](retry_museum.py)对照缺失巧手的旧投影、已核回的熟练和按人物与检查分别取骰的版本。一级游荡者四人是原生测试队。unknown 只调查一次，team 允许其他人按事前安排分别查，informed 假设确知要找的入口存在。V13 的一分钟机关采用原项目条件。通风道只追到进入下一室或遇阻。
- [山门](retry_mountain.mjs)每四个原始开场取一个，共 128 个。看见门重新打开就清除过期的失败。7 个真正推过门的开场另跑裁判在角色实际动手后直接告知无效的对照，保留动作且不掷骰。
- [4B](retry_parley.mjs)核对是否实际送达担保，验证拒绝后同一请求的再次可用时刻和会面时限。改变条件另判。
- [2E、4E](retry_cost.mjs)各自保留实际受伤和下一次行动。常规对照在剩余生命已不高于刚才见过的最高单次损失时停下来重估。另有两次、[半血](retry_caution.py)和 4E 旧三次对照。2E 分开核对黑门停用、向后队交付及通道能否继续使用。4E 只核到拔杖或中断，倒塔和不倒塔分别从开场执行，没有把这一段当作战胜卡斯。

## 复算

[验收](retry_report.py)从公开回放核对实付、配对、时间和报表，不需要本机缓存。

~~~bash
python -B -m strength.adventure.retry_report
python -B -m unittest discover -s tests -p test_adventure_retry.py
node --test-reporter=tap tests/adventure-retry.test.mjs
~~~

重跑前按[龙巢入口](threshold.md)建立 edge 和 foot，按[辨认试验](recognition.md)建立 trial。将 threshold 和 recognition 设为包含这些目录的父目录，work 取仓库和同步目录之外的空目录。下列命令使用单进程，可按实际物理核心数另设 workers。短耐心与接手名单在[恢复归档](retry_archive.py)后按实际触发复核。

~~~bash
export PYTHONHASHSEED=1 DND5R_SOURCE_ONLY_ROSTER=1
for tag in foot air moon scout bard
do
  case "$tag" in
    foot) source_dir="$threshold/foot" ;;
    air|moon) source_dir="$threshold/edge" ;;
    *) source_dir="$recognition/trial" ;;
  esac
  python -B -m strength.adventure.retry_trials "$source_dir" "$work/$tag" --tag "$tag"
  python -B -m strength.adventure.retry_trials "$source_dir" "$work/short-$tag" --tag "$tag" --short
done
python -B -m strength.adventure.retry_relay "$work" "$work/relay"
python -B -m strength.adventure.retry_local "$work/local" 1C 1E 4B 4D
python -B -m strength.adventure.retry_museum "$work/local/qualified"
python -B -m strength.adventure.retry_proof "$work/local" "$work/completion"
for tag in leave third hurt
do
  python -B -m strength.adventure.retry_leave "$work/local/4D" "$work/$tag" --mode "$tag"
done
python -B -m strength.adventure.retry_cost "$work/cost"
python -B -m strength.adventure.retry_caution "$work/cost" "$work/caution"
python -B -m strength.adventure.retry_report --generate "$work" "$work/report"
~~~

海湾 4,149 次执行，包括 3,328 条常规路线、802 条实际发生分歧的短耐心对照和 19 条掉落接手。其余六题 7,417 次执行，含 153 对退出时机复核，每对各跑两次。两部分合计 11,566 次，包含大量共享开场的对照。summary.json 中 field 的 immediatePairs 存的是对数，计执行次数时要将该值乘二，其余直接求和。上述计数均不代表独立玩家样本量。
