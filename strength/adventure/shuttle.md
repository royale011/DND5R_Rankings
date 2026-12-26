# 海湾的第二趟任意门

> 2D 旧入口现已停用。见[海湾通道复核](../../docs/work-notes/2026-12-15-cove-routes.md)。原路线的复算命令保留用于核查当时的条件。

[读结果](../../docs/work-notes/2026-12-15-shuttle.md) · [首次撤离和交接](shore.md) · [证据目录](../../docs/work-notes/adventure-policy-evidence/shuttle-20261215/)

## 决策发生在什么时候

沿用 10 级海湾的同一支队伍、入口和时间限制。法师在入口接应。只有两名先遣者都已经向他表示愿意到同一地点、事先约好分批接人、第一趟确实已带一人离开时，才考虑再去一趟。这个分支最多再进一次龙巢。回放不会因为第二人其实已死而预先放弃，抵达现场后不能把死者当作活乘客。

[入口](shuttle_dock.mjs)按各人原有回合处理死亡豁免、实际施救、交物、离开。护卫在洞外，不能同时占据龙巢内的格子。法师交出两枚宝石各用一次物件互动和一次主动作。护卫接手后仍须分别核对保管、载重、出发、两小时路程和安装。入口安全、守敌不主动追到洞外均是本题条件。

[预备任意门](shuttle_cue.mjs)在法师自己回合花费五环位并开始专注。还在入口且能行动的护卫在自己的回合发出信号，法师才有一次用反应释放的机会。护卫先攻较高时，信号在下一轮、法师的下一个回合之前。同一轮次的事件可能共用秒数，须核对先后和行动编号。随后在自己回合再施法也需要新的法术位。信号没有到达的对照中，第一次费用不退。依据见[预备](https://www.dndbeyond.com/sources/dnd/br-2024/rules-glossary#ReadyAction)、[任意门](https://www.dndbeyond.com/sources/dnd/br-2024/spell-descriptions#DimensionDoor)与[每回合的施法限制](https://www.dndbeyond.com/sources/dnd/br-2024/spells#OneSpellwithaSpellSlotperTurn)。

[选择折返](shuttle_decision.mjs)只需要已经确认的行动顺序。此处公开组在第一轮结束且守敌都行动后才提供顺序。隐藏组没有双方共同核实的先后记录。实际观察能证明相同顺序时可用同一判断，不能只凭引擎保存了先攻表就认定已观察到。只有从护卫发信号到法师下次行动之间没有守敌正常回合，才走先稳住伤员、交接宝石、再预备传送的路线。仍要等得到信号，且法师能用反应。已知顺序不能保证守敌不响应。

## 看哪一张表

- `openings.csv` 保留每组全部开场。自然触发数按事先的两份同意和首次带人回程统计。`fifths` 仅指折返新增的五环位支出。`missing` 是四人中未确认脱险、也未确认死亡的人次。
- `cases.csv` 与 `summary.csv` 只看满足分批约定的开场。`original` 是原 18 场。`earlier-dead` 是此前另 1 场。`additional` 在追加 128 场中触发 3 次。`confirmation` 是先定好比较条件后再取的 512 场中触发的 16 次。仅按事后核查分组，不把生死传给决策。`gap` 与 `exposed` 分别指信号到法师下次行动前没有和有守敌正常回合。未折返的路线也用同一开场分组。
- `hold` 保留第一趟，`rush` 立即折返，`relay` 先交物，`secure` 先救治再交物。`signal` 在救治、交物后预备传送。`hostile` 还让黑龙在护卫回合后有一次使用传奇动作的机会，照常查余次和目标。`silence` 故意不发信号。前述各项是固定做法。`open-signal`、`open-hostile` 和 `unconfirmed` 在现场决定是否出发，最后一项没有可确认的共同顺序。`executed` 表示实际走了哪条路。各项不能相加。
- `guard.csv` 将护卫的 20 个骰面按插入顺序归组。相同顺序的骰面只需实跑一次，原骰面所在组还须复现原轨迹。`paired.csv` 在每个开场里按各组所含骰面数加权，列出没有守敌正常回合时减去有守敌正常回合时的差额。`same` 要求队员之间的先后也不变。缺少任一条件的开场不能用来估计该差额。
- `inputs.json`、`episodes.jsonl`、`ledger.jsonl` 可重建 3,404 条实跑。[核对输入](shuttle_index.py)逐批检查脚本、规则、请求、程序清单和回放摘要。[核对现场](shuttle_check.py)检查两地时钟、伤员、行动、占格、付款和宝石。[汇总](shuttle_report.py)检查 228 条现场选择与各自的完整路线，另查重复攻击骰。固定 5 尺为主。若一套量距内部出现确实的范围矛盾，依[统一规则](grid_policy.py)整套隔离。交替量距也通不过就停下排查。资料缺失不触发切换。

## 复算

装有相应规则资源时可直接核验归档。

```bash
python -B -m strength.adventure.shuttle_report
python -B -m unittest discover -s tests -p 'test_adventure_shuttle.py'
node --v8-pool-size=1 --test-reporter=tap tests/adventure-shuttle.test.mjs
```

从头重跑需要先按[首次撤离](shore.md#复算)生成 `$work/items`。以下目录均放在同步目录外。按机器可用的物理核心数调整并行数。

```bash
python -B -m strength.adventure.shuttle_trials "$work/items" "$work/main" --workers 8
python -B -m strength.adventure.shuttle_reaction "$work/main" "$work/cue" --workers 8
python -B -m strength.adventure.shuttle_repeat "$work/main" "$work/cue" "$work/check" --workers 8
for mode in order policy
do
    python -B -m "strength.adventure.shuttle_$mode" "$work/main" "$work/cue" "$work/check" "$work/$mode" --workers 8
done
python -B -m strength.adventure.shuttle_report --generate "$work/main" "$work/cue" "$work/check" "$work/order" "$work/policy" "$work/shuttle"
diff -qr "$work/shuttle" docs/work-notes/adventure-policy-evidence/shuttle-20261215
```
