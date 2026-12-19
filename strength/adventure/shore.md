# 同一次撤离的同意、急救与物品交接

[读结果](../../docs/work-notes/2026-12-15-shore.md) · [先前的接应与同行](backup.md) · [乘客优先顺序](../../docs/work-notes/adventure-policy-evidence/shore-20261215/) · [交出宝石](../../docs/work-notes/adventure-policy-evidence/shore-cargo-20261215/)

## 承诺只在原撤离中有效

[两个分支](shore_trials.py)沿用先前的法师队。队员只能在自己回合清醒时表态。记录表态者、接应者、传送目标、接应任务的起点、手势的时点与行动号。法师实际施法时，核对同一次承诺是否仍有效。已经离开、死亡、被魔兽附着、超出五尺、超载或无法合法施法时，不能靠承诺抹去障碍。本次采用互相可见的手势。已表态的队员后来倒下时，法师仍须看得到他，伤员无需再次看见法师。暗幕魔兽的黑暗和实际占格仍然有效。

- `first` 按表态先后，取第一个此刻仍然合格的人。
- `awake` 优先带此时清醒且仍然合格的人，否则沿用同一套承诺。两条路线都没有替未表态的伤员作决定。

两种优先顺序各用同一批 320 个开场。对照来自上一轮允许所有人分别表态、出发时仍须清醒的路线。这里只调整看见伤情或超时接应的做法，保守和主动跟进的旧记录仍按当时条件阅读。原组曾用来发现失联问题，不能当作未见场景。

## 抵达以后用谁的回合

[入口急救](shore_aid.mjs)沿用原人物、原物品和原时钟。法师从第二落点带一个人走，入口的法师、乘客和护卫各有一个不同的五尺位置。护卫站在入口原先预留的位置。入口安全是本段的项目条件，没有在这里增加追兵。按现有先攻方法为留守护卫掷先攻。他在洞外不参与龙巢战斗，也不给黑龙增加传奇动作。到达当轮，只剩还未轮到的队员可动。伤员不会在同一轮多掷一次死亡豁免。

伤势未稳定时，护卫和法师在自己能行动的回合用主动作急救，每次实际检定 DC 10 感知（医药）。角色的加值均为 +1。法师已经开始返村就不能施救。伤员的死亡豁免在自己原来的先攻位置继续，用所在交战轮次和身份对应的骰。入口的急救检定按开场、施救者、患者及同一种尝试的次序取骰。不同条件只改变到达时刻时，不跟着换骰。另见[生还预期的枚举](shore_odds.py)。它只检查急救效果是否异常，没有替换实际检定。

法师有合法的物品交接动作时，可以在入口接手伤员随身的任务物品。一次处理一件。物品到手后再按原来的会合约定检查出发。先遣队带回的蓝宝石和宝堆里取得的蓝宝石各有自己的记录。两小时返程和回村后安装的要求不变。只有真正稳定或恢复生命、且位于入口或已回村的人计入生还下界。

[现场审核](shore_check.py)会查同一先攻位置、同意的先后、目标资格、收费、生命变化、时间和物品保管。旧路线中在分歧点之后才会发生的表态，不能反过来卡住新的先行撤离。若法师最后一项急救和出发同秒，按实际行动的登记次序查明先后。没有新的传送许可就不能把这次表态用在以后的任务。

## 先把物品交给能离开的人

[交接策略](shore_cargo.py)保留按表态先后接人。只在向导能看见、接近法师且发现诗人已经先表态时考虑交接。能拿到两枚时，向导可以先交一枚，再用主动作交出另一枚。第二枚已落到入口时，法师也可自己捡取。必须逐件检查实际动作、距离和保管变化。由同一个人使用的主动作不能同时拿来交物和传送。每组都核对没有改变策略前的原始行动和检定。

[同开场对比](shore_cargo_report.py)把未触发交接的路线也保留在分母中。原 320 场已在上一步执行不提前交接的版本。另用 64 个新开场同时测试两种做法。每种量法都分别记录。不能把其他人的潜在行动、后续假想的第二次接应或尚未跑过的其它入口算作现成成果。

## 复算

在有完整规则数据的项目目录运行。第一条核对伤员交战、入口急救和两种乘客顺序。第二条核对宝石交接。

```bash
python -B -m strength.adventure.shore_report
python -B -m strength.adventure.shore_cargo_report
python -B -m unittest discover -s tests -p 'test_adventure_shore*.py'
node --v8-pool-size=1 --test-reporter=tap tests/adventure-shore.test.mjs
```

从头运行先照[连续尝试说明](attempt.md#复算)准备 `lab` 下的 `extend`。新工作目录放在同步目录外。并行数不超过本机可用的物理核心数。

```bash
work=$(mktemp -d)
python -B -m strength.adventure.shore_trials "$lab/extend" "$work/party" --workers 8
python -B -m strength.adventure.shore_report --generate "$work/party" "$work/shore"
python -B -m strength.adventure.shore_cargo "$lab/extend" "$work/items" --workers 8
python -B -m strength.adventure.shore_cargo_report --generate "$work/items" "$work/shore-cargo"
diff -qr "$work/shore" docs/work-notes/adventure-policy-evidence/shore-20261215
diff -qr "$work/shore-cargo" docs/work-notes/adventure-policy-evidence/shore-cargo-20261215
```
