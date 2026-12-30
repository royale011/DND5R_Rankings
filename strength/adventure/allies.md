# 3C 第一段：Veiled Tower 两条通行路径（v2 限定实例）

`rankEligible=false`。本段执行的是同一支四人 Party 从塔内到达目的区的过程，不是四魔像试炼、整章策略或 3C 成绩。正常仪式与死者笔记是**两种互斥开场**，不把前者续写成队伍杀了五人。50/25/25 权重不变。

## 使用与权限

仓库根目录：`PYTHONHASHSEED=0 python -B -m unittest discover -s tests -p test_adventure_allies.py -v`。线程池为 1，使用外层给定的 CPU 绑定。`allies_edition.build(work)` 在仓库外构建内容寻址的独立包；从包内 `adventure/allies.mjs` 导入 `openAlliesTransit`。

```js
const episode = openAlliesTransit({route:'ritual', seed:2026, readyAt:0});
const wizard = episode.control('wizard'); // 仅把这个控制器交给角色策略
wizard.execute(wizard.candidates().find(d => d.adapterId === 'request-ritual'));
wizard.advance(599);                      // 仍在 V4
wizard.advance(600);                      // 同刻事件先于完成
wizard.view().visible.zone;               // 正常实例：Mouth of Despair
```

`advance` 接受绝对秒数。`view()` 不产生新知识；`candidates()` 只发本人声明句柄，不是原 Session 票。执行回执的 `status` 区分 `begin`、`completion`、`failure`，不公开全局 actionId；`begin` 不能作为送达或收件凭据。`episode.authority` 含原 Actor、IO、Session、库存及审计，只给可信宿主和回归测试，不是隔离沙箱。

## 来源、人物与局部位置

- 英文来源固定为 `59e39dfbedd660ddaa044eed05972fe52c1b1f0c`。实际解析与规范 JSON 对象 SHA 在 `allies_edition.py::PINS`；发行中的 `adventure/allies.json` 记录对象、SourceRef、文档与对象指纹。AUD 第 5 章固定五人、塔门／照明、四天／明日的研究日程、V5e 床上实物和 Study，第 6 章固定对话、十分钟与未完成笔记的逐人结果。XMM Archmage、XPHB Study、Concentration 及沿用的 turn/custody 规则各有独立来源。构建时另核父仓库 gitlink、源 HEAD，以及读取文件与原提交字节相同。
- 四位 15 级 Wizard、Cleric、Warlock、Rogue，pick 均为 `职业:15:0:0:0:0`。由来源 Party 实际创建和登记；限定库存每人一只行囊、法师自己的法术书。Magical Cunning 已用，Divine Intervention 还差一次长休。常规体型、两手、伙伴愿意接物、能说话时可沟通、普通零 HP 昏迷且无独立睡眠效果，是此实例条件；未据此推定通用角色全能力。
- 图据为已核对尺标的 Map 5.1，4096×2650，图源提交 `3eebc33c11495623b6b5022c041fa086897e3822`；代码中的位置是下述局部测量约定。Interior/Apex 每格 5 ft，Top/Side 每格 25 ft。代码 `approach` 只绑定 Interior 的**项目局部轴**：V5e 门前、仍在 V4 的接触点 `(0,0)` → 未锁门 `(1,0)` → V5e 可触及床上实物处 `(2,0)`。双向边每程 10 ft，**不是中央仪式桌、楼梯或 V4 任意一点到床侧的全程**。这不是墙或像素实测，不以 JSON `scale=2` 推尺标。两种开场不靠这条边接成前后剧情。
- 门起初闭合；有空手时可在移动中用首次环境互动开门。过门走实际移动预算，含力竭减速。已移动且尚未互动时可随移动取放一次，否则独立物件操作用本人的 main。实际 give/drop/take/hold/stow 走唯一 casting inventory；V4 桌、其他卧室财物不登记成床上材料。

## 准备好的五名法师

