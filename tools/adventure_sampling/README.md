# 冒险日的近似计算试验

[读研究结果](../../docs/work-notes/2026-12-29-sampling.md) · [切换样本和确认次数](../../docs/work-notes/sampling-20261229/screen.html) · [原始全量对照](../adventure_panel/README.md)

这里的程序仅用于离线研究。候选方案不能向榜单提交结果，不能替代未决的剧情后续。先完成一次全量计算，再对照较小预算。常规评测不读取这些候选结果。

## 读已提交的证据

在项目根目录运行。下列命令不需要临时角色库。使用 Python 3.12。

```bash
python3 -B -m unittest discover -s tests -p 'test_adventure_sampling.py' -v
```

[控制试验的输入](design.json)保留第一轮预算和试验界限。数值单位为任务完成率的百分点和综合分。四次侦察检定只用于设计轮换检查。先在原组试算并发现错档，再加入连续两次稳定的条件。用第一批独立子职复核后，发现单题仍会变号，才加入单题检查。第二批独立子职用于检验这次改动。把单题检查与相邻顺序检查合起来看是事后分析。两个独立子职组都来自之前已经完整算过的角色，测试的是这套停止办法，不能当作从未见过原评测的新数据。

- **轮换同伴**　沿用 [watch_cycle](../../strength/adventure/watch_cycle.py) 的完整顺序。每组 13 个队伍保持职业出现次数相等，最初的 26 组也平衡了职业两两搭配。先取 26 组，再按 52、104、143、208、286 检查。按组均值估计波动，不把同一组的多个角色当成独立样本。
- **重放原日程**　独立预演保持每种策略 160 次，两批确认各有 32 个连续块，每块 64 次。参评与替补按同一编号、队伍和开局配对，先合并已付费的配法份额，再算净增。整阶等权汇总到对应的块，保留两批差值。原量尺、固定档线以及旧岗位、防护、受控题和伤害分项不动。这一组没有把流程替换成 53 个新版题位。
- **检查波动**　检查半径取三个量的最大值。第一项是两倍块均值的样本标准误乘以有限总体修正，第二项是扩大前后均值之差的绝对值，第三项是两批均值差的一半。只有一批的角色轮换不使用第三项。完全没有观察到波动时继续算。既定顺序并非均匀随机抽样，且检查次数随结果变化。这个半径只触发追加计算，没有置信区间或误差保证的含义。
- **保护结论**　原日程分别检查每批 256、512、1,024 与 2,048 次。半径须同时小于等于 0.4 个百分点和换算后的 0.15 分，且零点在观察范围外。保护档位时还检查两端是否同档。连续稳定要求前后两次检查均通过、同档且同号。保护先后时还把范围重叠的角色都带入下一轮，允许已停下的角色重新加入。不确定就回到全量。单题检查把跨过零或没有波动记录的同级、同题、同队伍两批确认一起补完。
- **七级矿洞和五级救援**　前者沿用 565 条路线和同一套队友开局。后者以完整的 286 组为一个单位，两批各在第 2、4、8、16 轮检查。两套量距须各自通过，且方向一致才允许提前停。停止必须同时满足净增方向和试验半径不超过 0.5 个百分点。各配法份额不变，不混用两套量距。
- **严格界限**　独立地把参评席未计算的每次交付限制在零到满分之间，用已知对照席和固定其他项推导可证明的范围。只在整个范围支持同一档时认为可以提前确定档位。此项保证的范围仅限同一已封存的有限开局集，不涉及真实桌面的未知行为。

## 从头复算

使用 Linux、Python 3.12 和 Node.js。需有本地已核实的公开发行、完整规则资料和 16 个可用物理核。耗时取决于机器。工程临时文件始终放在同步区外。输入有变化时新建目录，不混用不同批次的工作包。

