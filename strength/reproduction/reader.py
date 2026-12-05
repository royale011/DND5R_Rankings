"""Adapt physical outcomes to the project's existing paired-seat and qualification algorithms."""

from functools import lru_cache
import sqlite3

from ..function.store import FunctionStore
from ..function.core import REF, AXES, controlled_prompts, tier, packed, NOTES
from ..function.build import install_preferences
from ..function.gates import functional, damage_and_joint, decide
from ..contracts import LEVELS
from ..damage.store import LANES, CN
from ..damage.reference import decoded, make
from ..storage import PUBLIC
from .observations import alias, key, read, days, FIELDS, MEASURES, CONTROLS, verify_bundle


class Measurements(FunctionStore):
    def __init__(self, folder, work):
        self.raw = folder
        self.root = work / "peers"
        self.info = verify_bundle(folder)
        self.plan = read(folder / "scope.json")
        self.refs = self.plan["calibration_sources"]
        self.names = {}
        self.zones = {}
        for who, shelf, l, cls, kind, zone, share in self.plan["shelves"]:
            name = alias(who, shelf)
            if (name, l) in self.zones or kind != "public":
                raise ValueError(("Invalid or duplicate shelf", name, l))
            self.names[name] = dict(class_name=cls, cap=max(l, self.names.get(name, {}).get("cap", 0)))
            self.zones[name, l] = zone, share
        for paid, _ in self.refs.values():
            self.names.setdefault(paid, dict(class_name=paid.split(" [")[0], cap=20))
        self.meta = sqlite3.connect(":memory:")
        self.meta.row_factory = sqlite3.Row
        self.meta.executescript(
            "create table scenario(id integer,tier integer,tags text); create table preference(term text primary key,channel text,module text,weight real,unit text)"
        )
        install_preferences(self.meta)
        self.preferences = {r["term"]: dict(r) for r in self.meta.execute("select * from preference")}
        self.prompts = {}
        for i, row in enumerate(read(NOTES / "tier-adventure-days/cards.json")["cards"]):
            self.meta.execute(
                "insert into scenario values (?,?,?)", (i, i // 5 + 1, packed(row.get("tags", [])))
            )
            self.prompts["day", i, 0, i // 5 + 1] = {"prompt": row["name"]}
        for i, b, t, title in read(PUBLIC / "inputs/editorial/field-prompts.json"):
            self.prompts["field", i, b, t] = {"prompt": title}
        for i, axis in enumerate(AXES):
            for j, text in enumerate(controlled_prompts()[axis]):
                for t in range(1, 5):
                    self.prompts["controlled", i, j, t] = {"prompt": text}
        self.regions = {(name, lv, z, i): q for name, lv, z, i, *q in read(folder / "regions.gz")}
        import gzip
        from ..function.regional import FILE, endpoints
        from ..storage import new_database

        endpoints.cache_clear()
        with new_database(
            self.root / FILE,
            """create table roster(level integer,env text,plan text,original blob,
              source blob,original_sha text,source_sha text,primary key(level,env)) without rowid;""",
        ) as db:
            for lv, zone, pairs in read(folder / "peers.gz"):
                body = gzip.compress(packed(pairs).encode(), mtime=0)
                db.execute(
                    "insert into roster values(?,?,?,?,?,?,?)",
                    (
                        lv,
                        zone,
                        packed({"scope": "measured only"}),
                        body,
                        gzip.compress(b"[]", mtime=0),
                        self.info["files"]["peers.gz"],
                        None,
                    ),
                )
        self.envs = {z for z, _ in self.zones.values()}
        self.reference = decoded(packed(make(work / "targets")))
        self.func = [None] + [read(folder / f"function-{l:02}.gz") for l in range(1, 21)]
        self.damage = [None] + [read(folder / f"damage-{l:02}.gz") for l in range(1, 21)]
        self.n_rates = {
            (who, l, label): vals[0] / 100
            for l, rows in enumerate(self.damage)
            if rows
            for who, lanes in rows.items()
            for label, lane in CN.items()
            for vals in [lanes[LANES.index(lane)]]
        }
        for who in self.damage[1]:
            if who.startswith(("build:", "[")):
                self.names[who] = dict(class_name="named manuscript", cap=20)
        self._raw = lru_cache(2000)(self._raw)
        self._data = lru_cache(2200)(self._data)
        self._cohort = lru_cache(None)(self._cohort)
        self._qualified = lru_cache(None)(self._qualified)

    def close(self):
        self._raw.cache_clear()
        self._data.cache_clear()
        self._cohort.cache_clear()
        self._qualified.cache_clear()
        self.meta.close()

    def _raw(self, *args):
        return FunctionStore._raw.__wrapped__(self, *args)

    def _cohort(self, name, lv):
        if key(0, name, "standard") in self.func[lv]:
            return 0
        if key(1, name, "standard") in self.func[lv]:
            return 1
        raise ValueError(("No declared subject", name, lv))

    def _region(self, name, lv):
        return self.zones.get((name, lv), ("standard", 0.0))

    def _data(self, co, name, lv, area, mode):
        if mode not in (0, 2):
            raise ValueError("No unmeasured counterfactual")
        source = key(co, name, area)
        body = self.func[lv].get(source)
        std = self.func[lv].get(key(co, name, "standard"))
        if not body and not std:
            return {}, {}, {}
        d, f, c = body or ([], [], [])
        if not c and std:
            c = std[2]
        if c and len(c) not in (5, 7):
            raise ValueError(("Bad control battery", name, lv))
        ctrl = (
            {
                **dict(zip(CONTROLS, c[:5], strict=True)),
                "mode": 0,
                "source": source,
                "panel_ref": c[5] if len(c) == 7 else None,
                "panel_bard": c[6] if len(c) == 7 else None,
            }
            if c
            else {}
        )
        ref = self.func[lv][key(co, REF, area)][0]
        daily = {}
        if d:
            for ix, values, r in zip(days(lv), d, ref, strict=True):
                if len(values) not in (4, 5) or not all(-1e-9 <= x <= 1 + 1e-9 for x in values[:4]):
                    raise ValueError(("Invalid day probabilities", name, lv, area, ix))
                margin = 100 * (values[0] - r[0])
                if len(values) == 5:
                    # A funded portfolio can average the within-draw contrasts
                    # before mixing seats. Preserve that order after checking it.
                    if abs(margin - values[-1]) > 1e-8:
                        raise ValueError(("Different replacement", name, lv, area, ix))
                    margin = values[-1]
                daily[ix] = {
                    **dict(zip(MEASURES, values[:4], strict=True)),
                    "margin": margin,
                    "source": source,
                }
        fields = (
            {coord: dict(a=q[0], b=q[1], source=source) for coord, q in zip(FIELDS, f, strict=True)}
            if f
            else {}
        )
        return daily, fields, ctrl

    def damage_terms(self, name, lv, env, team):
        spend, windows, pair, ref = self.reference
        labels = {lane: label for label, lane in CN.items()}
        t = tier(lv)
        col = int(team == "bard")
        pool = self.damage[lv]

        def value(who, idx, view):
            return pair(pool[who][idx][view] / 100, ref(lv, LANES[idx]), pool["Bard"][idx][view] / 100)[col]

        rows = []
        values = {}
        for idx, lane in enumerate(LANES):
            rate = spend[labels[lane][-2:]]
            for view, label in enumerate(("N", "own")):
                x = value(name, idx, view)
                if name in self.refs:
                    paid, anchor = self.refs[name]
                    x = x - value(paid, idx, view) + value(anchor, idx, view)
                values[lane, view] = x
                rows.append(
                    dict(
                        term_id=f"damage.common.{lane}.{label}",
                        group="damage",
                        default_weight=0.05 / 6 * (rate if view else 1 - rate),
                        raw_seat_pp=x,
                    )
                )
        zone, share = self._region(name, lv)
        for i, (short, paid, site) in enumerate(windows[t - 1]):
            x = values[CN[short], int(paid)]
            if env == "setting" and share:
                bridge = self.regions[name, lv, zone, i]
                x += share * (bridge[2 + col] - bridge[col])
            rows.append(
                dict(term_id=f"damage.tier.{t}.{i}", group="damage", default_weight=0.05 / 8, raw_seat_pp=x)
            )
        return rows

    def terms(self, who, lv, env, team, shelf):
        name = alias(who, shelf if not who.startswith("build:") or shelf != "same" else "default")
        result = self.score_terms(name, lv, env, team, rules="current")
        result.extend(self.damage_terms(name, lv, env, team))
        return result

    def qualifications(self, who, t, env, shelf):
        name = alias(who, shelf if not who.startswith("build:") or shelf != "same" else "default")
        if not any(self._region(name, lv)[1] for lv in range(LEVELS[t - 1][0], LEVELS[t - 1][1] + 1)):
            env = "standard"
        return self._qualified(name, t, env)

    def _qualified(self, name, t, env):
        rows = []
        lo, hi = LEVELS[t - 1]
        for lv in range(lo, min(hi, self.names[name]["cap"]) + 1):
            primary = functional(self, name, lv, mode=2)
            zone, p = self._region(name, lv)
            if env == "setting" and p:
                other = functional(self, name, lv, zone, mode=2)
                for a, b in zip(primary, other, strict=True):
                    if a["predicate"] != b["predicate"]:
                        raise ValueError("Unmatched qualification")
                    both = a["passed"] and b["passed"]
                    for c in ("direct", "bridge"):
                        a[c] = (1 - p) * a[c] + p * b[c]
                    a["passed"] = bool(
                        both
                        if a["predicate"] == "第二个独立岗位"
                        else a["prereq"]
                        and b["prereq"]
                        and (
                            a["direct"] + 1e-9 >= a["threshold"]
                            or both
                            and a["bridge"] + 1e-9 >= a["secondary_threshold"]
                        )
                    )
            rows.append(primary + damage_and_joint(self, name, lv, 2, n_rates=self.n_rates))
        proof = decide(rows)
        proof["passed_by_level"] = [[r["predicate"] for r in level if r["passed"]] for level in rows]
        return proof["cap_start_score"], proof
