# 从交付需要什么，到四人的可用分工

[结论和反例](../../../docs/work-notes/2026-12-30-discovery.md) · [事前边界](plan.md) · [上一轮原始凭据的生成方法](../README.md)

这一组离线程序不接正式求解器。交付动作的两个直接前提和动作种类由人标注。逐人产生分工、实际决定、执行、验收分开。只验证到引擎前原班四人到齐，原有准备、后续接手顺序和任务终点不变。

1. `source.py` 对上两批 572 个开局的归档摘要。可会合的整队须在上一轮的 `meeting` 中核过清醒、在场、可移动和站立。只交出席号、当时持有者、量距、位置、可会合格、速度、负重余量、能否交接及能否先试。席号只用于认人。不能从旧档里缺少的行动资格自行推定成功。
2. `isolate.py` 只读上一步的文件，调用标准库和 `offers.py`。两个必要条件来自同一交付。保留在手物件，或在本次会合交接。尚未取到的物件由能执行者先试。动作自身留在原有接触流程执行。算法里的零轮指没有额外交接时间。不能沿同伴、法术位、物资等共享关系扩成更长的搜索。限制在本决定、四个角色、两个直接条件。
3. `inspect_plans.py` 在输出已经写完的前提下，用不同写法逐个移动持有关系后再指定首选，核对人选、组合和成本。再解开原档标签。旧单改只在已有结果的两人子集计算。当两个旧方案选同一个人，即使留下两个旧标签也只算一种实际分工。另按预定段落选出待补查的开局。未从目标批结果选人。
4. `execute.py` 从同一批卡重新走到共用起点。两处预设联合分工的旧方法若被调用，立即报错。另用实际会合、交接费用和已固定的指派。原绳索、激励、施法、伤害、接手、撤离和交付继续运行。加值、物品、顺序、时间、付款和每一位队友的状态按原分支记录。持续核对出发凭据和原世界未被改写。
5. `compare.py` 读回前述结果，对上旧档的实际交接前后、顺序、起点与终点时钟、逐人付款、人员掩码和其余 35 列。旧 39 列中只去掉四项依赖旧标签的记录 `assigned`、`exchange`、`holdFast`、`who`。独立按实际持有者和轮数核费。补查的分工也做行动和终点一致性检查，没有用未执行时的估计值计算成功。
6. `cross_check.py` 是看过结果后单独提出的反例复核。只对旧档存在异人交付而原两位兼任均没确认的 12 条记录补两条未见的兼任路径。此层不能作为另一批无偏样本。

## 复算

Python 3.12，Linux，原研究树根。按上一轮准备 `ROLES`。只需两批 `priceMainA`、`priceMainB` 的原始目录，在同步区外打成未压缩 tar，包括 `choice-price/priceMainA/done.json`、`choice-price/priceMainA/0.gz` 等原始路径。按每个文件的内容摘要核对，耗时不同不影响匹配。核对原作与角色源版后再执行。每条命令是单物理核受保护负载，输出目录须全新。

```bash
set -eu
export PYTHONPATH="$PWD/tools/adventure_assignment:$PWD"
export PYTHONDONTWRITEBYTECODE=1 DND5R_SOURCE_ONLY_ROSTER=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
here=tools/adventure_assignment/discovery
d=$(mktemp -d)
export TMPDIR="$d"
python -B "$here/measure.py" source "$ARCHIVE" "$d/seen"
python -B "$here/measure.py" isolate "$d/seen" "$d/proposed"
python -B "$here/measure.py" inspect_plans "$ARCHIVE" "$d/seen" "$d/proposed" "$d/checked"
python -B "$here/measure.py" execute "$ROLES" "$d/checked/requests.json" "$d/live"
python -B "$here/measure.py" compare "$ARCHIVE" "$d/checked" "$d/live" "$d/verified"
python -B "$here/measure.py" cross_check "$ARCHIVE" "$d/proposed" "$ROLES" "$d/cross.json"
python -B -m unittest discover -s tests -p 'test_adventure_discovery.py'
```

## 读表

- `coverage.json` 的 0、1 表示第一、第二批，`both` 表示合计。排除对照的列依次为量距、给依据的批、被测批、范围和指标。`byRole` 不含替补，`all` 先合计含替补的 41 个位置。`either`、`both`、`ties` 分别要求至少一项严格改善、两项严格改善、至少一项不差。各自的 `Only` 为被删选项在旧四种中独自确认交付的次数，`Gained` 与 `Lost` 则对原分工。空计数为零。
- `trial.json` 的 `prior` 和 `new` 按不同分工计数。`priorAny`、`moreAny`、`availableExtra`、`oldOnly` 按现场计数，依次表示旧组有交付、新组有交付、仅新组有、仅旧组有。`jointOnly` 要求所有确认交付的分工均更换了原首选负责的两项任务。没有把未确认当成必败。
- `cases.json.gz` 按原始下标、参评位置、配法序号、三名同伴、两种量距排列。`choices` 每条依次为分工、是否原来已有、终点指标、实际凭据摘要、最初取到第三块的人与结束时的第二块持有人、人员掩码。分工为保管人、首选、交接轮数，人物从 0 起算。最初取到者与最终保管人从 1 起算，0 表示无人。六个掩码分别为在外、有生命、稳定、死亡、过门、进场前缺席。
- `counterexample.json` 是独立反查。每条列原始下标、参评位置、量距、是否另有兼任分工确认交付、六份分工、原始交接凭据。`timing.json` 列单进程实测、温控、原输入和程序摘要。时间和进程峰值不参与评分。
