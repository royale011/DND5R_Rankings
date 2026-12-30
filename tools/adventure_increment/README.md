# 从本职基准加入一个子职

[试算记录](../../docs/work-notes/2026-12-29-increment.md) · [上轮起点](../adventure_newcomer/README.md) · [支付和决策复核](../../docs/work-notes/2026-12-30-verification.md)

本目录是可复核的实验。没有正式评分入口。只读同版的三份公共输入和已经签收的队友卡。人物卡、投骰库、行动菜单与回执另建。途中任何一次核验失败都不要用该批试算替代评测。不要把 `trial-only`、尝试过改变求解算法的库或旧版子职成品放进本职基准。

## 环境

本次主机用 Linux、Python 3.12、Node 和 g++。在项目根目录使用本机受控物理核。把 `shared` 指向只含 v2.41.4 的 `public-scope.csv`、`resource-index.sqlite3` 和 `resource-manifest.json` 的隔离副本。把 `roster` 指向上轮同一套已核过的候选人物输入包，含 `hands health body casts party prices stock controls arms`，不能拿评测得分替代。全套资源、运行时、源文和同伴输入要在本地已有，仓库不复制这些材料。仅核对归档无需启动长跑。

```bash
export PYTHONPATH="$PWD:$PWD/tests" PYTHONDONTWRITEBYTECODE=1
export DND5R_SOURCE_ONLY_ROSTER=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export UV_THREADPOOL_SIZE=1 NODE_OPTIONS=--v8-pool-size=1
python3 -m unittest test_adventure_increment test_newcomer test_adventure_verification
python3 -m strength.node_memory
t=$(mktemp -d /tmp/5r-subclass.XXXXXXXX)
u="$PWD/tools/adventure_increment"
export TMPDIR="$t"
mkdir "$t/monitor" "$t/out" "$t/fixed" "$t/rules"
cp tools/adventure_native/{devices,placement,packet}.py tools/adventure_structures/host_compare.py strength/physical_workers.py "$t/monitor/"
cp "$shared"/{public-scope.csv,resource-index.sqlite3,resource-manifest.json} "$t/rules/"
```

使用现有 `devices.guarded` 主机互斥、接电、温度和负载监测。该入口面向具有相应传感器和物理核租约的本地 Linux 试验机。缺少条件时不要绕过保护。运行中保留主盘 301 GiB 以上，临时卷 6 GiB 以上，并遵守本机内存预算。对长批次，若同一场超过一次温控恢复窗口则保留在场证据，未经确认的行不签收。另在批次之间等待温度回落。同主机各试算串行，把已选的单核、双核、四核与测试用的核集合分别放进 `one`、`two`、`four` 和 `pool`。这些值必须来自 `strength.physical_workers.physical_cpus()`。每次用新目录和新标签。

```bash
run_increment_trial() {
  local tag="$1" cores="$2"
  shift 2
  taskset -c "$cores" python3 -B "$u/guard.py" "$t/monitor" "$t/$tag.json" python3 -B "$@"
}
hero=Fighter/Champion/XPHB
life='Cleric/Life Domain/XPHB'
evoker=Wizard/Evoker/XPHB
```

## 伤害与投骰

`meter.py` 核对实际 Python 执行器的源码摘要，在独立的执行副本里插入计时。按角色原有行动、份额、256 次初筛、8,192 次复测和后续 2,048 次任务执行。无本职输入时从空库开始。指定本职时仅给本次对应的物理作业库追加一个只读查询来源。仪器保留进程内命中和批内重复计数。最先两次勇士计时时还没保存逐次地址，`reissue.py` 据已签收的数值应答重走原菜单并检查完全相同的最终签名和作业集合。

