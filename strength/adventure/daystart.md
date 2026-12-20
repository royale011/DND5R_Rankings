# 复算日初至工坊的支出

[评测结论](../../docs/work-notes/2026-12-20-daystart.md) · [按条件查结果](../../docs/weight-preview/daystart.html) · [来源与程序指纹](daystart_sources.json) · [验收清单](../../docs/work-notes/daystart-20261220/audit.json)

## 先查哪些数据

- [daystart.mjs](daystart.mjs)跟踪同一批实际角色、法术位、时钟和有来历的物品。初始状态可以是已经核实的长休，或从前一段带来的状态。交接处不能换人、倒拨时钟或重复使用物品。新一天须有新凭据。
- [daystart_route.mjs](daystart_route.mjs)负责 4D 前段。未取得物品、长休失败而缺少前一日状态、没有有效答案时，保留停下的位置与原因。预定路线、照明、顺利通过的方式都只在相应条件下有效。角色的实际施法与扣费接回原工坊程序。联络宗主的免费施法只在本次前段核验，不解除其他场景的一般限制。
- [daystart_trials.py](daystart_trials.py)用原有的角色和守卫，复用同一场从外围到两室撤离的程序。[daystart_prayer.py](daystart_prayer.py)只为提前施放祷言的两种条件开放已经核过的支付动作。新程序分别签收，不修改旧回执。
- [daystart_audit.py](daystart_audit.py)从骰子地址、原角色、恢复记录和付款明细还原到达状态。查法术反制要同时读敌方回合的反应记录。普通施法账上找不到这笔交易，不能少扣，也不能在两处都扣。神圣干预不花法术位，中途停止时保留原生空值，完整结果记作零。两者都必须有实际干预计费。
- [daystart_care.py](daystart_care.py)只接替补队无法再次用祈愿术的现场。先固定可接近的人数，按同一伤员已有成功与失败次数，逐次尝试 DC 10 医药检定。若无人成功才继续死亡豁免，另对 d20 各面递推核对概率。是否能安全等到自然苏醒仍要从现场继续算。
- [daystart_scope.py](daystart_scope.py)读取现行题库，列出每一项要回查的资源。[daystart_cave.mjs](daystart_cave.mjs)对照相同洞战后的休息和等待。实际完成长休的角色会获得新的法术位记录，核对完成凭据和同一角色后才接着走。
- [daystart_report.py](daystart_report.py)逐个核对输入后汇总。固定五尺为主，对照交替斜步。若主量距出现内部矛盾，隔离整批并使用验证过的对照。若对照也有矛盾则停止。不同战果和证据不足都不能触发回退。

## 从项目成品检查

在仓库根目录运行，使用本项目锁定的子模块和 Python、Node 环境。四份展开版由现行规范生成。

```bash
export PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1 PYTHONPATH="$PWD:$PWD/tests"
python -B -m unittest test_daystart test_cordon test_afterguard test_adventure_grid test_review_skill_bundles
node --v8-pool-size=1 tests/adventure-daystart.test.mjs
python -B -m strength.daystart_view
python -B -m strength.cordon_view
python -B tools/build_review_skill_bundles.py --check
```

## 从人物卡重新走

所有派生程序、带规则数据的执行包与逐步日志都放在同步目录外。工作进程数不超过可用物理核心数和 16。下例按一核给出。旧起点重放两种进门时间，只取第二轮进门的 512 条与本次比较，完整文件指纹必须先与上一轮一致。

```bash
set -eu
export PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1 PYTHONPATH="$PWD:$PWD/tests"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
w=$(mktemp -d /tmp/5r-daystart.XXXXXXXX)
workers=1
python -B -m strength.adventure.daystart_trials build "$w/input"
base="$w/input/bases/workshop_exit"
python -B -m strength.adventure.cordon_resources "$base" "$w" "$w/before" "$workers" rite
python -B -m strength.adventure.daystart_trials "$base" "$w/main" "$workers" \
  march rest quiet calm rope divine early hold fire boon camp notes missing blocked
python -B -m strength.adventure.daystart_prayer "$base" "$w/fast" "$workers"
python -B -m strength.adventure.daystart_scope "$w/1b"
python -B -m strength.adventure.daystart_report "$w/before" "$w/main" "$w/fast" "$w/1b/paired.jsonl" "$w/results"
diff -qr "$w/results" docs/work-notes/daystart-20261220
```

## 表格的读法

`openings` 用条件、队伍、量距和开场编号定位，`witness` 对应原始单场记录。三个字符依次表示停柱、退路和法师受控。`Y` 是确认完成，`-` 是当前路线没有完成，`?` 是待定。未知原因另见 `why`。旧起点之前的时间和储备没有记录。已确认支出为零不等于已证明此前从未使用过这种资源。

`overview` 按队汇总，`paired` 为同批参评队减替补队。分数上下限以半分为一单位，除以两倍开场数才是每场百分制分数。`changes` 的任务差计算两边各自可能的上下界，其他目标按场次或人次记录。`observed` 补列只看已确认次数时的方向，不能用它消除未决区间。`decisions` 记录结果字符发生变化时，进入两室后两队各自第一处不同命令。前段就已分歧或没有命令时须回看原始日志。

`rest` 保留第 36 室各人豁免。不同量距共用法印和过夜骰。`aid` 中相同开场可来自两条不同计划、两把尺和两个接应条件。按行号相加会重复计算。`cave` 中的生命和一环位是全队合计。`schedule` 是逐项核查入口，不把复核要求算成已经完成的模拟。
