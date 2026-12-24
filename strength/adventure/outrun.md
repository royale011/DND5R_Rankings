# 1C 的移动边界和宝石厅重放

[结论与适用范围](../../docs/work-notes/2026-12-24-outrun.md) · [离线对照](../../docs/weight-preview/outrun.html)

优先读取 [gala-20261224](../../docs/work-notes/gala-20261224/evidence.json)。该批按 V13 展台的守卫例外重放入场至交付，五组共 20,480 条人物记录。旧街头状态用来检验距离和接触，受阻路线的局部补算用来对照错误来源。三个分母不能相加当作独立开局。

## 核对项目内的证据

项目根目录下需要同版书目、角色输入与上轮记录。核对请求时重新计算格子和动作，按摘要取回原生会话的实际结果，核查生命、支援、装备、物品位置和收件人。

```bash
python -B -m strength.adventure.outrun_report
python -B -m strength.adventure.gemstone_report
python -B -m strength.adventure.gala_report
python -B -m unittest discover -s tests -p test_adventure_outrun.py
python -B -m strength.outrun_choices
```

## 重建原生会话

以下示例按 8 个物理核，不超过可用物理核心数。把可重建文件留在同步目录外。每个报告都要指定尚未创建的目标目录。若仅重跑新结论，可直接执行最后三条命令，保留创建 `work` 的第一行。

```bash
work=$(mktemp -d /tmp/5r-lead-XXXXXXXX)
python -B -m strength.adventure.outrun_batch "$work/native" 8
python -B -m strength.adventure.outrun_grips "$work/native" 8
python -B -m strength.adventure.outrun_report "$work/native" "$work/edge"
python -B -m strength.adventure.gemstone_batch "$work/native" 8
python -B -m strength.adventure.gemstone_service "$work/native" 8
python -B -m strength.adventure.gemstone_force "$work/native" 8
python -B -m strength.adventure.gemstone_report "$work/native" "$work/partial"
python -B -m strength.adventure.gala_complete "$work/native" 8
python -B -m strength.adventure.gala_leather "$work/native" 8
python -B -m strength.adventure.gala_report "$work/native" "$work/final"
```

每个目录的 `evidence.json` 给出来源、程序、表名、行数和文件校验值。压缩记录每行包含组别、重建请求的摘要和会话结果。可分别运行上面的三个报告命令，末尾只传重建结果目录，或直接与仓库内相应目录执行 `diff -qr`。

## 观察线怎么算

[起点](outrun_batch.py)与[上次的签收和街道记录](../../docs/work-notes/reacquire-20261224/episodes.csv.gz)逐项匹配。只处理实际跑到观察线的分支。[最后一轮](outrun_stride.py)保留接近观察线前的全部记录。下列三种取法互斥。

| 代码 | 这轮还能走多远 |
|---|---|
| line | 保留旧记录里的停步位置。 |
| paid | 只用已经付过的移动。此前没有实际用掉疾走，就只能补足普通速度。 |
| stride | 走完原本选择的行动，若多花一次疾走就照常计数、豁免并承受力竭。 |

继续移动按相同的直线路况，只补完这次动作。没有额外岔路、攻击、疾走或资源。追兵检查刚才经过的路口时仍要付出时间。逐步验证用另一条较长的路线校验共同前缀，不读取下一轮结果来选择当下动作。

[距离计算](outrun_bounds.py)假定只看一名普通守卫，双方沿同一方向走，游侠下一轮先动、每轮用完普通移动。间距为 d，游侠正常速度为 r，守卫正常速度为 h。守卫全力疾走，每轮最多缩短 2h − r。若最后一轮仍须留出擒抱动作，就要少算 h。贴近后不能穿过游侠占用的格子。若守卫必须每轮疾走才能留在身边，就不能另外用主动作擒抱。公式给出的是满足距离的最早机会，不是抓住目标的概率。另用逐轮推进核验 42,336 组组合。

