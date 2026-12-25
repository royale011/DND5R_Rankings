# 晚宴宾客回展厅

[实测解释](../../docs/work-notes/2026-12-25-gala-return.md) · [前次站位和响应](gallery.md) · [对照页](../../docs/weight-preview/gallery.html#return)

## 接触与行动

[现场处理](gala_escort.js.inc)与[人物选择](gala_guest.js.inc)在上次 V13 模拟的原有动作和位置上运行。[登记条件](gala_compliance.py)先锁定两批八个开局、两种量距、七种配装与分工、两种激励安排和四种到访时间。原角色的装备、已付法术位和实际拿到的激励保持不变。

- 不抗议时，返回展厅六秒，按指引再用六秒结束盘问。仍在通道里的同伴还要自行收拾和返回。显眼的甲另外付一次六秒交接。本项目没有假设这种代管一定可行。不同意代管时只核对离场要求，仍须处理离场或反抗。
- 对有时间重新尝试的人，观察入口每次用六秒。守卫重新巡视的时刻取零、三十、六十秒或闭馆，角色看不到这个数字。等到观察结束才知道门口能否使用。临近关门能赶上 V15 时改走备用路线。算到重新就位后，再按当时的实际防护接上原有动作。礼服 AC 13，穿好甲 15，已支付法师护甲 16。
- 盯着入口、放行和代管是项目条件。新路线与旧游说在同一次劝离处分开。只有旧路线失败才会出现的呼援不能被带回新路线，也不代表原队失去了一切办法。未继续的路线交付和自由状态均留空。早一批席位对照所用的装备和反应另见[到访记录](../../docs/work-notes/gala-return-20261225/counts.csv)。
- [第一批验收](gala_consent_report.py)重新核对 3,712 条。四档各 896 条，加 128 条拒绝代管的条件。所有路线均核对人员和首段时间。启动后程的记录还要核对出发状态、格距、攻击、装备、交接与追捕。
- [分段重放](gala_continuation.py)只取立即回岗、允许寄存的 896 条。在第一轮接敌前保留答复、装备、法术、激励、开窗和结绳的原有支出。按同一角色的行动将 20:05:06 的第一轮交锋与此前的准备区分开。八个后段复用前段。这些后段来自已验过的另一组骰序，不能称为新盲测。
- [续跑验收](gala_follow.py)由实际回执重建各叶子的上下界。按每个开局内部等份，再按开局汇总。相同终点只计一次。量距按整组核验。仅有一侧通过的开局另列，不因数值高低切换。两套都过时保留固定五尺。角色在观察截止前已交付但仍被追赶时，75 分保留，自由的 25 分继续待定。

## 表和复算

[路径](../../docs/work-notes/gala-return-20261225/routes.csv.gz)和[对照](../../docs/work-notes/gala-return-20261225/paired.csv.gz)看 `look`、`custody`、`case` 和原来选择的装备。`base` 是普通替补，`skip` 是未施法的法师，`ward` 是已施法的法师，`-kit` 表示当面交甲，`-cache` 表示预先存放。前段配法在看见工作人员之前就已决定。后段继承已经核实的装备和护甲。允许代管、客人确实交出去之后，不能再使用已经交出的甲。名称带 `all` 的行是汇总。

[续跑情况](../../docs/work-notes/gala-choices-20261225/branches.csv)的 `fromShout` 指旧方案呼援的开局在新条件下的续跑数，`whenShout` 是其中的已确认交付。`old` 是原先第一次采用配合方案时的交付标志在每个对应分支上的记录，不是独立基准样本。[同场净增](../../docs/work-notes/gala-choices-20261225/net.csv)按整题一分记录，不是全职业排名。`ward` 与普通替补的礼服方案比较，`ward-kit` 与其当面交甲方案比较。上下界是未确认结果允许的范围。

使用已保存的公开结果时，从仓库根目录运行。

```bash
export PYTHONPATH="$PWD:$PWD/tests" PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
python -B -m strength.adventure.gala_consent_report
python -B -m strength.adventure.gala_follow
python -B -m strength.gallery_choices
python -B -m unittest test_adventure_gala_escort test_adventure_gala_follow test_adventure_gallery_visitors
```

如需从头执行，先按[原版准备](gallery.md#复算)建立 `$work/run`。全程使用同步目录外的工作目录，每个物理核心最多一个工作线程。一次只运行一组。生成的新页面只供试算。

```bash
export TMPDIR="$work" NODE_OPTIONS=--v8-pool-size=1 UV_THREADPOOL_SIZE=1
n=1
python -B -m strength.adventure.gala_compliance "$work/run" "$n"
python -B -m strength.adventure.gala_consent_report "$work/run" "$work/visit"
python -B -m strength.adventure.gala_continuation "$work/run" "$n" 8
python -B -m strength.adventure.gala_follow "$work/run" "$work/late"
```

## 从晚宴改道

[结果与条件](../../docs/work-notes/2026-12-26-stalls.md) · [复核完整记录](gala_aisle_report.py)

[重新核对门口](gala_refuge.py)的公开通行、手里物件和时间。从原来 3,712 条情况中筛出 1,248 条还停在劝离或藏身的记录。每个条件在原来的明确分歧处比较。原来交甲、被拒和采取消极配合的事实先确认，不能在护甲已交出后再次穿戴。走到闭馆时刻才到达的人不计入提前藏好。

[改道](gala_aisle.py)把躲藏和第一次攀爬的骰序与取件后的擒抱、爬墙和追逐分开。[实际动作](privy_steps.js.inc)和[玩家安排](privy_guest.js.inc)核实两人位置。替代方案在未看后续结果前确定。两道检定分别最多两次，失败只记停点。续跑只用于守卫直到取件前都没有直接看见或发现动静的条件。守卫提前发现时不拿取件结果。保留原出发卡与开窗的实际掷骰，只有发生交甲才平移持袋人的时刻。原先从清洁门出发的时间和交付不可沿用。保存每次真正的物品转移和最终状态，核对交付和自由两个独立目标。

```bash
export PYTHONPATH="$PWD:$PWD/tests" PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
python -B -m unittest test_adventure_privies test_adventure_gala_escort test_adventure_gala_follow test_adventure_gallery_visitors
```

完整重放先按[早先的准备步骤](gallery.md#复算)在外部目录生成 `$work/run`。运行完第一条后再生成表，不能将运行中的文件个数当作最后的分母。新增输出必须使用空路径。

```bash
export TMPDIR="$work" NODE_OPTIONS=--v8-pool-size=1 UV_THREADPOOL_SIZE=1
n=1
python -B -m strength.adventure.gala_aisle "$work/run" "$n"
python -B -m strength.adventure.gala_aisle_report "$work/run" "$work/stalls"
python -B -m strength.adventure.gala_aisle_report "$work/stalls"
```