```bash
run_increment_trial rootjob "$one" -m strength.damage.rebuild run --shared "$t/rules" --output "$t/root13" --identity Fighter --levels 13 --source-revision v2.41.4
run_increment_trial firstcold "$one" "$u/meter.py" "$t/firstcold" "$t/rules" "$hero" -
run_increment_trial firstwarm "$one" "$u/meter.py" "$t/firstwarm" "$t/rules" "$hero" "$t/root13"
run_increment_trial queries "$one" "$u/reissue.py" "$t/rules" "$t/firstcold" "$t/dice"
run_increment_trial diceTime "$one" "$u/reissue_time.py" "$t/firstcold" "$t/dice/work.jsonl" "$t/dice/types.json"
python3 "$u/finite.py" "$t/root13" "$t/dice" "$t/firstcold" "$t/diceTime.json" "$t/fixed-new"
cp "$t/fixed-new"/{class.json,jobs} "$t/fixed/"
g++ -std=c++17 -O3 -fno-fast-math -ffp-contract=off -Wall -Wextra -Werror "$u/absorb.cpp" -o "$t/fixed/solve"
run_increment_trial lawStable "$one" "$u/numerical.py" "$t/fixed/solve" "$t/fixed" "$t/firstcold"
python3 "$u/law_report.py" "$t" "$t/out" ledger
```

单目标分析先比完整分布和过杀合并。按原顺序保存已达到目标生命上限的概率，同时继续递推下一击的优势、重掷、充能和未截断期望。小例穷举包括未用到的掷骰，不调用模拟器。Windows 验证包另用 `portable_law.py`。在空闲且已授权的第二节点，用全新临时目录放入同一 `jobs`、只含十六进制摘要的 `jobs.sha256`、`absorb.cpp`、`law_values.py`、`portable_law.py`、上面 monitor 下的文件和 `strength/node_memory.py`。核对摘要后从该目录运行 `python -IB portable_law.py`。把输出 JSON 与 `values.gz` 放在第一节点的 `$t/pc/win.json` 和 `$t/pc/values.gz` 下，给 `law_report.py` 的 `ledger` 追加 `remote` 核对全部值。

```bash
for row in 'stableFixed keep' 'stableChoose choose' 'stableCap incremental' 'stableFull incrementalFull'; do
  read -r tag method <<< "$row"
  run_increment_trial "$tag" "$one" "$u/reselect.py" "$t/rules" "$t/firstcold" "$t/root13" "$t/fixed/solve" "$t/stable-$method" "$method"
done
```

前两次仅用于观察留选变化，已知且不适合解析计算的原作业可以查回执。后两次才从同一个已签收的战士本职开始走完整六栏。早期不稳定的两个结果保留在 `selections.json.xz` 的 `path-*` 项，作为浮点反例。重新运行不需要恢复有缺陷的程序。

```bash
for row in 'lifeCold L -' 'evokerCold E -' 'baseCleric C -' 'baseWizard W -' 'lifeWarm L baseCleric' 'evokerWarm E baseWizard'; do
  read -r tag who base <<< "$row"
  case "$who" in
    L) name="$life" ;;
    E) name="$evoker" ;;
    C) name=Cleric ;;
    W) name=Wizard ;;
  esac
  if [ "$base" != - ]; then base="$t/$base"; fi
  run_increment_trial "$tag" "$one" "$u/meter.py" "$t/$tag" "$t/rules" "$name" "$base"
done
python3 "$u/dpr_report.py" "$t" "$t/out"
```

## 同时领到相同的作业

`exchange.py` 的每个进程负责一个身份，独立执行全部选择、支付和验证。每次只处理当时已发出的、没有在本地和给定基准命中的请求。完整物理输入再连同计算核、采样次数和种子核对。状态扩展作业不走此次跨进程复用。实验中若出现冲突或伙伴没有确认应答，整次结果作废，仍可使用原独算。例子使用双核，同时处理近战和远程范围栏。

```bash
labels=()
for mode in local finished ready; do
  tag="joinfighter${mode}1"
  run_increment_trial "$tag" "$two" "$u/exchange.py" "$t" "$tag" "$mode" close_aoe,ranged_aoe "$hero" - 'Fighter/Psi Warrior/XPHB' -
  labels+=("$tag")
done
python3 "$u/dpr_report.py" "$t" "$t/out" "${labels[@]}"
```

把每个身份后面的 `-` 换成 `root13`，用不同标签再跑一次，即可检查同版本职已有时剩余的重复。接收者先交回自己负责的部分，再等尚未交付的相同请求，避免两端相互等待。

## 三级山门