- [记录表](../../docs/work-notes/outrun-20261224/line.csv.gz)中的 `secure` 仅表示同样路况、没有其他干预、正常移动足以保持距离。还需检查行进方向上的领先也超过 5 尺，以免把绕弯距离当作实际优势。已有控制、有人退出或其他结局已明确时不使用这个判断。
- `thrown` 只对同段可见目标算守卫留出投矛动作时的最近距离。`shielded` 另要求即使按前进方向投影，也已在最大射程 60 尺之外。没有让守卫一边用掉动作疾走一边投矛，也不把可能伤人的投矛当成非致命擒抱。
- [接触后续](outrun_contact.py)区分双手攀爬、停稳后可腾手、落点空着时松开最后 5 尺、先治疗、徒手制止。重放到首个有效分离、再次贴近、击昏或新判断点。已在街上交付的真卵不随游侠再次掉落。[执行记录](../../docs/work-notes/outrun-20261224/control.csv.gz)排除额外回援，不能直接认作整队最终去向。
- [最后 10 尺](outrun_foot.py)只核实那个挂在绳上的开局。检验退出追逐后能否花一个仍可用的动作下降、最后的坠落伤害和守卫的落地空间。有空格时守卫可以沿原绳下到离地 5 尺，再用 10 尺移动斜着落到空格。没有空格时不能直接站在伤员身上。这里只用局部行动表，不再启动完整追逐。
- [规则汇编](https://www.dndbeyond.com/sources/dnd/br-2024/rules-glossary)规定了攀爬费用、擒抱需要空手、坠落和力竭。普通绳上能否只靠另一只手支撑，原文没有统一裁定。[旧版社区讨论](https://rpg.stackexchange.com/questions/132349/can-you-climb-with-only-one-hand-free)只用来解释为什么保留不同取法。

## 宝石厅的两个版本

[受阻场次](gemstone_report.py)从第一次未解决的擒抱、双重控制或攀爬受阻开始。按人记录主动作、反应、手、掷骰、到达时间与受伤。接续到 V12 时承接剩余生命。进展提前或推迟会自然改变增援是否及时。7 个交替量距下的原补测现场需要守卫先移动到空格再接手。已在相应回合内扣除移动，没有切换量距。

[分段表](../../docs/work-notes/gemstone-20261224/recovered.csv.gz)中的 `ordinary`、`lock`、`force` 是程序演进中的反事实条件，分别留守外围、只允许上锁前入内、按 DC 20 破门。原书对守卫明确采用 `pass`。该表仅改变先前受阻分支的后续，连 `pass` 也不能充当完整开局。其余条件仅核查现场变化，`pair` 为空时没有两队签收凭据。

[全程版本](gala_complete.py)强制核实 `adventure-kftgv.json#/adventureData/0/data/1/entries/7/entries/2/entries/14/entries/4`。完整开局重取进入后的第一次移动或更早的受阻状态，不能查看此后是否抵达 V12 才安排救援。保留原先人物先攻和两名室内守卫。V9 与 V10 共用的巡逻队派到这个入口的先头守卫，从 V10 到交界处，经两道暗门到宝石厅。原有上层、下层岗位分配不重复派同一人。对方先行动时，赶到入口的人可以先到位。已经用完互动和主动作时，不能把当轮的进门又当一次攻击。其他人仍按前版分守各处，未穷尽所有支援调度。

[人物结果](../../docs/work-notes/gala-20261224/party.csv.gz)中 `ref` 和 `control` 都是礼服，`ref-kit` 和 `kit` 都是实际穿上自己的甲。每对前者为普通替补，后者为法师不施法。`ward` 只在法师队使用，提前 10 分钟完成接触，花掉一个一环位。各条都落实到同一游侠。核对每次攻击的 AC，擒抱、挣脱、攀爬和追逐仍用其各自的属性、技能和实际支援。只在走通交付且队伍确实未被扣押时确认全分。`free=0` 表示尚无这一确认，含未决状态。

[藏甲程序](gala_leather.js.inc)在第一小时查明暗门后执行一次往返，把游侠自己那件 13 磅的镶钉皮甲从实际持袋人处移至通道。地点已知、门可以使用、额外进出没有引起警觉是该对照的条件。游侠在闭馆后取甲、穿戴。开窗者同时使用自己的回合。[施法程序](gala_armor.js.inc)使用同一个法师、法术书、已准备法术和原生支付，入场后不恢复法术位。两者不能叠加。

## 验收和限制

NERO-FLOW 仅使用物理核心。距离及后续接触 6,504 条，宝石厅受阻分支 12,678 条，完整开局 20,480 条。分别从空目录重建程序，抽取前两部分 516 条和完整开局 410 条，逐字节相同。159 项已有和 18 项新增 Python 测试、564 项 Node 测试通过。最终页面在 320、390 和 1,200 像素宽度各检查 96 组选择。

三个报告分别核查固定斜格 5 尺与交替 5、10 尺。任何一套内部出现矛盾先隔离受影响的整批，只有交替量距通过且能消除固定量距的矛盾，才整批重建。共同的程序错误直接修正。这里没有把旧表和新表混编进正式评分。
