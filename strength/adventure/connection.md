# 2E　提前解除、借体施法与幸存者交付

[读者复盘](../../docs/work-notes/2026-12-25-connection.md) · [切换条件](../../docs/weight-preview/connection.html) · [运行清单](../../docs/work-notes/connection-20261225/evidence.json) · [父场次](vault_adjudication.md)

## 从已有证据复查

在项目根目录执行，需有项目固定版本的资料库。

```bash
python -B -m strength.adventure.sentinel_report
python -B -m strength.connection_choices
python -B -m unittest discover -s tests -p 'test_adventure_connection.py' -v
python -B tools/build_review_skill_bundles.py --check
```

[原始记录](../../docs/work-notes/connection-20261225/sessions.jsonl.xz)含 684 条回放。每行保留来源组、请求指纹和实际执行记录。请求由各组从上一轮完整的 64 次庭院重掷和两套量距生成。不是 684 个独立开局。只对比同一支四人队，法师、牧师、魔契师和游荡者都为九级。当前结果不进入正式总榜。

| 组别 | 条数 | 要核实的问题 |
| --- | ---: | --- |
| [prevention](sentinel_prevent.py) | 68 | 17 次同一窗口，按威胁简报或另获明确预防消息。各自用两套尺 |
| [channel](sentinel_channel.py) | 128 | 32 次实际接管，同一现场允许反制或不反制，核对返程 |
| [channel_later](sentinel_follow.py) | 10 | 12 轮后还在交战，或最后的死亡豁免让角色恢复行动。保留先前经过 |
| [missile](sentinel_last.py)、missile_link | 68、18 | 在同一第三轮支付二环位。合计或逐枚结算。9 次仍接管的条件分别继续 |
| [responses](sentinel_rules.py) | 152 | 提前解除后仍升警、瓦尔本人豁免、传奇抗性、只打断一次、法师先反制、允许误伤 |
| [watchers](sentinel_watchers.py) | 64 | 32 次允许误伤的情形，能够留人时分工看守与查书 |
| [contact](sentinel_space.py) | 28 | 14 次剩多名武士，限制瓦尔每轮借用一次动作，可以换人 |
| [single](sentinel_lead.py) | 120 | 固定接管首位。14 次各查两种友军处置，再在 32 次按优先六环的条件复核 |
| [sword](sentinel_blade.py) | 8 | 第 24 次，是否反制和何时换剑分别配对 |
| [relay](sentinel_survivors.py) | 20 | 用原本得以求援的五条路线，各自检查只用三环或允许升环的实际后续 |

[分组回放](../../docs/work-notes/connection-20261225/cases.csv)是原始规模。[配对明细](../../docs/work-notes/connection-20261225/comparisons.csv)在同一组里只取每个编号的一次结果。重新执行是为了接续停点，不把父路线与接续路线相加。没有触发后续时，保留原先那一次记录。不同面板的编号重叠。试验没有为裁定或玩家做法分配概率。

## 决策和付款

《死于赛尔》第 113 页、第 133 页和附录第 233、244 页是本题的模组依据。中英文资料在 `adventure/adventure-tftyp-dit.json`、`bestiary/bestiary-tftyp.json`，当版法术使用 `spells/spells-xphb.json`。游荡者的随身装备和特性另查 `class/class-rogue.json`、`items-base.json` 和实际人物清单。

- [提前解除](sentinel_prevent.js.inc)按实际听到的简报分别登记两个事实。法师在此时能辨认唯一的存活武士，握有五环位、已准备、空出手并付主动作才能施法。设定的窗口固定为面对巡逻队后第三轮，不能据此推断知道准确的接管时点。已阻断的武士仍能用普通动作攻击。若采用存活就升警的口径，另查真实生还到第三轮结束的 12 次。
- [瓦尔施法](sentinel_spell.js.inc)先锁定当前武士的主动作，再检验是否有人看见有成分的施法。眼睛发光不花反应。反制者按已知威胁决定是否响应，每次施法最多一人出手。法术名、环级和目标是裁判记录，不能据此选择反制。主评候选优先使用魔契师的契约位。另一人能在下一名武士出手时另行反制。
- 每个传导者使用自己的动作。瓦尔按原卡共用各环剩余法术位，借体施法的成分按主持本章时可以通过武士表现来测试。实际用到火球术、灼热射线和火焰箭。以看得见的成群对手、友军位置、是否贴身和施法余量决定。避开友军时，在射程内且不受贴身干扰时使用灼热射线，耗尽二环位后可用火焰箭。没有把瓦尔的其他法术判作不可用。固定一名和每轮一次都是项目对照。每轮一次时，依照当天的队列取首个能行动者，其他武士仍有普通行动。
- [复核程序](sentinel_check.py)检查动作、独立反应、持有的法术位、同一个人的反应是否重复、伤害、目标、先后顺序、持续期和警戒。当反制成功，武士的本次动作已经消耗，瓦尔保留原法术位。反制魔法本身付费。成功压制只作用于那一名，之后轮到它时仍可发动武器攻击。另测只打断当次、按瓦尔的豁免、瓦尔确实消耗传奇抗性的分支。
- 勘察与书库分工中，角色受伤要失去稳定状态并重新检查。旧的苏醒事件在新一轮稳定后不能再次生效。法师须等证人醒来才可访谈。魔契师另付急救动作，未交接前不能默认有人留守。补查六次原先超时的现场时，法师完成两小时查阅后返回，仍需等伤员真正恢复才能会合。读书期间没有给看守者补长休或免费动作。
- [换武器](sentinel_blade.js.inc)来自随身短剑，先用当回合物件交互拔剑，未移动时可花附赠动作稳定瞄准，用动作攻击，随攻击收起短剑。原职业套组已经计入负重，未经许可不添加附魔或额外精通。尸妖的非魔法穿刺抗性保留。新近战对照限定于西侧已实测的第 24 次和随后接手的返程。没有把此前所有攻击都重算为短剑打法。
- [幸存者验收](sentinel_gate.py)保留二人死亡、联络、钥印持有、亲自核实伤势与门边的操作。仍然能用黑门通行不等于成功破坏能量节点。智力（奥秘）按实际操作人 +2 逐骰核对。以失败损失 2d6 枚举到首次需要停手或接受治疗的分支。每隔六秒尝试一次，解除成功后最多覆盖前十次。若当前生命不超过先前最大的实有损失，暂停重新评估。该计算不计之后的协助和急救，亦不替换实际回放。

