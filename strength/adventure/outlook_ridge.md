# 4E · 18 级：越过观景台，抵达甲壳脊

本页保留原来的失窃追踪条件。新评测的三个入口、提前获胜和空手撤走如何验收，见[圣所交接](sanctum.md)。

这是 `outlook` 的子版本，不重开队伍。入口仍是卡斯已夺走完整法杖、两位法师留下休养的条件快照，不冒充已执行前八章。主持端调用 `openOutlookRidge()`，玩家只拿自己的 `seat(id)`；下降、追踪、行路、先攻、伤害、火把、短休和玛莱娜的答话都走同一时钟。原版本仍可单独运行，只到 150 尺岩架。没有凭空增加绳索、法术付款、钟琴或神器保管权。

## 原书与本项目的选择

- 《维克那：毁灭前夕》第 9 章 `474`：问玛莱娜发生了什么，实际听完她对早先异样举止的叙述，才学到秘密；不必治疗两巫，也不掷社交检定。望见卡斯留下的痕迹不会授予这个秘密；某人亲耳听到也不等于全员都听到。
- `476–47d`：风灭非魔法明火，洞窟有昏暗光照；先到 150 尺岩架，再往下 50 尺到 100 尺岩架，然后才到地面。北边有五处间歇泉。原书允许裁判布置崖脚两只德格洛斯魔和两只弗拉佐克魔；看见人就攻击，看到交战会加入。`47d–47f` 给出向西北的线索：察觉 DC 20 听战声、生存 DC 16 辨靴印、调查 DC 14 找到三具尸体与血迹；审问恶魔是另一条原书路线，尚未接入。
- `480` 接第 10 章 p.175–176（`482/485/486/487/488`）：实际到甲壳脊的崖顶，望见雾中的塔楼、半淹城堡、巨蛛残骸和交战双方。就在残骸旁有一只 Quavilithku 和三只 Kakkuu 在挖掩体；暴露的一侧可被它们发觉，交接到下一场的先攻，而不是宣布打赢。Vaeve 起初藏着，不自动说话，找卡斯、判明仪式地点也不是本级达成条件。不在交接时升级或恢复资源。
- **项目地形**：原书不给本段行军里程。子版本用若干带实测步程的路段连接窄岩架、两个悬崖落脚点、崖脚、泉区或岩屏岔路及甲壳脊。各段三维坐标、岩屏遮挡、两处残骸查看点、敌人摆位和初次进入视线的位置是本次运行的条件，不是图 9.1 的精确拓绘。西壁有牢靠手脚点，东壁滑处要过运动 DC 15；失败不能下降。两段攀爬每尺多花一尺移动；不用攀爬速度或装备。岩径可缓走观察，远路用 2024 PHB 的普通／慢速分钟距离折算。慢行不自动隐形；暴露时用实际隐匿对敌人被动察觉。看、听、行进各受位置限制。航向并非锁钥：不知道卡斯方向时也可自行选择岔路，但走进断头路不算抵达。
- **项目泉区裁定**：到离泉眼 30 尺处掷先攻；首次喷发在接下来第 6 秒的先攻 20，此后每 6 秒依次轮到一处；同秒先结算泉、再完成动作。每次只伤到该泉 5 尺内的人（含走在路段上的人）：敏捷 DC 18，8d10 力场伤害，成功减半；游荡者反射闪避按其状态结算。走岩屏可以绕开。对暴露的敌对接触，在实际察觉与先攻后交主持人；没有跳跃到战胜敌人或得到口供的动作。非战斗时段不是通用逐回合战斗模拟。

新引用在 `outlook_ridge_sources.json`（文档 SHA-256、对象指针和 SHA-256），旧入口沿用 `outlook_sources.json`；导入时用已提交的公开数据核对。`outlook_ridge_rules.py` 核对现用 `card_contracts.mjs` 和 `cards.md`，不借用 19、20 级的目标或结算。18 级照原合同：同一队员在失窃观察后实际到观景台、再到甲壳脊，70%；实际得到秘密，独立 30%。不是每个角色都必须抵达，也没有额外强制检定。`observationSeconds` 默认 4800（从开场计秒），是项目观察截止，不是书上的卡斯撤退或传送门关闭时点；截止前总分未结算。不可把未接入的玩法当成规则禁止或正式排行成绩。

## 运行

```text
python -B -m strength.adventure.outlook_ridge_edition --work /tmp/outlook-ridge
python -B -m unittest discover -s tests -p 'test_adventure_outlook*.py' -v
```

第一条命令打印子版本目录。从该目录的 `adventure/outlook_ridge.mjs` 导入，报价、提交、推进的调用与原版本相同：

```js
const h = openOutlookRidge({replySeconds: 6, litTorch: 'Rogue'});
const s = h.seat('Rogue');
const doAction = d => h.advance(s.start(s.quote(d)).due);
doAction({adapterId:'ask'});
h.advance(h.now() + 6);
for (const to of [[-1,-1],[0,-1],[0,0]]) doAction({adapterId:'step',to});
doAction({adapterId:'cross'});
doAction({adapterId:'land'});
for (const to of [[0,1],[-1,1],[-2,1],[-3,1]]) doAction({adapterId:'step',to});
for (const to of ['West Bench','Cliff Foot']) doAction({adapterId:'travel',to});
const walk = to => doAction({adapterId:'travel',to,pace:'normal'});
walk('West Sign');
doAction({adapterId:'seek-trail',method:'tracks'});
for (const to of ['Stone Bypass','North Trail','Fork','Screened Spur','Carapace-Ridge']) walk(to);
console.log(h.report().ridge.arrivals); // 当前队员的实际位置、交接时刻与资源
h.advance(h.report().ridge.observationSeconds);
console.log(h.report().objectives); // 此次运行的合同结果，不入榜
```

可用 `view().visible.trails` / `trailSearch` 查看本席能走的相邻路段或能查的线索；`nextRidgeAction` 只把这些选择变成声明。主持报告另含尚不可给角色看的交战资料、实际事件与余量。追到崖顶不是发现卡斯藏身点，也不表示盾形巨蛛旁的敌人已除掉。攀岩外的施法旅行、救援、攀落、技能辅助、恶魔战斗与受降、山脊战斗及 Vaeve 后续对话均未实作；拒绝这些声明不扣法术位、不造事实。遇到未接的崖脚战斗，以缺口记载而不是判作失败。
