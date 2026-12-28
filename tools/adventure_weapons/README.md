# 十三级战士的出手、命中和后续

[读数与范围](../../docs/work-notes/2026-12-28-weapons.md) · [离线比较](../../docs/work-notes/weapons-20261228/compare.html) · [原来的长剑对照](../../docs/work-notes/2026-12-26-ability-review.md)

两批各 286 组同伴，同一批同一席位，固定五尺和交替量距分开计算。角色卡与历史执行入口不变。本程序只在受控重放时接入新决策，不能直接用于发布排名。

## 核对随附记录

从项目根目录运行，使用 Python 3.12 和仓库锁定的公开子模块。复核已经存下的结果不用重新施放法术、构建向量库或编译寻路。只读程序不会写入项目。

```bash
export DND5R_SOURCE_ONLY_ROSTER=1 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD/tools/adventure_weapons:$PWD/tools/adventure_anchors:$PWD/tools/adventure_exact:$PWD:$PWD/tests"
lab="$PWD/tools/adventure_weapons"
python3 -B "$lab/checks.py"
```

[核对程序](checks.py)重新读取规则指纹、三份旧记录和本轮的开局，逐项核对武器选择、首个分歧、消耗、换目标、脱险、未决和时间表。运行时间是观测值，验收比较行动与结果。每次实际重跑会有不同的秒数。

## 从同一批开局重跑

按[民团的输入说明](../../strength/adventure/relay_trials.md#复算)准备九份公开资料，生成到 `relay_hands` 即可。令 `roles` 指向这个输入目录。所需文件与原始摘要在 [cohorts.py](cohorts.py)。若 SQLite 的文件字节版本不同，先核对来源，不能直接跳过验收。本轮按 Linux 下 16 个可用物理核心计时，另需 Node.js 和支持 C++17 的 g++。先设置上面的环境，然后顺序执行。不要把临时目录建在同步区。

```bash
set -euo pipefail
w=$(mktemp -d /tmp/5r-weapons.XXXXXXXX)
export TMPDIR="$w" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
cp -R "$roles" "$w/roles"
mkdir "$w/all" "$w/steel"
python3 -B "$lab/cohorts.py" "$w/roles" "$w/baseline.json"
python3 -B "$lab/replay.py" "$w/roles" "$w/all"
python3 -B "$lab/replay.py" "$w/roles" "$w/steel" --great
python3 -B "$lab/one_choice.py" "$w/roles" "$w/all/direct" "$w/one"
python3 -B "$lab/evidence.py" pack "$w" "$w/records"
for trial in cold parent resume hot lookup checked routes light hybrid
do
  python3 -B "$lab/hot.py" "$w/roles" "$w/all/direct" "$w/hot" "$trial"
done
python3 -B "$lab/precision.py" "$w/roles" "$w/all/direct" "$w/hot/parent" "$w/records/precision.jsonl.xz"
for method in fresh compact
do
  python3 -B "$lab/handover.py" "$w/roles" "$w/all/direct" "$w/hot/parent" "$w/$method" "$method"
done
mkdir "$w/confirm"
python3 -B "$lab/handover.py" "$w/roles" "$w/all/direct" "$w/hot/parent" "$w/confirm/compact" compact
python3 -B "$lab/hot.py" "$w/roles" "$w/all/direct" "$w/confirm" cold
python3 -B "$lab/evidence.py" finish "$w" "$w/records"
python3 -B "$lab/display.py" "$w/records"
python3 -B "$lab/checks.py" "$w/records"
```

各批从空目录开始。在核验原程序与候选程序时，若遇缺档、身份或时钟冲突，整批停止并查原因。路线加速异常时先隔离加速实现，回到完整程序核对。若确定固定五尺本身有严重距离、范围或几何问题，走[项目量距回退流程](../../strength/adventure/grid.md)，不按路线选分。

## 保留本职记录

[shelf.py](shelf.py) 可把这次已核对的本职记录合成一个本机文件。将第一条输出的文件摘要另存为 `stamp`。恢复时使用创建者另存的摘要和不存在的新目录。恢复时只解析 JSON，校验每条还原后的压缩字节，全部通过才写目录索引。输入、控制程序或解释器版本变化时重新生成。不要把签名不一致的档案强行套进当前程序。

```bash
python3 -B "$lab/shelf.py" seal "$w/hot/parent" "$w/all/direct" "$w/fighter.jsonl.xz"
python3 -B "$lab/shelf.py" recover "$w/fighter.jsonl.xz" "$stamp" "$w/recovered"
diff -qr "$w/recovered" "$w/hot/parent"
```

## 怎么读

- [decisions.py](decisions.py) 只读取本次行动可见的信息。装备和每次出手机会分别登记。未消耗的维京人加伤能影响选剑，已经花过就不再考虑。选人的规则只表达一组可测试的偏好。
- [scene.py](scene.py) 先安排靠近或停留，再按实际位置选择攻击。原战斗程序继续结算掷骰、防御、倒地和后续。即使没有命中，也要检查消耗、手持物、究明攻击和擦掠。
- [replay.py](replay.py) 比较完整执行、顺序共用、倒序共用。遇到第一个不同的动作或会触发的不同效果就分开跑。这里为稳妥起见从相应任务开头重放，未声称能直接从任意攻击点恢复。
- [one_choice.py](one_choice.py) 在两个方向各做一次干预。比较时只替换第一处不同的攻击选择，其后让原策略根据新现场继续判断。不能拿这次落空作为介入理由。
- [hot.py](hot.py) 单独核对本职预计算和税站重复。只允许从指定的本职到同装备、同队友、同部署的一项维京人能力。遇到职业改变出发准备、移动、分工、防御或资源预留的情况，需要另作核对。对照时在计算完成后才读取独立重放的结果。
- [precision.py](precision.py) 只在两把剑都能抽出时，改用攻击加值较高的短剑。按已经决定要打的目标执行，对照同一组本职记录，未改动精通名单和费用。
- [handover.py](handover.py) 保留到站前的现场，核对同一次到站在补录后续时能否重用，另跑不复用山路的对照。
- [tally.py](tally.py) 只在真实抵达税站时算八次后段。山路的每名民兵占整题十二分之一，交石占十二分之九。原队的生还、死亡和安危未决各自保留。巨像的两个取件安排单列，主条件用原分工。

压缩档每行依次为开局序号、配法、量距、种子、席位、独立执行、单次干预、旧组标记和各次共用记录。独立执行中的编号 `-1` 对应巨像，`0` 对应民团首次，`1…7` 是到站后的重复。每项保存完整返回与行动的摘要、各自选择的摘要、终点数据、到站凭证和计数。另存首个分歧的双方出手与未触发的声明差异。档案只供复核这些读数，重建全部战局需用上面的实际程序。