先用题卡签名、原守军版本、撤回和苏醒规则重建世界。补齐可追溯的装备和已付费角色输入，合并施法资格时保留山路专用的受伤与反应结算。未接入的角色手段和其它进山路线仍有缺口。生产任务不能直接采用这些结果。

```bash
run_increment_trial gateInputs "$one" "$u/gate_base.py" "$t/gate"
run_increment_trial choices "$one" "$u/stage_opening.py" "$t/cards3"
run_increment_trial bind "$one" "$u/gate_patch.py" "$t/gate" "$t/cards3" "$t/edition"
run_increment_trial orders "$one" "$u/door_jobs.py" "$t/gate" "$t/cards3" "$t/orders"
run_increment_trial pilot "$two" "$u/gate_pool.py" "$t/edition" "$t/orders" "$t/pilot-data" pilot
D5R_ORIGINAL=yes D5R_CHECK_LOG=yes run_increment_trial control "$two" "$u/gate_pool.py" "$t/edition" "$t/orders" "$t/control-data" pilot
PYTHONPATH="$u:$PYTHONPATH" python3 -c 'from gate_report import compare_trials,Path,sys;compare_trials(Path(sys.argv[1]),["pilot","control"])' "$t"
run_increment_trial gateF "$two" "$u/gate_pool.py" "$t/edition" "$t/orders" "$t/gateF-data" "$hero" 32
run_increment_trial gateL "$two" "$u/gate_pool.py" "$t/edition" "$t/orders" "$t/gateL-data" "$life" 32
run_increment_trial gateE "$two" "$u/gate_pool.py" "$t/edition" "$t/orders" "$t/gateE-data" "$evoker" 32
run_increment_trial gateBase "$two" "$u/gate_pool.py" "$t/edition" "$t/orders" "$t/gateBase-data" baselines 32
python3 "$u/gate_report.py" "$t" "$t/orders" "$t/out" gateF gateL gateE gateBase
```

`D5R_SNAPSHOT=prior` 只关闭第二次优化。`D5R_ORIGINAL=yes` 不使用两次快照优化。`D5R_CHECK_LOG=yes` 把每一项记录还原后再核对。以上都使用同一份题目和法术资格。单个运行的身份与目录不得互换。`door_profile.py` 额外读取世界目录、开局目录和全新的采样输出目录，核对反序执行。`admission_check.py` 只供复查现场保留的旧版未完成批次。新环境请检查 `gate-checks.json`，不必重现错误。

## 重新生成二十级输入与十三级同伴轮换

每个目标都从本版职业和子职原始条目重新开始，遍历一级至二十级。在三级起逐项产生角色、本职和普通替补的四种准备窗口与四种库存输入。十三等级用本次约定的一种窗口和库存，各自全数展开。重建输入包时以等级与来源对应，不按原数组下标猜测。程序必须还能通过已有的完整卡包签名。

```bash
for i in 0 1 2; do
  run_increment_trial "prepare$i" "$one" "$u/prepare13.py" "$i" "$t/role$i"
done
run_increment_trial replace "$one" "$u/prepare13.py" replace "$roster" "$t" "$t/signed13"
export PYTHONHASHSEED=0
for row in 'fieldProbe pilot' 'fieldCold controls' 'fieldBase pair' 'fieldWarm increment fieldBase' 'fieldEdit edit fieldCold' 'fieldOld editFull' 'fieldC cleric' 'fieldW wizard'; do
  read -r tag variant prior <<< "$row"
  args=()
  if [ -n "$prior" ]; then args+=("$t/$prior-data"); fi
  run_increment_trial "$tag" "$four" "$u/rotate13.py" "$t/signed13" "$t/$tag-data" "$variant" "${args[@]}"
done
python3 "$u/field_report.py" "$t" docs/work-notes/newcomer-20261229 "$t/out/field.json" fieldCold fieldBase fieldWarm fieldEdit fieldOld fieldC fieldW
```

原型在同一运行环境留住每个开局的原始回答。目录有变动、代码与同伴不一致、观察顺序或量距失配、回执不全时不能借用。一条改动可能改变整支队伍在开局前的选择。具体输入在 `rotate13.py` 的 `inputs_seal` 与 `binding`，局部特性在 `caster13.py`。收到角色能力更新时先回查依赖。不能把事后观察到的两条轨迹相同当作下次可以跳过的证明。


