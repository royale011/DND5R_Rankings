# 复核冒险日分歧和重新会合

[结果和边界](../../docs/work-notes/2026-12-28-rejoin.md) · [分歧与耗时试算](../../docs/work-notes/rejoin-20261228/cost.html) · [验收清单](../../docs/work-notes/rejoin-20261228/index.json)

这里只处理已登记的历史控制程序、角色和分工。每个试验保持自己的版本、机会表、输入次序和权重。新子职不可以仅凭名字或“最后没有施放”直接套用。本目录不写正式分数。

## 在没有本机档案时核对

在仓库根目录使用 Python 3.12 和 Node.js。按项目要求准备公开规则数据。以下命令检查已提交的摘要、版本和反例，无需重建本职断点。旧版 Node.js 缺少 Zstandard 模块时，仍能运行状态、回退和清单检查。完整的跨进程读写在 Node.js v26.15.1 上验证。

```bash
set -eu
lab="$PWD/tools/adventure_resume"
export PYTHONPATH="$lab:$PWD/tools/adventure_branches:$PWD/tools/adventure_anchors:$PWD/tools/adventure_wait:$PWD/tools/adventure_exact:$PWD:$PWD/tests"
export PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NODE_OPTIONS=--v8-pool-size=1 UV_THREADPOOL_SIZE=1
python3 -B "$lab/checks.py"
node tests/adventure-resume-paths.test.mjs
```

[摘要生成器](evidence.py)核对[上一批完整返回的摘要与决策](../adventure_branches/README.md)，以及每个新增位置的对照。公开文件只保存复核所需的统计、指纹和少量状态字段，不能从这些摘要还原原始会话。

- [核对最早分歧](boundaries.py)和[处理已经结算的治疗](healers.py)使用实际声明的机会。若换了最初的策略、分工、法术、成员或规则实现，先失效，再从能证明的共同起点重来。
- [记录现场](branch.py)只针对两个已锁定版本。保存当前回合、可见选项、行动次数、知识、世界事件、施法和恢复、敌方共享资源、随机序列等。[回到分歧点](replay.inc)用本人已有的观察和原声明重建局部变量，逐项检查。新声明前的行动不能重新收费或重掷。
- [检查再次相遇](route.mjs)比较后续程序和逐项展开的活动状态。比较用原文，摘要只供复核。仅在核实之前的事件正文只用于事后报告时，才允许把前段各自保留。其他任务、动态脚本、读取整段历史的策略和没有登记的私有状态均不适用。
- [独立留档](parcel.mjs)只写数据。先核对[外部提供的清单指纹](dense.py)、本职版本和程序，再对照新开场，按索引恢复引用。程序、原型和回调均来自新建的已核对程序。工具只处理自己生成且已验收的文件。不能接受陌生清单、任意角色卡或代码包。若留档损坏或版本不合，停止读档，另用独立执行核对。
- [六种配法](families.py)用同一份初始戏法选择重新生成九级牧师，检查已有八张人物卡的完整记录不变。所有配法按各自资源执行。[两种量距](dual.py)只处理这里核实过的读数。任何一次影响选择或进入事件正文的读数变动，整组对照独立重算。不同标尺的单独运行仍保留作基准。

## 已有本职记录时实跑一次

延用上文环境。以下路径对应本轮本机缓存。角色和历史执行器见[旧开场的留存办法](../adventure_branches/README.md)。必须使用创建时另存的摘要，不能从待检查的目录里取一个新摘要替代。使用 16 个物理核心。只支持单独复查 `doors` 或 `2E` 两组，能力范围为 `fixed` 或 `team`。前者保留原用槽方式，后者同时改变用槽方式。

```bash
base="$HOME/.cache/dnd5r-adventure/20261228-branch-pool-88c9d114"
store="$HOME/.cache/dnd5r-adventure/20261228-2e-b243f1ad"
pin="b243f1adb3dfd8f18aa3a6f8ddf0472101e33f813f4fd5e1b5419bab0f65c821"
out=$(mktemp -d /tmp/5r-read-XXXXXXXX)
export TMPDIR="$out"
python3 -B "$lab/dense.py" run "$base" "$store" "$pin" "$out/one" doors team
```

## 从已核对的历史开场重新生成

使用与上一轮本职档案一致的 Python、Node.js、规则数据和历史运行包。若已有其他版本，需要另核输入和新基准。选新建的同步目录外工作区，先检查主盘保留量和临时盘空间。每一阶段写入新位置，失败批次不得补成零分。不能把几次计时的快慢当作复算必须复现的断言。

```bash
work=$(mktemp -d /tmp/5r-replay-XXXXXXXX)
export TMPDIR="$work"
for phase in setup compare motion parent workers save read reference six rulers other pack; do
  python3 -B "$lab/reproduce.py" "$base" "$work/experiment" "$phase"
done
python3 -B "$lab/checks.py" "$work/experiment/report"
```

重建的本机索引包含当次测得的时长，摘要会随运行变化。脚本以新批次的实际摘要检查该批文件。复算需要重新生成角色选择表。六配法的从头执行以未加回放逻辑的控制程序为对照，随后反向派工、交换先算的能力版本，核对完整返回。最后另做一次强制双尺分开执行，防止只测到永远共用的情况。
