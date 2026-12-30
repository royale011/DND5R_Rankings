# 巨像取件分工复核

[结果](../../docs/work-notes/2026-12-30-rod-choice.md) · [试验前写下的判断](plan.md) · [原两组分工](../../strength/adventure/volunteer_exit.py) · [同一版本的出发准备](../../strength/adventure/volunteers.md)

本目录只处理十三级 L28 的一次分工。没有选人、修改配法、改变分数或把现场判断设成默认值。原分工与快手旧档已有交付，但没有记录选择前每个人的伤势和法术位。复算从同一张已核卡、同一次进门和同一轮准备开始。不能只看最后的取件者推断原来指定了谁。

- `custody.py` 读取两个人的当前状态与是否已具备集体传送条件。没有开局下标、职业名、将来骰点、另外一队的行动或任务评分。只有这份规则和 `plan.md` 决定现场组的优先级，观察器和验收修正不会重新拟合规则。
- `decisions.py` 先核对出发清单、两套格图和交接路径。原有的准备、激励和分工前状态只做一次。判断写在复制分支之前。四人能会合时实际重放 `same` 和 `fast`。人选不同时再做 `touch` 与 `key`，分别只换第三块首选或只改第二块保管人。未到场或减员时保留原流程。输出含交接前后的时点与人、支付和扣槽前后、存活、稳定、死亡和过门身份。
- `witness.py` 先核对早期回执的 5 个位置和完整确认批的 41 个位置。能直接核对的原存档按全部字段比较。补查可持有、可会合、法术付款及每次交接。新分支不得从另一路拿取消耗品或行动。主量距发生严重冲突时隔离整批，另核交替规则，不得按成绩选量距。
- `compare_paths.py` 将已冻结的现场决定对上真实分支。`paired.py` 对同一开局的 41 个位置先汇总，再数改变方向的开局。`single.py` 只运行 18 个已知开局，使用尚未看到任何后续的决定直接独走一条路线，执行完才读取其他分支比对。样例不计入独立开局数。
- `negative.py` 核对故意改错的孤立副本。`prior_ledger.py` 是本次可选的迁移复核，需要同一次补入完整支付前的本机原始观察。没有这些文件也能独立开展归档和三组核对。

## 复算

保留主机指定的亲和性、物理核限制、温控、占用锁和存储预留。示例是交给保护程序的负载，单次主程序最多六个获准物理核。Python 3.12、Node 26，站在草稿工作树根运行。先按[原试验](../../strength/adventure/volunteers.md#怎样复核)准备含九个目录、人物卡与物资凭据的 `ROLES`。这里只取公开人物。不得覆盖已有输出。先用旧开局和第一批重建一致性，再处理第二批。

```bash
set -eu
export PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
export PYTHONPATH="$PWD"
here=tools/adventure_assignment
obs=$(mktemp -d)
export TMPDIR="$obs"
python -B "$here/decisions.py" "$ROLES" "$obs/pricePriorA" old 0
python -B "$here/decisions.py" "$ROLES" "$obs/pricePriorB" old 1
python -B "$here/decisions.py" "$ROLES" "$obs/priceMainA" current 0
python -B "$here/witness.py" "$obs/pricePriorA" "$obs/pricePriorB" "$obs/priceMainA"
python -B "$here/decisions.py" "$ROLES" "$obs/priceMainB" current 1
python -B "$here/witness.py" "$obs/priceMainB"
python -B "$here/compare_paths.py" "$obs/read" "$obs/pricePriorA" "$obs/pricePriorB" "$obs/priceMainA" "$obs/priceMainB"
python -B "$here/paired.py" "$obs/read" "$obs/paired.json" "$obs/priceMainA" "$obs/priceMainB"
python -B "$here/single.py" "$ROLES" "$obs" "$obs/single.json"
python -B "$here/latency.py" "$ROLES" "$obs" "$obs/clock.json"
python -B "$here/negative.py" "$obs/read"
python -B -m unittest discover -s tests -p 'test_adventure_assignment.py'
```

## 读表

`current` 和 `old` 是这项分工对照的确认两批和更早两批。前者也沿用 12 月 25 日的角色与执行口径。未拼接新版生命领域的治疗、再次取件和下层回援。两批的行与合计行不得相加。`available` 要求原队能会合，原首选和快手还是不同的人。后续拿到碎片不影响入组。

`groups.csv.gz` 中 `field` 表示现场组。`field-fast.delivered.more` 和 `less` 数两条路线只有一边确认交付的次数。`aliveOutside` 要求已经离开且仍有生命或稳定。`open` 按人的安危未决，`noDecision` 按任务的未确认且原队未全灭。`deadOutside` 已含在死亡中，不可再加。`secondHeld` 在结算时读取，决策时的持有人另见交接记录。`paired.json` 的四位确认记录按原分工、只改第三块、只改第二块、始终快手的次序排列。

`cases.json` 的人员从 0 开始编号。任务列中的 takenBy、secondHeld 用 1 至 4 表示，0 是无对应人。每种方案依次保留原程序字段、人员位掩码、交接记录、引擎与撤离法术、结束时钟和分支扣槽账。人员掩码顺序为离开范围、正生命、稳定、死亡、过门、进入前已经缺席。时间与机器条件不参与分数。原始输出重新执行后可逐字比较两表与案例。各次执行的时间会不同，校验时应对照汇总字段与逐组摘要。