## 分开核验跨角色与单篇等待

下列步骤不改变正式库。先有已签收的本职，后启动新子职。`catalogue.py` 把本职行动目录备份到隔离的目标目录，在原有投骰查询之前使用原生行动匹配和付款核验。身份卡、实际付款、优先级与最终原值必须和空库独算一致。遇到不一致就拒收这次试算，保留原来的独算结果。

```bash
run_increment_trial soloF "$four" "$u/rotate13.py" "$t/signed13" "$t/soloF-data" fighter
run_increment_trial soloC "$four" "$u/rotate13.py" "$t/signed13" "$t/soloC-data" life
run_increment_trial soloW "$four" "$u/rotate13.py" "$t/signed13" "$t/soloW-data" evoker
run_increment_trial menuL "$one" "$u/catalogue.py" "$t" menuL baseCleric "$life"
run_increment_trial menuF "$one" "$u/catalogue.py" "$t" menuF root13 "$hero"
run_increment_trial menuE "$one" "$u/catalogue.py" "$t" menuE baseWizard "$evoker"
python3 "$u/catalogue.py" check "$t" "$t/out"
python3 "$u/field_report.py" "$t" docs/work-notes/newcomer-20261229 "$t/field.json" fieldCold fieldBase fieldWarm fieldEdit fieldOld fieldC fieldW soloF soloC soloW
python3 "$u/grants.py" "$t/signed13" "$t/out/grants.json"
python3 "$u/branch_difference.py" "$t" "$t/out/branch.json.xz"
python3 "$u/law_report.py" "$t" "$t/out" compare
python3 "$u/budget.py" "$t" "$t/out"
python3 "$u/render.py" "$t/out"
```

`branch_difference.py` 只用于第 532 个开局的独立复核。按角色身份和资源读卡，从原世界起步。分别重放两条原路线，再单独对第一次起舞豁免做正负一的诊断干预。每次检定结束立刻还原加值。临时改动的结果不得计入评测。

仓库保留精简证据，数值作业和结果用 `xz` 包装为 UTF-8 JSON。完整程序包、法术目录、中间数据库及重跑时生成的逐场明细不入库。以下标记用于复核。

- `jobs.json.xz` 的 `columns` 给出每行含义。原始返回值按未截断伤害、有效削血、击杀概率、标准误排列。旧版解析返回的第四列是按相同试数假设的参考宽度。新版 `LAW2` 单列分布方差与回合数。空值表示不符合解析计算的条件。
- `gate.json.xz` 的 `ordered` 按开局序号、参评者、量距、不同决定和各配法证据排列。最后一项逐份保留角色选择、权重、回执摘要、完整事件与支付摘要、半分单位上下界、时钟、死亡数、该角色的事件计数和各环法术位消耗。若对照组的基准建设因热保护中断，在新目录隔离未完成包，保留已验证的原包编号与摘要，另存 `gateBase-prior.json`，之后检查每一个恢复的包。不能把恢复耗时作为冷建耗时。
- `field.json.xz` 的 `observed` 按参评者、量距、题目列出调用数、不同操作过程、首个分歧、分歧位置分布与配法份额。每个 `calls_*` 是执行器调用次数，含核实后续时重复展开的动作。每个 `with_*` 是至少出现过一次的配法与开局数。`checks` 按两批分别保留带权结果，用整数万亿分之一表示。
- `dispatch.json.xz` 对每次请求保留阶段、收到数量、新算数量、领取时间、求解与原始入库时间、归还与等待时间。另有每个角色各自核验的回执摘要。
- `timing.html` 自带数字，可离线切换。展示成功跑完的独立分段，不替代整篇测量。

## 复核支付与决策顺序

[本轮试算范围和读数](../../docs/work-notes/2026-12-30-verification.md)。下列过程仅在隔离目录执行。用上文的环境与核数设置。先生成 `$t/edition`、`$t/orders`、`$t/signed13` 和十三级原始对照。所有签名均使用实际载入版本。二次核对不以原始结果影响队伍的选择。原始十组回执都存在时才运行 `recheck_roles.py`。

