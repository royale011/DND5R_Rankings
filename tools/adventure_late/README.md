# 只在需要时分开计算

[结果和限制](../../docs/work-notes/2026-12-29-late.md) · [4C 条件与耗时](../../docs/work-notes/late-20261229/crossing.csv) · [2E 的两次顺序](../../docs/work-notes/late-20261229/chamber.csv)

`crossing.py` 读取已经验收的 4C 运行包。只有魂刃主谈、第一枚骰面已固定、帮助与支出规则不变的版本才可运行这一试验。第一枚 d20 仍由原开局掷出。每个新开局都要实际交涉。每一类改变支付或交付条件的分支也要实际执行一次。未出现过的条件不得沿用其他条件的现场。

[后续还原](last_die.inc)保留原来每个骰面的记录、支付情况和过境凭据。只在基础检定成功时允许直接复用相同两枚 d20 对应的记录，仍要给 12 个面分别留位置。没有跨不同队伍、不同价格或不同资源情况平均。若规则、选择或场景证据变化，必须回原程序验证。输出只到本题确认的终点，不能交给别的角色接着行动。

[2E 的检查](move_history.py)只改已识别的状态读取方式。先核对版本。当前状态和上一次记录来自同一个递归冻结对象时，才可略过一次深比较。普通人受伤、失能、换速度或其他已核实的字段改变都会使旧记录失效。以角色为单位保存最后一次记录，不能把另一名角色的情报、手持物或经历带进来。对照程序 `SIGHT_CHECK=yes` 每次重新核对值。

## 离线验收

在仓库根目录使用 Python 3.12 和 Node.js。对照原项目封存的独立执行结果。日后重放不要求秒数一致。

```bash
set -eu
lab="$PWD/tools/adventure_late"
old="$PWD/tools/adventure_dispatch"
opt="$PWD/tools/adventure_options"
export PYTHONPATH="$lab:$opt:$PWD/tools/adventure_weapons:$old:$PWD/tools/adventure_resume:$PWD/tools/adventure_branches:$PWD/tools/adventure_anchors:$PWD/tools/adventure_wait:$PWD/tools/adventure_exact:$PWD:$PWD/tests"
export PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
python3 -B tests/check_late_payments.py
SIGHT_CHECK=yes node tests/adventure-late.test.mjs
```

## 从头执行

沿用[先前的签收开局](../adventure_branches/README.md)，物理核心 16 个。所有构建和事件记录写到同步盘外的临时目录。空间或来源不符合约束时先解决该项问题。不得把不存在的记录当作通过。

```bash
cache="$HOME/.cache/dnd5r-adventure/20261228-branch-pool-88c9d114"
w=$(mktemp -d /tmp/5r-offers-XXXXXXXX)
export TMPDIR="$w"
python3 -B "$old/cases.py" "$cache" "$w/check9" setup
python3 -B "$old/accelerate.py" "$w/check9" "$w/speed9"
python3 -B "$lab/still.py" "$w/speed9" "$w/status9"
python3 -B "$lab/still.py" "$w/speed9" "$w/statusFinal"
python3 -B "$old/cases.py" "$cache" "$w/speed9" 2E fast
SIGHT_CHECK=yes python3 -B "$old/cases.py" "$cache" "$w/status9" 2E fast
python3 -B "$old/cases.py" "$cache" "$w/status9" 2E reverse
python3 -B "$old/cases.py" "$cache" "$w/statusFinal" 2E fast
python3 -B "$old/cases.py" "$cache" "$w/speed9" 2E reverse
python3 -B "$opt/bridgecheck.py" "$cache" "$w/market" setup
for mode in packed swap faces backwards single dice plain
do
  python3 -B "$lab/crossing.py" "$cache" "$w/market" "$w/ferry-$mode" "$mode"
done
python3 -B "$lab/audit_cost.py" "$w" "$w/results"
python3 -B tests/check_late_payments.py "$w/results"
```

独立复核包括早先已保存的计算凭据、检定、两组守卫、所有过境者、结算时间和个人支出。统计阶段使用 `adventure_options` 原控制的逐项证据，不能将同一个开局的骰面数解释成独立样本量。
