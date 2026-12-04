# Ordered Function and Overall Rank Scale v2

## Contents

- [Authority and scope](#authority-and-scope)
- [Evaluation object](#evaluation-object)
- [Shared accounting](#shared-accounting)
- [权重的校准与复算](#权重的校准与复算)
- [Tier problem scale](#tier-problem-scale)
- [Stable crossover calibration](#stable-crossover-calibration)
- [Rank anchors](#rank-anchors)
- [Per-Tier matrix](#per-tier-matrix)
- [Lower-rank decision tree](#lower-rank-decision-tree)
- [Subrank policy](#subrank-policy)
- [Subclass attribution](#subclass-attribution)
- [Chassis-specific guardrails](#chassis-specific-guardrails)
- [Calibration workflow](#calibration-workflow)
- [Scale version and migration](#scale-version-and-migration)

## Authority and scope

本项目当前以连续强度和原始任务测量为依据，档位是呈现层。尺度、资格与复核按[数值向量与成文](strength-vectors.md)连接到同一发布。

Use this reference for every ordered function, balance, and complete-character overall rank in official, UA, partner, third-party, build, and delegated homebrew reviews. The machine-readable companion is `ranking-scale.json`; prose and manifest must change together.

The active complete-character **overall** scale (`overall-v2.0`) is:

`S++ > S+ > S > S- > A+ > A > A- > B+ > B > C > D > E > E- > F`

The six damage aspects use the finalized `dpr-v2.3` tier thresholds, calibrated against measured stage densities and neighboring sample uncertainty. Later tiers retain the current bands while their first-party ceiling can still reach S+. See the [DPR scale and EX criteria](dpr-scale.md).

Other named **functional/power aspects** use `functional-v1.0`:

`S+ > S > S- > A+ > A > A- > B+ > B > C > D > E > E- > F`

- `S++` is legal only in `## 综合评分`. Do not write it in damage/DPR, defense, healing, team support, control, skills, manufacturing, balance-function, or design-score rows.
- Six-aspect DPR EX requires the evidence specified in the DPR standard. On the complete-character scale, record a material boundary route separately as `[破界：遭遇]`, `[破界：资源]`, or `[破界：战役]`. Assess the overall rank from the complete character.
- Historical unversioned reviews are `overall-v1.0`; their old `EX` is a migration sentinel named `legacy_EX`, not a bucket above `S++`.
- The manifest lists each dimension’s allowed ranks. The six-aspect DPR scale includes B-, C+, and C-. Design-quality ranks follow the separate design standard.
- Treat `A` as the healthy, reasonably optimized official target for the evaluation object, not as a percentile, forced median, or promise that every official option is at least `A`.
- Let `S++` or `S+` be empty when no option reaches the corresponding Tier boundary. Never fill ranks or force a distribution.

## Evaluation object

- A base-class overall rank evaluates the complete class chassis in that Tier.
- A subclass overall rank evaluates the complete resulting character, not the isolated subclass module.
- A build overall rank evaluates the legal build at its actual level split, delays, ability pressure, resource progression, and assumptions.
- A functional rank evaluates the named function only. Its `A` target is healthy, reliable performance for an option that meaningfully invests in that function; it is not the complete-character `A` target.
- Never average functional ranks into the overall rank. A complete character can have several `F` functions and still have a high overall rank.
- Overall `C` through `F` should be rare for a subclass on a strong functioning chassis. Use them only when the complete seat is actually that weak, or when mandatory subclass mechanics repeatedly impair, replace, or tax the chassis enough to cross the adjacent-rank boundary.

## Shared accounting

Before assigning a rank, charge all of the following once and only once:

- Action, Bonus Action, Reaction, concentration, preparation/known choice, spell slot, class resource, item/attunement slot, material cost, setup time, recovery, target access, positioning, failure consequences, and within-Tier coverage.
- Ordinary optimized building is allowed. Do not assume a specific rare/very rare/legendary item, extreme downtime, ideal enemy, special DM permission, or a party built to carry this option unless the review states that environment.
- Observe four fact families without averaging them: encounter engine, team multiplier, threshold/problem solving, and adaptation reserve.
- `Can handle` means coverage and reliability. `Only this character can handle at comparable cost and timing` means non-replaceability. Non-replaceability adds substantial value only when the gate is frequent enough, can be prepared in time, lacks a comparably priced alternative, and retains marginal value after the party already has an ordinary answer.
- Stackable labor such as damage or durability, one-time gates such as one travel or revival answer, and team multipliers such as auras, initiative, control, positioning, and error correction have different marginal-value curves.
- For broad toolboxes, count concurrently realizable functions at full value, same-day/next-encounter reconfiguration as a flexibility premium, long-rest reconfiguration as a smaller premium, and unlearned/unprepared/material-blocked/information-blocked/time-blocked/world-dependent permission as ceiling evidence only.
- For `S`, `S+`, and `S++`, run the saturated-party residual test: after adding one ordinary high-tier problem solver to the party, identify the reviewed seat's remaining stackable labor, multiplier, ownership change, unique gate, or cheaper replacement. A list of duplicated one-time answers is not enough for `S+`, and a single residual is not enough for `S++`.
- For every route that can decide `S`, `S+`, or `S++`, write an execution ledger before scoring: action, Bonus Action, Reaction, concentration, preparation/known/list or scroll eligibility, slot/class resource and recharge, material/item, startup and whether pre-start is ordinary, target access/range/position, within-Tier coverage, success gate, counterplay, interruption, and failure recovery. A peak with an unpaid ledger is ceiling evidence only.
- Run two fixed four-person shells. `MIXED` is an ordinarily optimized mixed party with common damage, recovery, exploration, and one basic solver but no bespoke carrier. `SATURATED` adds one ordinary same-Tier high-level problem solver. The second shell asks which labor still runs concurrently or remains difficult to replace; it does not erase the reviewed character's chassis.
- Evaluate the same four fact families in both shells: `ENCOUNTER` engine, `MULTIPLIER`/team math, `GATE`/problem solving, and `ADAPTATION` after the first plan fails. Do not average them, and do not count the same action/resource/permission twice.
- For every final or changed rank, state why it clears the next lower rank and why it does not clear the next higher rank.

## Tier problem scale

- Tier 1 (levels 1-4): low-resource cold starts, survival, basic exploration, and whether the option functions before its mature loop.
- Tier 2 (levels 5-10): mature loops, multi-encounter repeatability, third- through fifth-level spell competition, and common mobility/control/recovery problems.
- Tier 3 (levels 11-16): legendary defenses, target access, strategic travel, information, revival, and the ability to change plans when a primary route fails.
- Tier 4 (levels 17-20): world- and plane-scale play is normal. Ask what still changes the whole party or campaign at acceptable dependency; do not award a top rank merely for having ninth-level spells or one famous endpoint.

Use fixed coverage checks rather than silently representing a Tier by its last level: T1 checks levels 2/3/4, T2 checks 5/7/9/10, T3 checks 11/13/15/16, and T4 checks 17/18/19/20. State split ranks when a late feature changes the answer. A node may determine the whole Tier only when it covers a meaningful majority or its remaining-level seat change is both exceptional and explicit.

## 权重的校准与复算

适用于已有数值权重的分项，以及后续建立的加权总评模型。确定权重和计算结果分两步。

1. **先说清权重衡量什么。** 在同一参照战役里，各职业共用任务的出现机会与目标价值。角色在该任务中承担哪项职责、实际采用哪种动作，则由可用手段、收益和代价决定。一个专长或装备的采用／取得概率，以有资格承担这条路线的角色为分母。已经取得后，在本次战斗值得启用的概率另算。有关联的条件按共同场景或条件概率处理，同一机会成本只计一次。
2. **项目确定参照权重，社区资料优先用于查漏。** 先按同版规则和队伍成败的实际代价说明目标的重要性。用社区构筑、实战讨论发现遗漏的打法、竞争选项、反制和桌面裁定，再回到原文验证。讨论热度反映关注度。有范围、分母与来源，且版本、等级和环境可比的资料，可谨慎校准任务出现率或合资格构筑的采用率。资料有限时用有理由的中心假设，合理变动会翻档时给出适用条件和区间。各职业和 Tier 的有效权重差异须能追溯到职责、收益、成本或可用性。
3. **锁定本次参数，再算评级。** 记录权重用途、适用范围、取值及理由，在项目记录中保留所用的规则／数据版本、公式和档线。按这组输入独立得到贡献百分比与字母。新的证据可以触发一次注明原因的参数调整。只改权重时复用条件测量并重算加权贡献，只改档线时复用未舍入贡献重新查档。规则或打法发生变化时先重算受影响的条件测量。

综合评审读取六项 DPR 按目标初始血量计算的实际未舍入百分比，结合本体／部署分账、动作冲突和后备选择判断贡献。条件 EX 和阶段 EX 保留已证明的破界任务，均不换算为额外固定点数。近距生存、抗解除和备法灵活度决定具体场景的兑现机会。同一风险只计一次。完整角色继续按本文件的队伍席位与相邻档判据评价。[DPR 专属标准](dpr-scale.md)

## 双环境综合定档

合作方职业和子职可使用与所评版本同一本出版物中的合资格法术、专长、装备及其他规则。比较子职与本职时，两席使用同样的桌面书目并各付自身取得成本。实体同书的数字分卷合并。独立续集或玩家包先核版本和原书的互引，只自动提供明确要求的底盘与依赖。其余关联内容如有可核实的联合用法，单列原包与联合包差值、取得代价和采用依据。同一出版社本身不产生准入。发生跨法表借用、祈愿复制或神圣干预时，同样检查桌上准用书目。复算子职增量时，另保留同书本职的当级读数，分别列出共同书架与子职自身的净贡献。

新增的可选资源若在固定打法中出现负收益，保留这组实测值。用独立预演比较继续用旧配置、采用新选项、保存高价资源等合法策略，再用相同替补和另批样本确认。取得新选项必须失去的专长、准备位、装备和原有能力仍照实扣除。

标准版与战役、设定或时代加权版各自计算完整人物的四阶定档分、两队席位净增及高档见证。场景取样按已取得用途的依赖层级采用 0%、25%、50%、75%，同级本职和子职使用同一取样比例。整队日、阶段伤害机会、独立岗位合计 77%，共同受控测量占 23%。已核实等价的格子直接继承。

按四阶等级数 4、6、6、4 对已过资格门槛的定档分求生涯均分，取较高版本的整行作为主评，副行列另一版的四阶档（分）和造成差别的条件。同分并列且标准版在前，复测翻转标注选版敏感。规则前提不成立、运行规则待配套和单个情境的零交付分别记录。缺少适用版本的完整测量时保留待测状态。公布总表时带上环境标签。[公式、例外与成对场景](../../../../docs/work-notes/setting-adventure-pilot/index.md#两版怎样选主评)

## Stable crossover calibration

- Compare complete characters at the same level, permissions, ordinary optimization, party slot, rest model, and item/environment assumptions. Never compare an isolated subclass module against another complete class.
- Use `A > B` only for a minimum meaningful seat difference that stays stable across the relevant `MIXED` and `SATURATED` shells. Use `A ≈ B` when the difference is below an adjacent public band, and `A ↔context B` when reasonable party or campaign conditions reverse the preference.
- A martial, half-caster, skill option, or cross-functional homebrew can reach or outrank a near-empty full-caster subclass. It must do so through the complete Tier envelope after paying actions, preparation, resources, target access, and failure costs—not through one DPR line. In the saturated shell it must still retain concurrent ownership or enough independent cross-functional labor that the ordinary solver does not make it stably worse.
- Create or move an adjacent boundary only when upper candidates stably beat at least two lower anchors from different chassis or mechanisms, no unexplained strict cycle remains, and held-out objects land without changing the boundary. A same-chassis edge, famous spell, endpoint level, single community consensus, or one peak route cannot create a rank by itself.
- Names such as a class, feature, spell, or combo are evidence samples, never the definition. Promote only repeated mechanism-level findings—extra body/action ownership, distributed result math, hard-gate replacement, concurrent team layers, or comparable facts—so the skill does not overfit current examples.
- The unified overall rank is a stable projection of a partial comparison graph. A higher rank need not win every specialized task, but there may be no unexplained reverse strict edge. If only context changes the order, write the flip condition in the reason.

## Rank anchors

| Rank | Operational meaning |
|---|---|
| `S++` | Overall-only multi-axis apex. The complete character owns at least two mutually independent `S+`-level residuals, or equivalent ownership across several fact families, and remains stably above single-axis `S+` anchors in both party shells. A still-higher but insufficiently validated shadow candidate remains `S++` with `顶部待分层` in the reason. |
| `S+` | Ceiling entry. After another ordinary solver joins, the complete character still retains one frequent, majority-Tier, concurrent, difficult-to-replace action/body/result/position/team-math or hard-gate residual that changes the party plan. Non-DPR functional rows top out here. |
| `S` | Strong primary engine with a real second lane, team multiplier, or adaptation reserve, but its saturated residual remains more replaceable, shares the same action/resource, arrives late, or is materially conditional. |
| `S-` | Can act as a primary engine, but a recurring limiter in timing, resources, target access, breadth, rest pattern, preparation, durability, or high-tier problem solving prevents stable `S`. |
| `A+` | Elite specialist or strong multi-lane option that clearly exceeds the healthy target, but cannot reliably serve as an S-line primary engine across the Tier. |
| `A` | Healthy optimized target. Has a repeatable core loop, independently fills a real party job in ordinary mixed play, and supplies at least one real secondary contribution at normal action/resource cost. |
| `A-` | Still a normal functioning party seat, but a recurring limiter regularly costs key turns, coverage, durability, resources, or adaptability. |
| `B+` | Below the healthy target but close: it has a named, repeatable advantage that can alter a local party plan, while common pressure often reduces it to a secondary contributor. |
| `B` | Competent and playable in ordinary mixed play. It has a legal, repeatable role and can be optimized, but the party must cover a clear opportunity cost or important gap relative to `A`. |
| `C` | Conditional/underpowered but functional. It normally needs a favorable yet ordinary encounter, campaign condition, or normal team support to complete one narrow real job; outside that condition it falls below a stable seat. |
| `D` | Structurally weak. It retains a repeatable route whose success can matter, but even favorable ordinary conditions and reasonable optimization usually cannot make it fulfill the expected job. |
| `E` | Mostly dysfunctional for the evaluated object/function. Only isolated small fragments or a nominal entry point sometimes matter; paying actions/resources primarily for this function is usually irrational. |
| `E-` | Explicitly nonzero but near-zero. A concrete object-owned mechanic creates a tiny legal exception, yet no non-extreme scenario makes it a rational functional plan or coherent party seat. |
| `F` | Functionally absent or failed. The object supplies no meaningful legal support for the function, or a whole-character object cannot execute a meaningful role. Generic actions, background access, party help, future-level features, and unrelated chassis rules do not prevent `F`. |

## Per-Tier matrix

| Rank | Tier 1（1-4） | Tier 2（5-10） | Tier 3（11-16） | Tier 4（17-20） |
|---|---|---|---|---|
| `S++` | Two independent low-level ownership layers survive the 1—2/3—4 arrival check and change the party beyond a single ceiling multiplier; may be empty. | Two independent, repeatedly executable ceiling residuals remain after another solver joins; action/concentration/setup overlap must be paid. | Multiple high-tier ownership axes cross legendary defenses, target access and plan failure while remaining concurrent in the saturated shell. | Multi-axis world/plane-scale apex. Extra bodies/actions/results/resources or equivalent layers remain after full costs; ninth-level access or a break tag alone is insufficient. |
| `S+` | One decisive multiplier, body/action/result layer, or hard gate covers enough of the Tier to change the low-level party after startup and resource costs. | One frequent, difficult-to-replace and stackable residual remains beside a strong core across encounters. | One major high-tier ownership axis remains after another solver joins, but a material gap separates it from multi-axis `S++`. | One decisive endgame team/ownership layer remains difficult to replace, while additional world-scale or concurrency axes are still missing. |
| `S` | Serves as the low-level party's main win condition with a real second route, but resources, durability, coverage, or same-action overlap leave a clear ceiling gap. | Mature multi-encounter primary engine with a plan B, but a material action, concentration, preparation, resource, range, or coverage gap remains. | Top primary engine plus one meaningful secondary axis whose legendary-defense, adaptation, or saturated residual is below `S+`. | Broad endgame primary engine or strong specialist-plus-second-lane package, still limited by uses, dependencies, replaceability, or concurrency. |
| `S-` | Near-primary engine, limited by late/partial-Tier arrival, low uses, fragility, melee/target dependence, or rest assumptions. | Near-top performance in one major job with a limited second lane; lock-in, concentration, Bonus Action, target, or rest pressure recurs. | One lane reaches the top, but high-tier switching, strategic gates, target access, or legendary-defense answers are missing. | Apex endgame specialist that outsources several world-scale, anti-magic, party-mobility/recovery, or adaptation burdens. |
| `A+` | Elite main lane plus a usable secondary lane, clearly above the healthy target but not a Tier-wide primary engine. | Dominates one major job or has two strong lanes, but lacks S-line primary-engine reliability and repeatability. | Reliable elite job plus some team/noncombat value, without a stable strategic axis or top adaptation. | Elite endgame specialist that materially changes key encounters but is not a high-tier ecosystem engine. |
| `A` | Healthy target: reliable core loop plus at least one real secondary contribution. | Healthy mature loop that contributes across encounters with ordinary official-budget limits. | Healthy complete seat with a clear key-encounter job and one team/noncombat axis; high-tier gates often need allies. | Healthy endgame specialist whose main lane remains valid, while world-scale, counter, or party-wide burdens mostly sit elsewhere. |
| `A-` | Clear functioning job, but startup, resources, fragility, or scene dependence regularly lowers it below the healthy target. | Functions independently but is narrow, resource-tight, target-limited, or campaign-sensitive enough to lose normal coverage. | Effective, yet recurring gaps in scaling, switching, or high-tier access cost important encounters. | Retains a real endgame job, but the ecosystem clearly outgrows it or its full value appears only in narrow scenes. |
| `B+` | Near the healthy target with one concrete repeatable edge, but common pressure prevents an `A-` seat floor. | Mature narrow job with a real edge, yet reliability, breadth, team leverage, or multi-encounter resources remain clearly below `A`. | One solid lane, but plan B, team effect, and strategic access are thin. | Can perform a narrow expert task, but high-tier limits often prevent entry into major problems. |
| `B` | Playable and self-contained in ordinary mixed play, but narrower/less efficient than the healthy target and needs the party to cover clear gaps. | Core loop works, but role width or action/resource efficiency is materially below normal choices. | Still contributes repeatably, yet high-tier pressure often reduces it to a secondary seat. | Keeps a narrow but real repeatable endgame contribution; major party burdens remain elsewhere. |
| `C` | Underpowered/narrow/table-dependent; a favorable ordinary condition is needed to complete one normal job. | Structural limitations recur; favorable targets, terrain, information, or normal support are needed to meet the expected narrow role. | Scaling, target access, resources, or adaptation dominate the play pattern; only favorable high-tier conditions restore a real job. | Outside favorable niches, it cannot keep pace with endgame problems, but one narrow job can still be completed when conditions align. |
| `D` | A legal repeatable loop exists, but action/resource/accuracy/defense structure remains too weak to fulfill the intended job even when conditions favor it. | The expected role stays unreliable through most ordinary encounters; optimization cannot repair the core conversion. | Severe scaling or rules-interface defects leave only a weak but sometimes meaningful route against typical high-tier problems. | A coherent weak route remains, but it almost never fulfills an endgame party job even in favorable ordinary scenes. |
| `E` | Only an isolated small feature or nominal entry point occasionally changes a low-level result; no coherent job remains. | Only small fragments affect mature Tier-2 problems; spending primarily for the function is almost never rational. | Only small fragments affect legendary/strategic pressure; no repeatable high-tier position exists. | Only small fragments affect endgame problems; the option cannot form a coherent endgame seat/function. |
| `E-` | A named object-owned mechanic gives a tiny legal nonzero exception, but near-zero practical contribution. | Same standard against Tier-2 problems; future-level access or generic actions do not qualify. | Same standard against Tier-3 problems; the exception must be concrete, current, and object-owned. | Same standard against Tier-4 problems; use only for a provable nonzero result that still never forms a rational plan. |
| `F` | The evaluated function/role is absent or cannot execute at Tier 1. | The evaluated function/role is absent or cannot execute at Tier 2. | The evaluated function/role is absent or cannot execute at Tier 3. | The evaluated function/role is absent or cannot execute at Tier 4. |

## Lower-rank decision tree

Apply these questions in order:

1. Does the option independently run a legal repeatable job in an ordinary mixed adventuring day? If yes but below the healthy target, use `B`; use `B+` only for a named repeatable near-`A` edge.
2. If not, can it complete one narrow real job when a favorable but ordinary condition is present, without extreme DM permission or dedicated party carrying? If yes, use `C`.
3. If even favorable ordinary conditions do not restore the expected job, does a repeatable weak route still produce a result worth actively paying for sometimes? If yes, use `D`.
4. If no coherent route remains, does an isolated fragment or nominal entry point still produce an occasionally meaningful result? If yes, use `E`.
5. If the only object-owned result is explicitly nonzero but no non-extreme case makes it a rational plan, use `E-` and name the exact mechanic, Tier, action/resource, and result.
6. If removing the object's relevant features changes nothing about the function, or the interface cannot execute, use `F`.

## Subrank policy

The following subrank policy applies to `overall-v2.0` and `functional-v1.0`. The six damage aspects have their own [DPR bands](dpr-scale.md).

- `S++` is the sole new ordered subrank and is legal only for the complete-character overall scale. Do not create `S+++`; an unresolved upper cluster remains `S++` with `顶部待分层` until independent evidence supports another boundary.
- Keep `B+`: it requires a concrete near-`A` edge despite a below-`A` seat floor.
- Do not add `B-` or `C+`. If the job runs in ordinary mixed play, it is `B`; if normal performance needs a favorable condition, it is `C`. A middle label would duplicate this boundary.
- Do not add `C-` or `D+`. If favorable ordinary conditions restore a real job, it is `C`; if they do not but a weak meaningful route remains, it is `D`.
- Do not add `D-` or `E+`. If a repeatable route remains worth paying for sometimes, it is `D`; if only fragments remain, it is `E`.
- Keep `E-` only as a strict nonzero sentinel between `E` and `F`. It is not a vague low `E`. The reason must name a current object-owned mechanic and a tiny legal result. Do not use future-Tier access, generic Attack/Help/skills/tools, background features, allies, or narrative possibility to avoid `F`.
- Empty ranks are acceptable. Never invent an anchor to populate `E-`, `F`, or any other rank.

## Subclass attribution

- Keep one complete-character overall rank. Do not create a base-rank-plus-subclass-rank formula.
- In every subclass overall reason, state `职业底盘贡献`, `子职增量`, and `限制器`.
- When useful, add the non-ranking attribution `底盘维持`, `子职推升`, or `子职拖累`.
- A weak or empty subclass normally leaves a functioning chassis at the chassis rank. Lower the complete-character rank only when mandatory subclass text repeatedly imposes costs such as forced bad equipment, action lock, ability-score tax, core-resource drain, or replacement/removal of stronger chassis features, and the actual complete seat crosses an adjacent-rank boundary.
- Describe subclass budget health in prose such as `未吃满本职预算`, `合理`, `偏强`, or `越界`. This is not a second ordered power rank.

## Chassis-specific guardrails

- Full casters and broad toolboxes receive credit for spell access only after preparation/known pressure, lock-in, concentration, actions, slots, materials, target access, and reconfiguration timing are charged. Do not grant `S+` or `S++` merely for full-caster status, one ninth-level spell, or riding a strong chassis. Use the same saturated-party residual and adjacent-rank tests as every other option.
- Pact casters and near-full casters are not ordinary prepared full casters. Count fixed choices, Pact Magic/short-rest structure, invocation opportunity cost, Mystic Arcanum separation, and limited reconfiguration.
- Do not penalize non-full-casters merely for lacking high-level spells. Judge their actual encounter engine, target access, defenses, control, team leverage, adaptation, and noncombat contribution. High DPR alone does not establish S-line team-seat value.
- For martials, audit target access; damage reliability; action/Bonus Action/Reaction pressure; Weapon Mastery; class-state/resource conflicts; control riders; defense/recovery; party leverage; noncombat impact; scaling; item/party assumptions; and encounter diversity.
- For half-casters, third-casters, and gishes, place spellcasting inside the real action/resource loop. Charge delayed spell levels, limited slots, preparation/known pressure, concentration conflict, smites/marks/companions, and Bonus Action congestion; credit spells that directly solve martial mobility, flight, removal, defense, control, target-access, or team-support problems.
- Skill-first options need acceptable combat performance unless their ecosystem role is explicitly noncombat. Expertise, reliable checks, tools, stealth, social control, investigation, travel, and scouting raise overall rank only when they materially change campaign problem solving after spell, ritual, familiar, summon, equipment, and party redundancy are considered.
- Weapon Mastery improves the martial floor and tactical texture but does not by itself solve high-tier disparity. Check trigger reliability, ally impact, save/size/range/weapon limits, and overlap with common control or advantage sources.
- Assume ordinary optimized feats/species/backgrounds and symmetric ordinary magic-item access. Do not assume specific rare/very rare/legendary items, monster allies, or campaign rewards. Charge costly components, scroll/spellbook access, downtime, flight/magic-weapon dependency, and table-sensitive interactions symmetrically.
- Aggregate each Tier from meaningful level spans. State whether the rank reflects the whole Tier, a late spike, or a split such as `11-13 S-, 14-16 S`; never let one endpoint silently stand for the full Tier.

## Calibration workflow

- Review each artifact independently from current verified source text. Do not aim at an anchor score.
- Finish the one-by-one scope before horizontal calibration.
- In the horizontal pass, compare same permissions, Tier coverage, action/resource costs, reliability, counterplay, saturated-party residual, and adjacent ranks.
- Correct inconsistent boundaries, not the distribution shape. Do not mass-rewrite merely because the methodology changed; recalibrate in controlled, source-verified batches and update every changed file's reason.

## Scale version and migration

现行成文按已确认的 [综合分与官方同阶 P](strength-vectors.md) 呈现。带 percentile_reference 标记的表使用机器定义中的 percentile_table.header；正式档线仍可从历史字母版读取。下列字母表和版本混合规则继续用于兼容与回查。

- Every newly reviewed or deliberately recalibrated v2 file must place `<!-- scale_version: overall-v2.0 -->` immediately before `## 综合评分` and use this exact table shape:

```markdown
<!-- scale_version: overall-v2.0 -->
## 综合评分

| 阶段 | 综合强度 | scale_version | 具体理由 |
|---|---|---|---|
| Tier 1（1-4） | A | overall-v2.0 | ... |
| Tier 2（5-10） | A | overall-v2.0 | ... |
| Tier 3（11-16） | A | overall-v2.0 | ... |
| Tier 4（17-20） | A | overall-v2.0 | ... |
```

- A subclass review may insert the optional non-ranking `归因` column between `scale_version` and `具体理由`; these two headers are the only valid v2 table shapes. Each `归因` cell must be explicit rather than blank.
- Every published Tier row in one review must carry the same version, and that version must match the file marker. A normal level-1–20 progression has all four rows. When a source formally ends earlier, add `<!-- published_tier_count: N -->` immediately before the scale marker, where `N` is 1–3, then write exactly that contiguous Tier prefix and omit later rows. A partial v2 table without this declaration is an error because tooling cannot distinguish a formal cap from accidental truncation.
- An unmarked historical `综合评分` table is explicitly `overall-v1.0`; the accepted legacy shapes are the three-column table and its existing four-column variant with `归因`. Historical contiguous prefixes remain grandfathered for formally capped sources. Old `EX` is displayed as `legacy_EX`; it is never silently mapped to `S++`, `S+`, or a break label.
- There is no mechanical old-to-new rank conversion. Migrate one artifact at a time from current verified source text, finish all of its published Tier rows together, then update the relevant existing checklist after validation. Follow `review-records.md` for useful task documentation without a duplicate operation log.
- A generated leaderboard or comparison pool must contain exactly one overall-scale version. Tooling must fail before writing when a pool mixes v1 and v2; separate historical and active tables until a whole pool has been migrated.
- Historical raw DPR calibration uses `dpr-v1.0`. The provisional six-aspect tables used `dpr-v2.0`. Version `dpr-v2.1` used shared area-damage bands across both distances. Version `dpr-v2.2` refined the top T4 ranged area grades. Current damage-aspect reviews use `dpr-v2.3`. The independent `functional-v1.0` and `design-v1.0` alphabets and the overall version marker keep their respective meanings. Design judgments use [设计评分细则 v2.1](design-rubric-v2.md), version `design-rubric-v2.1`. Unmarked legacy design tables retain `design-rubric-v1.0`.
