"""Paired L13 decisions. Use only the actual visible winners of the existing seven tests."""

from __future__ import annotations
from collections import Counter
from contextlib import ExitStack
from unittest.mock import patch
from itertools import zip_longest
from pathlib import Path
from time import perf_counter_ns as now
import sys, os, gzip, json, multiprocessing, inspect, textwrap
from strength.adventure import fort_attack, fort_aid, fort_heroes, abveku, light_patrol
from strength.adventure import roles_actions, volunteer_post
from strength.adventure.volunteer_trios import DETAIL
from strength.adventure.volunteer_crew import METRICS
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.physical_workers import physical_cpus
from priority import STRATEGIES, panels, priority
from stage_opening import SUB
from power_grants import check
import rotate13 as driver

ROLES = ("Ref", "Cleric", SUB[1])
CONFIG = None
BOOKS = None
MODE = None
OLD = fort_heroes.Heroes.order_targets


def permutation(role, meta, seed, site, owner, keys):
    if role.startswith("reordered/"):
        return priority(role.split("/")[1], meta, site, owner, keys[::-1])
    if role == "mix":
        return sorted(keys, key=lambda v: digest(["perm1", seed, "fort", v]))
    return priority(role, meta, site, owner, keys)


def decision(log, role, meta, seed):
    for site, owner, raw, jumped in log:
        if permutation(role, meta, seed, site, owner, raw) != jumped:
            return False
    return True


def outcome(state):
    road, end = state
    safe, dead = road[:2]
    require((safe | dead) <= 7 and not safe & dead, "patrol status")
    if end is None:
        require(
            road[5] + road[6] == 1
            and (road[3] | road[4]) == 15
            and not road[3] & road[4],
            "not a return",
        )
        return dict(
            returned=True,
            road=safe.bit_count(),
            patrolLost=dead.bit_count(),
            confirmed=road[3],
            lost=road[4],
            delivered=0,
            slots=road[7],
            first=road[:11],
        )
    result = dict(zip(DETAIL, end[0], strict=True))
    receipt = dict(zip(METRICS, end[1], strict=True))
    require(
        result["confirmed"].bit_count() == result["safe"]
        and result["loss"].bit_count() == result["dead"]
        and not result["confirmed"] & result["loss"]
        and result["safe"] + result["open"] + result["dead"] == 4,
        "status",
    )
    return dict(
        returned=False,
        road=safe.bit_count(),
        patrolLost=dead.bit_count(),
        confirmed=result["confirmed"],
        lost=result["loss"],
        delivered=receipt["delivery"],
        slots=result["slots"],
        first=road[:11],
    )


def mismatch(left, right):
    for i, (x, y) in enumerate(zip_longest(left, right)):
        if x != y:
            return [i, x, y]
    return None


