# 1C 清洁通道和装备交接

[工作记录](../../docs/work-notes/2026-12-24-bayvisit.md) · [选择现场条件](../../docs/weight-preview/bayvisit.html) · [来源及清单](../../docs/work-notes/bayvisit-20261224/evidence.json)

## 复算

在有项目数据的仓库根目录运行。原生批次使用同步目录外的新目录，示例取八个物理核心。

```bash
python -B -m strength.adventure.bayvisit_report
python -B -m strength.bayvisit_choices
python -B -m unittest discover -s tests -p 'test_adventure_bayvisit.py' -v
work=$(mktemp -d /tmp/5r-bay-XXXXXXXX)
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1 TMPDIR="$work"
export NODE_OPTIONS=--v8-pool-size=1 UV_THREADPOOL_SIZE=1
python -B -m strength.adventure.bayvisit_batch "$work/session" 8
python -B -m strength.adventure.bayvisit_report "$work/session" "$work/check"
```

批次可复用同版本的逐场文件。报告要求新的目标目录。只看已提交的证据用第一条命令。重新生成网页时给第二条命令传一个外部输出文件，和仓库里的页面比较。

## 从哪一刻接续

- [原场景](outrun.md)沿用原始守卫通行权限、天窗、激励、交接、追逐和实际交付判定。书目为 KftGV 第一篇，数据从 `adventure/adventure-kftgv.json#/adventureData/0/data/1/entries` 开始。核对晚宴服装和借袋（5.5.6）、守卫安排（5.5.8）、允许藏身的位置（6.4）、交谈（6.5）、闭馆安保和门（7.0、7.1），以及 V13（7.2.14）的撤展、机关和暗门。开窗者在 V15（7.2.16）藏身，东侧楼梯通往 V17（7.2.18）。编号是依次进入 entries 的下标，完整指针和内容指纹在清单中。6.5 的闲谈不自动提供班表。人物、装备和法术沿用[防护清单](../../docs/work-notes/gala-20261224/evidence.json)。
- [行动脚本](bayvisit_driver.js.inc)只用约定、本人时钟、已经问到的时间和最新付费查看。带袋者要有实际入口和袋子，游侠有甲才可穿。世界侧的[事件与保管](bayvisit_storage.js.inc)单独安排来人和物品转移。无额外到访、只取用品、收走无人保管的甲、认出通道内有人分别试算。若有人来但没被认出，这项额外条件需明说。没有模拟第二次来访、询问后引起额外怀疑、目击宾客尾随、借袋遭没收或临时改藏别处。
- [时刻表](bayvisit_window.py)给出本批条件和一个独立求解器。实际离开时刻只给世界事件。计划中的通知可以说错。双方进入、每次拿取和交接、从里间返回、去 V15 藏身、穿甲、上阁楼和开窗分开付费。与某个动作同时发生的到访，按会话中实际已完成的事件核对。已看见人时即使护甲已穿好也不推进取件。被堵或接触后的得分字段保留空值。
- [逐场复核](bayvisit_audit.py)检查保管、进入、告知、穿戴和费用。[报告](bayvisit_report.py)重建请求、核对六套程序和记录，能起步的场次逐一对照相应 AC 的旧回放，包括游侠生命、守卫攻击、取卵、交付和最后时刻。护甲在 20:05:06 由实际持有和穿戴验证，脚本看不到未来到访。两套量距整批检查，没有触发回退。
- 常规为 8 × 128 × 2 种量距 × 2 种激励 × 5 个分工。两种礼服、两种交甲分别由普通替补队和法师不施法的队伍执行，另列法师提前施法。每组第 0 次另测两种存甲，及 20 个到访条件下的全部七组。表中 delivery 和 free 是已确认次数的指示值，0 表示尚未确认该项，不能解读为已证明失败。没有把这些诊断写回榜单。