```bash
live="$t/edition/$(cat "$t/edition/address")"
mkdir -p "$t/report"
cp -r "$t/orders" "$t/v2"
python3 "$u/cast_ledger.py" "$live"
python3 "$u/recheck_roles.py" "$t" "$t/report/ownership.json"
taskset -c "$one" node "$u/check_replacement.mjs" "$live" "$t/swap1.json"
for row in 'pairedDirect independent life first' 'pairedCommon share life first' 'pairedCheck share evoker first' 'reverseShared share life holdout' 'reverseSeparate independent life holdout'; do
  read -r tag method character series <<< "$row"
  run_increment_trial "$tag" "$two" "$u/twins.py" "$t" "$live" "$t/v2" "$t/signed13" "$tag" "$method" "$character" "$series"
done
python3 "$u/verify_payments.py" pair "$t" "$t/report" pairedDirect pairedCommon pairing
python3 "$u/verify_payments.py" pair "$t" "$t/report" reverseSeparate reverseShared holdout
run_increment_trial updatedBase "$two" "$u/gate_pool.py" "$t/edition" "$t/v2" "$t/updatedBase-data" baselines 32
run_increment_trial updatedF "$two" "$u/gate_pool.py" "$t/edition" "$t/v2" "$t/updatedF-data" "$hero" 32
python3 "$u/verify_payments.py" check "$t" "$t/report" pairedDirect pairedCheck updatedF updatedBase
python3 "$u/step_views.py" "$live" "$t/v2" "$t/edited2"
run_increment_trial checkViews "$one" "$u/view_checks.py" "$t/v2" "$t/edited2" "$t/checkViews-data"
python3 "$u/view_checks.py" report "$t" "$t/report/views.json" checkViews
```

`pairedCheck` 中的塑能师照常独算。复现时可全用当前版。历史预检和部分已通过包用 `pair_plan.PRIOR`，后来修正了到位后施法的目标复核。只在同一套固定原生程序和任务中，`gate_pool.py` 才允许在批大小参数后另传前一次对照包的目录，并逐包复查及保留原程序摘要。共享分组或运行期条件不明时，用原始输入重算。不要把同分、相同法术名和同样的剩余法术位当作授权。角色、余额或来源错误不能借回退签收。再次运行 `gate_pool` 前，应先在外部目录隔离未完成包，保留完整的原包与监控记录。

以下两项相互独立。解析筛选始终用独立结果目录。勇士粗筛沿用原数值内核与样本量，`roughBoth` 可查旧版的完整物理作业，之后几次拆因还可查 `roughBoth`。最后两次同条件冷算不带任何投骰库。脚本在 `/tmp` 之外的目录不会进行研究性重选。

```bash
run_increment_trial moments "$one" "$u/retention.py" laws "$t/fixed" "$t/report/laws.json"
for row in 'refKeep keep compatibility' 'refCap choose compatibility' 'refSample choose sampling-only' 'refTimed choose large-reference' 'refParent incremental compatibility'; do
  read -r tag scope policy <<< "$row"
  run_increment_trial "$tag" "$one" "$u/reselect.py" "$t/rules" "$t/firstcold" "$t/root13" "$t/fixed/solve" "$t/$tag" "$scope" "$policy"
done
python3 "$u/retention.py" summary "$t" "$t/report/screens.json.xz"
for row in 'roughControl old firstcold' 'roughKey ledger firstcold' 'roughBoth both firstcold' 'roughEach equipment firstcold roughBoth' 'roughSupport assistance firstcold roughBoth' 'roughReverse rev firstcold roughBoth' 'roughShuffle shuffle firstcold roughBoth' 'roughFlipped flipped firstcold roughBoth' 'roughUnordered unordered firstcold roughBoth' 'roughOrig old' 'roughCold both'; do
  read -ra item <<< "$row"
  run_increment_trial "${item[0]}" "$one" "$u/representatives.py" "$t" "${item[@]}"
done
python3 "$u/cut_report.py" "$t" "$t/report"
```

使用 Windows 助算时，可由 `gate_transfer.py pack` 将固定程序、监控和分块任务封装到外部目录，在获准的临时工作区按清单验收，用 `gate_node.py` 执行指定的有限包。核对每一批的输入、平台版本、输出顺序和校验值后再经 `gate_transfer.py verify` 回收。未完成的包仍由原主机计算。没有空闲节点时下列单机路径足够。