Abadesh、Darvyn Yev、Iorru、Sabinia Dau、Zeil 是各自有身份、170 HP 状态、IO 和活动的源 Archmage NPC，不是五个替身 PC。`agreement`、`readyAt`、`startZones` 是条件输入，不代表本队已完成研究或交涉。未自动接受 Dau 的调查请求、未赠 40,000 GP 或水晶球。

请求完成只启动五份同 Session 的 600 秒 `exclusive` 工作，既不套 Teleport/Gate 的成本，也不要求专注。末位操作人复核其余四份真实完成、用时、在场人员和当前状态；只移动四个原 PC，五人留塔，所持实物和资源连续。未到研究日期／初始少人是请求失败；第 599 秒不是到达。正 HP 普通伤不假造专注中断。作业时离队、NPC 失能、恰逢截止均无整队交付，保留实际 elapsed。最低人数、局部通行、续做与费用未绑定，不作 RAW 失败或免费完成。

裁判 NPC 事件须在开场提供完整的 `{at,target,damage,incapacitate}`。合法的仅失能事件用 `damage:0`；漏字段不接纳。即使可信宿主绕过开场，底层已记录未决执行也不能换成确定抵达。

## 死者的笔记：DC 决定伤害，不决定通行

`route:'notes'` 给定五人已死且 V5e 可接近。现场唯一笔记和符文骨、粉末、药液材料组分开，可真正转手；未设原文没有的每人一套或消耗数。现场物件可达且笔记可读时即可照读；`unreadable` 是项目输入。Study 是本人 main 和 DC15 Intelligence (Arcana)，成功仅本人识别；不是 DC20 的门票，失败后仍可直接照读。实际解释占本人 6 秒 main，听者须在场，真实 `resolve` 并 `receive` 才获知。

逐人 main、逐人 DC20，用同一骰流、当前 Arcana 加值／下限／已绑定优势、每层力竭 −2。成功 5d8，失败 10d8 Force，**两者都实际到达**。central Thaymount 在此实例取作裂隙目的区，不宣称死者段另定精确格位。Session 先安装 transfer 并记录 completion，同钟私有 `arrival-force` 据该 actionId 核验从床侧到目的区的真实变化，再以已掷伤害调用 `Actor.hit`、处理 temp/HP/专注，并在已安装位置自动落物；KO 不倒销传送。

v2 在此包的普通受伤专注分支保留既有 `barbsTest`、CON 豁免加值和 DC `min(30,max(10,floor(damage/2)))`，只对 D20 总值扣 `2×exhaust`。不增加未证实已取得的优势、加值或重掷。零 HP 昏迷或死亡者没有当前视觉投影，也不因别人移动增加目视知识；既有记忆保留，真实复醒可以重新观察。单纯正 HP 失能不能据此判盲。

未花费的旧工具票在本人离开后即失效，走回也要重新报价；这不耗游戏动作或时间。真被拿走的笔记／材料会使旧票失效；闭门另一侧的无关持物不改变本人 Study 或其回执。地点只认证床侧正常施作，不裁定远程抄本、替代材料或活法师拒绝时偷笔记。

## 已验与未验

最终 Cold 1/1、包内 Node 18/18，含原 12 例。seed 2026：法师先实付一笔槽，带 9 点旧伤和 4 temp；四人依次过门并照读，Arcana **26/9/8/19**，Force **24/43/43/38**，落地 HP **78/80/80/70**。这是一条连续轨迹，不是成功率。v1 冻结原见证的 5/5 是复现错误，新期望和兼容检查见 [执行记录](../../docs/work-notes/2026-12-09-adventure-policy-completeness.md)。旧开发中 `e.now`/`e.at` 错误曾使第 600 秒缺前四份完成证据；修正读审计 `at` 后才有正常完成，没有删去该守卫。

笔记窗口 t=0、6、…、36，最迟观察至 42 秒；后续普通死亡豁免用原 Actor，带未绑定修正时停止，不把零 HP 无限冻结以推出任务结果。未实作通用 Force 抗性／免疫／反应、所有生死及正 HP 昏迷来源、NPC 普通战斗施法、长期休整或完整地图；没有推演海湾、30 英里航程及四船中本题两船的身份／船期／命令。缺口不是规则禁止，也不计零分。
