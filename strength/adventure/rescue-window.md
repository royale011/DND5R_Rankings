# 怎样验收一次救援

[山路、护送和火场](../../docs/work-notes/2026-12-25-rescue-window.md) · [分项试算](stages.md) · [当前任务条件](review-scope.md)

## 先核身份和时点

[Checkpoint](rescue_window.py) 在同一条路线上绑定受益人及当前时钟。每个人要有稳定或可行动的证据，也要有现场安全或实际到达安全处的证据。继续追击、持续伤害和信息不足会阻止验收。地点本身仍危险时，不能把它登记为安全处。若分批撤离，先离开的人按实际到达的记录确认，留在现场的人继续结算。

- [山路重放](road_verdict.py)保留传送前后的姓名、同意、法术位或卷轴、目的地和现场剩余威胁。[逐人验收](road_safety.py)按 Yaris、Tilda、Ezkaar 的原顺序读三位标记。对齐原开局、当时手牌、首次脱险与回防后的死亡。不要把送走部分成员之后的新下标当作原来的身份。表里 `batch=all` 已包括 a、b。列 `first` 为人数，`securedAfter` 为场数，`heldTheRoad` 为传送后留在当地又确认获救的人数。
- `Rescue.accepted()` 返回救援已成立的证据。`result(closed=...)` 只把确已关闭的后续判失败。若能复活且来得及，死亡记录与任务判定可以不同。`escort` 要有指定终点、本人已到、安全和约定条件已兑现的证据。后来另起险情不能追回已成立的救援。若危险一直延续，则重查第一次验收。
- [1A](rescue_goals.py)核对从洞里获释、护送到村和货车交接三个时间。[2D](fire_rescue.mjs)只接受活着抵达的同一个事件。旧版另要求留在安全区。仅在[新运行包](fire_receipt.py)替换这项，保留当年签收的程序和入夜前已经装回的压力条件。
- [旧骰序](tavern_orders.py)用于复现问题。[配对执行](tavern_dice.py)保留原开局的先攻及首个求援骰。额外检定按事件分开，[从记录重建骰面](tavern_pairing.py)检查同条件、额外行动和后续交付。相同目标的真正重试另取下一次。两组都只改火场分工。比较新路线采用配对结果。原本施法造成的实际差别应保留。

## 重放

在有公开数据和相应子模块的仓库根目录验收已保存的结果。单元测试无须本机的运行包。

```bash
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONPATH="$PWD:$PWD/tests" PYTHONDONTWRITEBYTECODE=1
python -B -m strength.adventure.road_safety
python -B -m strength.adventure.rescue_goals
python -B -m strength.adventure.tavern_report
python -B -m strength.adventure.tavern_pairing
node --test tests/adventure-review-goals.test.mjs tests/adventure-respite-rolls.test.mjs
python -B -m unittest test_adventure_road_safety test_rescue_goals test_tavern_pairing test_review_scope
```

原生重放先按[十三级准备说明](volunteers.md)准备 `$roles`，按[海湾重放](harbor.md)准备 `$day`。使用同步目录外的新工作区，每个物理核心最多一个工作线程。配对运行中断后，可以用同一份已验收的输入继续。已完成的包会逐份核对。

```bash
set -eu
w=$(mktemp -d /tmp/5r-rescue-XXXXXXXX)
export TMPDIR="$w" NODE_OPTIONS=--v8-pool-size=1 UV_THREADPOOL_SIZE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
n=1
python -B -m strength.adventure.road_verdict "$w/road" "$roles" "$n"
python -B -m strength.adventure.road_safety "$w/road" "$w/people"
python -B -m strength.adventure.fire_receipt "$day" "$w/fire" "$n"
python -B -m strength.adventure.rescue_goals "$w/fire" "$w/check"
python -B -m strength.adventure.tavern_orders "$w/fire" "$w/orders" "$n"
python -B -m strength.adventure.tavern_report "$w/orders" "$w/earlier"
python -B -m strength.adventure.tavern_dice "$w/fire" "$w/paired" "$n"
python -B -m strength.adventure.tavern_pairing "$w/paired" "$w/verified"
```

本次在 NERO-FLOW 运行。保留可核验的压缩记录、校验值和对应程序。原生副本、分片和浏览器截图留在同步目录外。页面按 320、390、1200 像素核对。试算页不改变正式成绩。