```bash
set -eu
export PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1 UV_THREADPOOL_SIZE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NODE_OPTIONS=--v8-pool-size=1
w=$(mktemp -d /tmp/5r-budget.XXXXXXXX)
export TMPDIR="$w"
p="$PWD/tools/adventure_sampling"
b="$PWD/tools/adventure_panel"
export PYTHONPATH="$p:$b:$PWD:$PWD/tests"
office="$PWD/data/strength/local/v2.41.4-strength-1d3c266b34a63cca"
out="$w/report"
t="$w/bench"
mkdir "$t" "$out"
python3 -B "$b/locked.py" "$w/aligned" 12
python3 -B "$p/play_budget.py" "$w/aligned" "$t/full"
python3 -B "$p/budget_score.py" "$t" "$office" "$out"
python3 -B "$p/withheld.py" run "$w/outsiders" "$t/held"
python3 -B "$p/withheld.py" report "$w/outsiders" "$t" "$office" "$out/validation"
python3 -B "$p/withheld.py" follow "$w/challenge" "$t/extra"
python3 -B "$p/withheld.py" check-follow "$w/challenge" "$t" "$office" "$out/challenge"
python3 -B "$p/certify.py" "$out"
python3 -B - "$out" <<'PY'
import sys
from pathlib import Path
import certify
q = Path(sys.argv[1])
certify.additional(*certify.panel(q / 'challenge', q), q / 'challenge')
PY
python3 -B "$p/combined.py" "$out"
```

全量回执的 `rows` 按角色、等级、配法、输入指纹和分块总数保存。每个配法包括五题、两种队伍和两个种子。以六万分之一保存目标分，无法准确表示的结果会触发重查。16 席原组的逐日确认先与原实验的全部指标和支出核对。其他两个 13 席组按职业内身份键排序，在能够重建同一确认预算的剩余角色中分别取最前与最后一席，并与原来 143 个参照席的实测均值和策略逐一核对。

```bash
python3 -B "$p/live_budget.py" "$t" "$w/aligned" "$office" "$out"
python3 -B "$p/live_budget.py" "$t" "$w/aligned" "$office" "$out" hot
python3 -B "$p/priority.py" "$t" "$w/aligned" "$office" "$out"
python3 -B "$p/priority.py" "$t" "$w/challenge" "$office" "$out/challenge" follow
python3 -B "$p/priority.py" "$t" "$w/challenge" "$office" "$out/challenge" follow reverse
python3 -B "$p/priority.py" "$t" "$w/aligned" "$office" "$out" reverse
```

首次预演选择与确认分开，后续直接接着已付费的开局编号算。每个角色、等级和配法单独拥有运行状态。程序常驻时，两个种子只有在预演参数一致、仅确认种子不同的情况下才共享策略。分段重放核对每一块是否与完整执行相同。参考席已预计算。分档时看本轮已观察结果，完整答案只在作出停止决定后核对。计时包含读卡、启动、预演、角色计算、判断、补算、压缩和读回。独立的全量答案审计另行执行。逐次运行的时长不能按字节复现。

```bash
python3 -B -m strength.adventure.opening_index "$w/open2" 16
python3 -B "$p/rotations.py" "$w/open2" "$out"
python3 -B "$p/mine.py" "$out"
python3 -B -m strength.adventure.lily_people "$w/open2" "$w/people"
python3 -B -m strength.adventure.lily_breadth "$w/open2" "$w/people" "$w/volume"
python3 -B - "$w" <<'PY'
import sys
from pathlib import Path
from strength.adventure.lily_tricks import menu
from strength.adventure.validation import encode
root = Path(sys.argv[1])
(root / "doses").mkdir()
choices, _ = menu(root / "open2", root / "people")
(root / "doses" / "contracts").write_bytes(encode(choices))
PY
python3 -B "$p/rescue_trial.py" "$w" "$out" growing exact quarter
python3 -B "$p/checks.py" "$out"
python3 -B "$p/dashboard.py" "$out"
```

[检查程序](checks.py)和[独立测试](../../tests/check_adventure_sampling.py)会重建停止点、比较差额和各样本的使用量。离线页只读本次研究，不接入正式 GitHub Pages。