## 如何读结果

`information` 取原来留五环位时第三轮仅剩一名武士的 17 次。两个飞弹分支若仍触发连接，都继续真实交锋。`rules` 只对照 17 次中发生连接的 8 次。`live` 取全部 32 次连接，包含最后的死亡豁免和正在进行的交锋，不预支幸存者换武器或继续委托的收益。`crew` 另计第 24 次箭尽改剑、第 41 次不反制组中幸存者接手，两者均无免费外援。`multiple` 取有多个传导者的 14 次。`hazard` 按 32 次实际接管评估允许误伤时的作战压力，允许分人守护。固定一名且三环起施时，只有一名的现场沿用相同的原响应。不能把 `live` 和 `crew` 的差额全归给反制。

`full` 是两门加交付，`passed` 是后援实际通过，`gates` 是已破坏的门数。`pending` 只表示尚无完整交付，包含已有部分成果。`requests` 是止于收到求援的场次。`dead` 只包含确认死亡的原队队员。`hp` 和余量跟随各自的观察终点。比较剩余生命和消耗时还需逐场对齐时点。`spentByCleric` 是从本次第三轮开始所用牧师法术位环阶之和，仅用于对账。职业间不按环阶相加折价。

## 重新执行

临时文件和执行包放在同步目录外。下例只用八个物理核心。在仓库根目录使用项目当前的 Python、Node 和固定版本资料库。

```bash
set -e
work=$(mktemp -d /tmp/5r-connection-XXXXXXXX)
export PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1 TMPDIR="$work"
export UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
play="$work/native"
python -B -m strength.adventure.sentinel_report --cold "$play"
for study in prevent channel last rules watchers space blade survivors
do
  python -B -m strength.adventure.sentinel_"$study" "$play" 8
done
python -B -m strength.adventure.sentinel_follow "$play" 8 channel
python -B -m strength.adventure.sentinel_lead "$play" 8
python -B -m strength.adventure.sentinel_report "$play" "$work/output"
python -B -m strength.adventure.sentinel_report "$work/output"
python -B -m strength.connection_choices "$work/connection.html"
cmp "$work/connection.html" docs/weight-preview/connection.html
```

## 发现与验证

起初给已冻结的施法声明追加结果、遗漏新攻击的规则出处，都使试跑被拒。后来将已支付的声明与结算分开，补齐原文指针。另发现稳定伤员再次受伤后会沿用过期判断，任一队员未醒时又会误阻止别人查书。两种问题都修正后重放。房间中心只代表一段位置，旧坐标会使远程攻击和反制的复查得到零尺。此处两套尺都报错。将需要接触的来敌从西侧入口移到空着的相邻格，支付 25 尺移动，再量至队伍所在位置的 5 尺。逐一核对移动、占位和已花的动作。旧试跑没有进入公开材料。这个局部定位仍然不能替代整张地图的逐人格位。

最终 11 组执行包从空目录重建，684 条回放逐一核对，两套尺均通过。固定斜格 5 尺为主，交替 5／10 尺保留作对照。发现固定规则内部矛盾时先隔离整批，备用规则也冲突则两批停用。缺情报和规则争议不触发量距回退。

本机 92 项相关 Python 测试、564 项冒险日 Node 测试通过，新增九项在 Python 3.12 和 3.14 分别运行。比较页在 320、390 和 1,200 像素宽度下分别切换 114 个组合。工作由主代理直接完成。上次[公开验收](https://github.com/royale011/DND5R_Rankings/actions/runs/51635803155)在三小时时限取消，海湾脚本校验已经通过。这次将时限提高到五小时，原有步骤全部保留。远端状态以当前提交为准。
