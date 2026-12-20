# 复算 1A 的隐蔽等待与分批接战

[结果与裁定](../../docs/work-notes/2026-12-21-shaft.md) · [试算页](../../docs/weight-preview/shaft.html) · [主要结果清单](../../docs/work-notes/shaft-20261221/audit.json) · [落脚对照清单](../../docs/work-notes/shaft-20261221/landing.json)

## 核实随仓库保存的结果

在根目录使用锁定的子模块。跑单元测试和校验离线页面不需要完整事件包。

```bash
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD:$PWD/tests" DND5R_SOURCE_ONLY_ROSTER=1
python -B -m unittest test_shaft test_crag test_adventure_grid test_adventure_ambush test_adventure_ambush_transport
node --v8-pool-size=1 tests/adventure-shaft.test.mjs
node --v8-pool-size=1 tests/adventure-crag.test.mjs
python -B -m strength.shaft_view
python -B -m strength.crag_view
python -B tools/build_review_skill_bundles.py --check
```

## 从头运行

示例以 Bash 单进程运行。实测在 NERO-FLOW 分配每个物理核心上的一个逻辑处理器，同时最多用 16 核。临时运行包、事件和检查副本只写同步目录外。每次独立复算使用全新的工作目录，不能混用不同版本或覆盖原始结果。

```bash
set -eu
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD:$PWD/tests" DND5R_SOURCE_ONLY_ROSTER=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
w=$(mktemp -d /tmp/5r-shaft.XXXXXXXX)
n=1
python -B -m strength.adventure.field_window "$w/sites" "$n" 1A
python -B -m strength.adventure.den_check "$w/sites" "$n"
python -B -m strength.adventure.shaft_runs "$w/live" "$n"
python -B -m strength.adventure.shaft_reference "$w/live" "$n"
python -B -m strength.adventure.shaft_order "$w/live" "$n"
python -B -m strength.adventure.shaft_revision "$w/live" "$n"
python -B -m strength.adventure.shaft_armor "$w/live" "$n"
python -B -m strength.adventure.shaft_protection "$w/live" "$n"
python -B -m strength.adventure.shaft_offer "$w/live" "$n"
python -B -m strength.adventure.shaft_results "$w/sites" "$w/live" "$w/results"
python -B -m strength.adventure.lip_test "$w/live" "$n"
python -B -m strength.adventure.lip_test "$w/live" "$n" draw
python -B -m strength.adventure.lip_results "$w/live" "$w/landings"
for f in "$w"/{results,landings}/*; do
  cmp "$f" "docs/work-notes/shaft-20261221/${f##*/}"
done
```

可以复用[上一轮](crag.md)校验过的 `sites` 原始目录。首次复现先核对父程序、原队和替补使用的角色卡及公布的前段摘要。当前复算顺序保留修正前后的独立程序。带反应施法的程序生成新的 H6 答复记录，不能从缺少反应的一半记录继续。重建正式试算页前先逐一核对随仓库保存的结果。试算页的数据内嵌，直接打开即可使用。

## 哪些数字能放在一起读

- 一级、二级各 96 个开场，`a`、`b` 各占 48，`all` 为合计。量距、队伍、裁定和顺序重复使用这些开场。读数不是独立的玩家调查样本。
- [逐程记录](../../docs/work-notes/shaft-20261221/itinerary.csv.gz)中的 `full` 为法师队，`ref` 以同级普通替补换下法师。底层席位标识保持 `wizard`，替补没有法术或本职能力。借用已有的普通替补卡、鳞甲、简易武器熟练、匕首、短弓和 20 支独立的箭，核对携行重量和掉落后的取回。魔契师与游荡者保留各自的能力。
- `shelf`、`grip`、`press`、`tandem` 分别表示可稳定等候、最多等一分钟、立即出去、等第二人靠近。`glow` 让光线外露，`quiet` 将攀爬动静完全遮掉，`warning` 是事先已获警报。`passive`、`posted`、`pack` 另测被动察觉、连轻响也留意，以及多名守军都在留心。`no-rest` 不再额外整备和久等。`captives` 是拒绝后被俘的独立分支，不加到首次交易里。
- `scout` 调整整条队列，`leader` 只换领队，`signal` 优先留出当前能治疗、能用魔法飞弹的队员，再考虑可用附赠动作疾走的同伴。`second` 和 `last` 只改受测席的跟进顺序。`short-` 或 `grip-` 前缀用短暂停留的假设。不要根据本场最后成绩临时选路线。
- [主表](../../docs/work-notes/shaft-20261221/paired.csv)的 `delivered` 是当次交易后护送回村。`overall` 包含原先拒绝路线已经完成的送回。`bothTerms` 和 `both` 是两队都接下交易或都进入上层的开场数，均保留自己的前段消耗。`low`、`high` 取各队已确认交付为下限，把人质与原队仍有活口的未决数全加入作上限，再交叉相减。它们是观测窗内的保守边界，不能拿中点填分。
- `dead` 计观察窗末已记录的队员死亡人次。`returnedSlot` 和 `returnedAllies` 只数活着回到村里的受测者及其余队友。停留在洞内的活人不能据此算脱险。`downAbove`、`deadAbove`、`aboveWon` 只描述战斗中断时的上下层分离，不代表已判定最终生死。
- [支付核验](../../docs/work-notes/shaft-20261221/reactions.csv)区分 H6 以前及 H6 的护盾术、H8 的护盾术与法师自己坠落时的羽落术。`slots` 仅统计后续原生战斗内的施法位，不能拿它代表整日消耗。[前段明细](../../docs/work-notes/shaft-20261221/front.csv)记录官道行动摘要与 H6 每次飞弹的秒数、目标、此前 HP、三发伤害和此后 HP。[修正对照](../../docs/work-notes/shaft-20261221/mechanism.csv.gz)用 `off`、`local`、`armor` 标记无这两种反应、局部启用及预先施放护甲。
- [停战时点](../../docs/work-notes/shaft-20261221/threshold.csv)及[其逐场记录](../../docs/work-notes/shaft-20261221/h6.csv.gz)中，2 是已核对的主比较，1 与 3 是独立压力条件。不能将同一开场计成三个冒险日。
- [落脚顺序](../../docs/work-notes/shaft-20261221/landing.csv)和[逐人位置](../../docs/work-notes/shaft-20261221/positions.csv.gz)中的 `original` 保留原席位对落点的偏好。10 和 12 分别优先靠近地图格 (19, 10) 和 (19, 12)，遇到占位仍查实际合法空格。`blind` 在相同移动成本的空格之间独立取骰，`aware` 先按可见的近敌数筛选，再用同一规则破同分。多条路通往相同格子时只计算一次。对照只改变落点偏好，接战前的时点、队列、伤势与动作逐条一致。[方向核查](../../docs/work-notes/shaft-20261221/history.csv)继承既有历史，分别核对只看确认次数和加入未决后可确定的方向。
