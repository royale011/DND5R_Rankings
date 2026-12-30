# 1C 的清洁通道、盘问与开窗分工

[读结果](../../docs/work-notes/2026-12-25-gallery.md) · [对照页](../../docs/weight-preview/gallery.html) · [前序证据](bayvisit.md) · [校验清单](../../docs/work-notes/gallery-20261225/evidence.json)

## 复算

在含规则子模块的仓库根目录运行。前两条核对现有记录和页面，第三条含变造检验。

```sh
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1
python -B -m strength.adventure.artwing_report
python -B -m strength.gallery_choices
python -B -m unittest discover -s tests -p 'test_adventure_gallery_visitors.py' -v
```

若要从头生成，先在同步目录外准备独立目录。下例的 8 是工作进程数，按物理核心数调低。运行包和每次的临时回执都保留在此目录。

```sh
work=$(mktemp -d /tmp/5r-gallery-XXXXXXXX)
export TMPDIR="$work" DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1
export NODE_OPTIONS=--v8-pool-size=1 UV_THREADPOOL_SIZE=1
python -B -m strength.adventure.artwing_report --cold "$work/run"
python -B -m strength.adventure.artwing_report --run "$work/run" 8
python -B -m strength.adventure.artwing_report "$work/run" "$work/results"
python -B -m strength.adventure.artwing_report "$work/results"
```

[程序清单](artwing_report.py)校验 11 组运行包和驱动。重放时需要[原版接触记录](../../docs/work-notes/bayvisit-20261224/evidence.json)、前次确定的队员和原路撤离记录。代码使用独立文件名前缀，避免进入早期实验按名称圈定的文件集合。无需改动历史校验值。

## 输入与停止位置

[出处](artwing_edition.py)取 `adventure/adventure-kftgv.json#/adventureData/0/data/1/entries` 下的晚宴盘问、藏身处和 V13 至 V15。另核对 2024 影响动作与[激励](artwing_support.py)。同伴刚好还在展厅时愿意接话、工作人员如何反应、走去报告的用时和通道有无持续看守都属于项目条件。

| 记录 | 数量 | 核对什么 |
|---|---:|---|
| 首次到访后的对照 | 4,032 | 两种量距合计。早到的 896 次各跑三种处理，堵住 224 次，闭馆前六秒 224 次，闭馆后 896 次 |
| 补骰或代答 | 304 | 当时手上有激励的游侠失败 240 次，另一名宾客尚可代答 64 次 |
| 接着重放 | 768 | 两个开局的 96 条挽回路线，分别固定至 20:05:06，再取八次后段 |
| 分工对照 | 384 | 两队指定游侠回答，另让替补队改派诗人带袋 |

- [角色决策](artwing_guest.js.inc)只看当下提示和可做的事。[执行器](artwing_visit.js.inc)核对谁来过、谁仍在场、能否赶上答话和实际动作。时间以 18:00 起算的秒数保存。清洁人员的班次不随答复变化。守卫首次呼援、到门口发现闭馆后的游侠、退出时已闭馆和在 V15 藏好均保留停点。
- [逐场检查](artwing_check.py)还原角色自己的骰面、激励持有人、使用时机和装备。只有能重新回到原路线的情况才复核后续。交付与自由标志仅统计已证实的次数，未解的原始任务值为 `null`。不要把汇总表的 0 次确认读成失败率 100%。
- [后程重放](artwing_retest.py)锁定答话、装备、架绳和出发时刻，换用没有可用激励的后段。两种量距各自算完再比较。[V15 改道](artwing_detour.py)只验证路线、移动量和首次受到威胁的位置。若斜格 5 尺未通过距离或范围一致性检查，整批隔离，改查斜格 5、10 尺交替。两种都不通过就停止。本轮两种均通过。
- [分工](artwing_roles_trial.py)对照本队的资金、队员、装备、在场顺序和实际后段。[开窗](artwing_tie.py)另按两人各自的加值和完整绳索消耗比较。期望时间假设已知失败可以继续尝试，准时概率按 51 轮内扣去 15 轮固定工作计算。保留 1,024 次实际用时，不能由样本全数按时断言理论上必能成功。

[按开局列出接触](../../docs/work-notes/gallery-20261225/contacts.csv.gz) · [骰面枚举](../../docs/work-notes/gallery-20261225/chance.csv) · [工时分布](../../docs/work-notes/gallery-20261225/odds.csv) · [原始事件](../../docs/work-notes/gallery-20261225/meetings.jsonl.xz)