class Listener:
    def __init__(self, index, special):
        self.meta = panels()[index]
        self.index = index
        self.special = special
        self.seed = CONFIG[-1][index][0]
        self.answers = []
        self.started = False
        self.baseNS = 0
        self.priceNS = 0
        self.effort = Counter()

    def order(self, g, p, enemies, rank):
        ordered = sorted(enemies, key=rank, reverse=True)
        swing = self.strikes[-1] if self.strikes else None
        active = swing is not None and swing[0] is g and swing[1] is p
        if active:
            swing[-1] = None
        if len(ordered) < 2 or rank(ordered[0]) != rank(ordered[1]):
            return ordered
        if not isinstance(p.i, int) or p.i >= 4:
            return ordered
        group = [e for e in ordered if rank(e) == rank(ordered[0])]
        owner = self.meta["actors"][p.i]
        ids = [e.i for e in group]
        require(len(set(ids)) == len(ids) and len(rank(group[0])) == 7, "unstable rank")
        site = "road" if isinstance(g, roles_actions.Road) else "fort"
        require(site == "road" or isinstance(g, roles_actions.Fort), "new location")
        chose = permutation(self.arm, self.meta, self.seed, site, owner, ids)
        self.trace.append((site, owner, ids, chose))
        self.adopted.append(self.main)
        self.conditions.add(
            (site, getattr(g, "phase", None), g.tick, owner, tuple(sorted(ids)))
        )
        if active:
            swing[-1] = (len(self.trace) - 1, g.tick, chose)
        if self.special:
            self.picks.append(
                [
                    g.tick,
                    p.i,
                    owner,
                    ids,
                    chose,
                    rank(group[0]),
                    len(self.dice),
                    [(e.i, e.pos) for e in group],
                ]
            )
        lookup = {e.i: e for e in group}
        return [lookup[o] for o in chose] + ordered[len(group) :]

    def target(self, g, p, enemy, kind):
        if not (isinstance(p.i, int) and 0 <= p.i < 4):
            return
        if self.special:
            self.targets.append([g.tick, p.i, kind, enemy])

    def opportunity(self, feature, g, p):
        if not self.main:
            return
        if feature == "preserve":
            self.channels.add(
                (self.phase, type(g).__name__, g.tick, p.i, p.stock["channel"])
            )
        else:
            self.pulses[feature] += 1

    def announce(self, row):
        if row[0] in ("disciple", "preserve", "blessed"):
            self.skillLog.append((self.main, row[0]))

    def observe(self):
        # Obtain a completely fresh ranking function. Do not reorder the enemy
        # dictionary or mutate the positions and initiative it also supplies.
        source = textwrap.dedent(inspect.getsource(OLD))
        word = "return sorted(enemies, key=rank, reverse=True)"
        require(source.count(word) == 1, "changed choice")
        scope = {**vars(fort_heroes), "hook": self.order}
        exec(
            compile(
                source.replace(word, "return hook(self,p,enemies,rank)"),
                "<visible winners>",
                "exec",
            ),
            scope,
        )
        die = abveku.Dice.d
        weapon = fort_attack.Attacks.weapon
        aim = fort_aid.Aid.aim

        def roll(g, k, n=20):
            v = die(g, k, n)
            if self.started:
                self.dice.append((k, n, v))
            return v

        strike = roles_actions.Actions.strike

        def swing(g, p, key, *a, **kw):
            self.strikes.append([g, p, key, None])
            try:
                return strike(g, p, key, *a, **kw)
            finally:
                self.strikes.pop()

        def weapon_choice(g, p, q, tool, k, **kwargs):
            if self.strikes and not kwargs.get("reaction"):
                board, actor, request, waiting = self.strikes[-1]
                if (
                    board is g
                    and actor is p
                    and request == k
                    and waiting
                    and q.i in waiting[2]
                ):
                    require(
                        waiting[1] == g.tick and waiting[2][0] == q.i,
                        "wrong strike target",
                    )
                    self.used[waiting[0]] += 1
            self.target(g, p, q.i, k)
            return weapon(g, p, q, tool, k, **kwargs)

        def centre(g, p, targets, *args, **kwargs):
            result = aim(g, p, targets, *args, **kwargs)
            if result and isinstance(p.i, int) and p.i < 4:
                # A proposed centre can still lose its payment. Count it as
                # an aim observation only, never as a committed weapon swing.
                if self.special:
                    self.targets.append(
                        [g.tick, p.i, "aim", result[0], [q.i for q in result[1]]]
                    )
            return result

        # recover() replays the entire prefix. continue_trial() may then
        # try three futures. The main result takes fork when available,
        # otherwise wait. Keep ALL their decisions for the replay check,
        # but never count the reconstructed prefix or a discarded future
        # as another opportunity.
        recover = volunteer_post.recover
        cont = volunteer_post.continue_trial

        def replay(*a, **kw):
            self.main = False
            self.phase = "reconstruction"
            try:
                return recover(*a, **kw)
            finally:
                self.main = True

        def choose(tag, options):
            self.main = tag == ("fork" if "fork" in options else "wait")
            self.phase = tag

        options = inspect.getsource(cont)
        loop = "    for tag, direct in options.items():"
        require(options.count(loop) == 1, "continuation branches")
        block = dict(vars(volunteer_post), record_branch=choose)
        exec(
            compile(
                options.replace(loop, loop + "\n        record_branch(tag,options)"),
                "<branch markers>",
                "exec",
            ),
            block,
        )

        def future(*a, **kw):
            try:
                return block["continue_trial"](*a, **kw)
            finally:
                self.main = True

        stack = ExitStack()
        stack.enter_context(patch.object(volunteer_post, "recover", replay))
        stack.enter_context(patch.object(volunteer_post, "continue_trial", future))
        stack.enter_context(patch.object(roles_actions.Actions, "strike", swing))
        stack.enter_context(
            patch.object(fort_heroes.Heroes, "order_targets", scope["order_targets"])
        )
        stack.enter_context(patch.object(abveku.Dice, "d", roll))
        stack.enter_context(patch.object(fort_attack.Attacks, "weapon", weapon_choice))
        stack.enter_context(patch.object(fort_aid.Aid, "aim", centre))
        return stack

    def attempt(self, who, j, w, events, actions, *args):
        require(args[2] == self.seed and args[4][0] == who, "opening")
        label = (who, j, args[3])
        pending = list(STRATEGIES)
        if self.special:
            pending += ["rev", "mix"] + ["reordered/" + x for x in STRATEGIES[1:]]
        original = None
        groups = []
        while pending:
            active = pending[0]
            self.arm = active
            self.trace = []
            self.used = Counter()
            self.main = True
            self.phase = "initial"
            self.skillLog = []
            self.adopted = []
            self.conditions = set()
            self.strikes = []
            self.channels = set()
            self.pulses = Counter()
            self.picks = []
            self.targets = []
            self.dice = []
            events.clear()
            actions.clear()
            begin = now()
            self.started = True
            state = driver.patrol.attempt(*args)
            self.started = False
            duration = now() - begin
            self.effort[active] += duration
            check(who, args[1], actions, profile=j, share=w, card=args[0][args[1]])
            if original is None:
                original = (
                    state,
                    dict(events),
                    list(actions),
                    self.dice,
                    self.targets,
                    self.picks,
                )
                self.baseNS += duration
            verdict = outcome(state)
            prior = {(a, n): x for a, n, x in original[3]}
            require(
                all(prior.get((a, n), x) == x for a, n, x in self.dice),
                "common random stream",
            )
            chosen = []
            for other in pending:
                if decision(self.trace, other, self.meta, self.seed):
                    chosen.append(other)
            require(active in chosen, "not its own choice")
            if self.special:
                # Regressions deliberately execute each arm instead of
                # reusing the baseline when no priority ticket changes.
                chosen = [active]
            pending = [v for v in pending if v not in chosen]
            frequencies = Counter()
            archived = Counter()
            for n, (site, speaker, candidates, _) in enumerate(self.trace):
                if self.used[n]:
                    archived[site, speaker, tuple(sorted(candidates))] += self.used[n]
                if self.used[n] and self.adopted[n]:
                    frequencies[site, speaker, tuple(sorted(candidates))] += self.used[
                        n
                    ]
            require(not self.strikes, "dangling strike")
            require(
                [s for _, s in self.skillLog]
                == [
                    op[0]
                    for op in actions
                    if op[0] in ("disciple", "blessed", "preserve")
                ],
                "ability tap",
            )
            skills = Counter(s for keep, s in self.skillLog if keep)
            require(
                skills["preserve"] <= len(self.channels)
                and skills["disciple"] <= self.pulses["disciple"]
                and skills["blessed"] == self.pulses["blessed"],
                (
                    "missing ability opportunity",
                    self.index,
                    label,
                    active,
                    skills,
                    len(self.channels),
                    self.pulses,
                ),
            )
            summary = dict(
                strategies=chosen,
                outcome=verdict,
                observed=[[*k, n] for k, n in sorted(frequencies.items())],
                allStrikes=[[*k, n] for k, n in sorted(archived.items())],
                excludedActivations=len(self.skillLog) - skills.total(),
                features=dict(
                    opportunities={**self.pulses, "preserve": len(self.channels)},
                    activations=dict(skills),
                ),
                probes=len(self.trace),
                tieStates=len(self.conditions),
                ledger=digest(actions),
                events=digest(events),
                result=digest(state),
                stream=digest(self.dice),
                calls=len(self.dice),
            )
            if self.special:
                first = next((r for r in self.picks if r[3] != r[4]), None)
                if first is not None:
                    n = first[6]
                    require(self.dice[:n] == original[3][:n], "dice before divergence")
                summary.update(
                    first=first,
                    target=mismatch(original[4], self.targets),
                    dice=mismatch(original[3], self.dice),
                    bill=mismatch(original[2], actions),
                    firstPaid=[op for op in actions if op[0] == "slot"][:10],
                )
            if active.startswith("reordered/"):
                same = next(
                    u for u in groups if active.split("/")[1] in u["strategies"]
                )
                require(
                    encode({**summary, "strategies": same["strategies"]})
                    == encode(same),
                    "enumeration changes the same strategy",
                )
            else:
                groups.append(summary)
            self.priceNS += now() - begin - duration
        state, prior, steps, *_ = original
        events.clear()
        events.update(prior)
        actions.clear()
        actions.extend(steps)
        self.answers.append([*label, w, groups])
        return state