只在真实同分候选中改变偏好。任务目录保留程序签名及逐包摘要。每个见证开局中所有策略都分别执行，另把同分候选的输入顺序倒过来检查。完整轮换按各策略在已访问决策上的实际选择合并相同执行。所有验证种子均提前声明。

```bash
python3 "$u/door_order.py" assemble "$live" "$t/v2" "$t/ruleTwo"
run_increment_trial fortMatched "$one" "$u/target_order.py" "$t" fortMatched witness
run_increment_trial gateMatching "$one" "$u/door_order.py" "$t" "$t/ruleTwo" gateMatching witness
run_increment_trial orderFort "$two" "$u/target_order.py" "$t" orderFort all
run_increment_trial orderGate "$two" "$u/door_order.py" "$t" "$t/ruleTwo" orderGate all
python3 "$u/order_report.py" "$t" "$t/report" station orderFort fortMatched
python3 "$u/order_report.py" "$t" "$t/report" gate orderGate gateMatching
```

### 中断后怎样接回不同主机的回执

单机命令可完成相同核对。多机只在授权的本地临时目录内运行。所有中间文件均不放进项目或云盘。主机路径、连接配置及临时传输工具不入库。由调用者传文件，程序不依赖任何服务器地址。

- 正门的 `gate_node.py` 只处理 `manifest.json` 里限定的任务。以 `gate_transfer.py pack` 封装同分试验输入，或用 `gate_finish.py pack` 对未完成的普通正门批次生成输入。后者使用新版校验器的 `v3` 目录和原生程序的 `ed16` 目录。二者均从同一组已验收的任务和程序生成。核对前者的回执用 `gate_transfer.py verify`，后者用 `gate_finish.py recover`。身份验证、目标、效果、付款和骰流等逐项对照后才接回。`order_transport.py` 区分远端执行、按包回读以及本机再验证。
- 民团原机可按下标的半开区间调用 `portion.py run`。第二台从同版源树取出所需的公开输入和程序，`repo` 保留仓库路径，`study` 是本目录的评测代码，另备 `signed13`、`fieldCold-data`、`fieldC-data`。不能漏掉由 Node 间接读取的几何脚本与怪物资料。监控模块、`fort_node.py` 和相对路径映射到文件摘要的 `entry.json` 放在运行包根目录。在 Windows 上以 `python -IB fort_node.py witness 299 1 1` 核对指定开局，通过后用 `all` 加起点、数量和可用物理核数分包。两边的 PYTHONHASHSEED 均为 0，程序按真实可用物理核分派。
- 核对每一组的输入包摘要、起始位置、完整输出与原有对照。用 `fort_return.py` 读取已回传的包，恢复模式 `resume` 可接收不连续的下标。它只验证本机收到的部分。`portion.py join` 要求两端合起来恰好覆盖所有 572 个不同下标，并继续保留原始程序和逐件证据。中途失联且没有完整计时的部分要保留未知。小包列表、回传经过时间和核验时间都不能单独作为整篇等待时间。
- 本轮的 `gate.json.xz`、`station.json.xz` 通过 `order_report.unpack` 读回策略分组，`analyse` 还原逐批净增、同分触发、特性和波动各表。与上一轮相似的文件名应按目录区分。完整回执保留在本地，公开文件只保留汇总所需的观察字段、反例和签名。

### 校验骰流

山门要在 `formation.attach` 完成之后，从实际的 `day.r` 和四个 `day.rd` 实例读出每次投骰。策略流不在这里取样。`actual_dice.inc` 复查各骰池的计数、返回字和先攻记录，拒绝没有实际掷骰的应答。每条共享路径仍与独算核对。改动前只监听原型，观察到空序列，不能作为复用证据。旧的两机计时只用于定位这次修复。

同一组输入的修复前、后目录都在时，用 `python3 "$u/reconcile_rolls.py" "$old" "$current" "$t/report/rolls.json.xz"` 比较完整执行与支付结果，输出实际骰数、先攻数与轨迹摘要。这只用于从旧观察器迁移时核验，日常执行无需再生成空记录。已提交的回归用例可直接读回记录。