def process(assignment, indices, folder, cpus):
    os.sched_setaffinity(0, {cpus[assignment]})
    cfg, choices, maps, cases = CONFIG
    code = inspect.getsource(driver.play)
    point = 'for task in ("station", "colossus"):'
    require(
        code.count(point) == 1 and code.count("result = patrol.attempt(") == 1,
        "updated controller",
    )
    require(code.count("admitted(actions.append)") == 1, "changes to journal")
    code = code.replace(
        "admitted(actions.append)",
        "admitted(lambda row: (_tap(row), actions.append(row))[1])",
    )
    code = code.replace(point, 'for task in ("station",):').replace(
        "result = patrol.attempt(", "result = _measure(name,j,weight,events,actions,"
    )
    scope = dict(vars(driver))
    # Emit only at a reachable decision or at a real healing effect. A
    # second call to check the same unspent channel is not another turn.
    template = inspect.getsource(driver.admitted)
    feature_scope = dict(vars(sys.modules[driver.admitted.__wrapped__.__module__]))
    for before, after in (
        (
            "            if candidates and (len(candidates)",
            '            if candidates: observe("preserve",g,p)\n            if candidates and (len(candidates)',
        ),
        (
            "            heal0(g, p, who, amount + lift, name)",
            '            observe("disciple",g,p)\n            heal0(g, p, who, amount + lift, name)',
        ),
        (
            '                    heal0(g, p, p, lift, "blessed")',
            '                    observe("blessed",g,p)\n                    priorHP=p.life.hp\n                    heal0(g, p, p, lift, "blessed")\n                    if p.life.hp>priorHP: observe("blessedHP",g,p)',
        ),
    ):
        require(template.count(before) == 1, "unrecognized action boundary")
        template = template.replace(before, after)
    exec(compile(template, "<observation only>", "exec"), feature_scope)
    scope["admitted"] = feature_scope["admitted"]
    exec(compile(code, "<single assignment>", "exec"), scope)
    with light_patrol.lean(cfg) as fixed:
        for i in indices:
            t = now()
            obs = Listener(i, MODE == "witness")
            scope["_measure"] = obs.attempt
            scope["_tap"] = obs.announce
            feature_scope["observe"] = obs.opportunity
            with obs.observe():
                rows, _ = scope["play"](fixed, choices, maps, cases[i], ROLES, "normal")
            require(len(rows) == len(obs.answers) == 34, "dropped profile")
            for name in ("fieldCold", "fieldC"):
                h = BOOKS[name][str(i)]
                raw = json.loads(
                    gzip.decompress(
                        (folder.parent / (name + "-data") / f"{i}.gz").read_bytes()
                    )
                )
                require(
                    digest(raw["batch"]) == h == raw["proof"]
                    and encode(raw["batch"][1]) == encode(cases[i]),
                    "baseline",
                )
                old = [
                    r for r in raw["batch"][2] if r[0] in ROLES and r[4] == "station"
                ]
                extracted = [z for z in rows if z[0] in {r[0] for r in old}]
                require(
                    [encode(r[:5] + r[6:]) for r in old]
                    == [encode(r[:5] + r[6:]) for r in extracted],
                    "changed original",
                )
            result = dict(
                i=i,
                rows=obs.answers,
                physical=obs.baseNS,
                effort=dict(obs.effort),
                classification=obs.priceNS,
                ns=now() - t,
            )
            result.update(seal=PLAN, proof=digest([PLAN, i, obs.answers]))
            payload = encode(result)
            path = folder / f"{i}.gz"
            tmp = folder / f"{i}.{os.getpid()}.work"
            with tmp.open("xb") as f:
                f.write(gzip.compress(payload, 1, mtime=0))
                f.flush()
                os.fsync(f.fileno())
            require(gzip.decompress(tmp.read_bytes()) == payload, "re-read")
            tmp.rename(path)
    return len(indices)


def run(root, label, setting):
    global CONFIG, BOOKS, MODE
    require(
        root.resolve().is_relative_to("/tmp") and setting in ("witness", "all"),
        "scratch",
    )
    from field_report import read_manifest

    CONFIG = driver.schedule(root / "signed13")
    BOOKS = {n: read_manifest(root / (n + "-data")) for n in ("fieldCold", "fieldC")}
    MODE = setting
    folder = root / (label + "-data")
    folder.mkdir(exist_ok=True)
    seal = digest(
        [
            driver.inputs_seal(root / "signed13"),
            STRATEGIES,
            ROLES,
            BOOKS,
            MODE,
            [
                p.read_text()
                for p in (Path(__file__), Path(__file__).with_name("priority.py"))
            ],
        ]
    )
    address = folder / "plan"
    if address.exists():
        require(address.read_text() == seal, "changed trial")
    else:
        require(not any(folder.iterdir()), "unsealed trial")
        address.write_text(seal)
    cases = [299] if MODE == "witness" else list(range(572))

    def proof(i):
        f = folder / f"{i}.gz"
        if not f.is_file():
            return False
        row = json.loads(gzip.decompress(f.read_bytes()))
        require(
            row["i"] == i
            and row["seal"] == seal
            and row["proof"] == digest([seal, i, row["rows"]]),
            "partial or foreign record",
        )
        return True

    global PLAN
    PLAN = seal
    remaining = [i for i in cases if not proof(i)]
    cpus = physical_cpus()
    with multiprocessing.get_context("fork").Pool(len(cpus)) as pool:
        recorded = pool.starmap(
            process,
            [(i, remaining[i :: len(cpus)], folder, cpus) for i in range(len(cpus))],
        )
    require(sum(recorded) == len(remaining) and all(map(proof, cases)), "incomplete")
    print(setting, recorded)


if __name__ == "__main__":
    run(Path(sys.argv[1]), *sys.argv[2:4])
