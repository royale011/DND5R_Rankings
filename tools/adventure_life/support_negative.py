"""Never commit an action from a replay as part of a player's history."""

import sys
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace as NS

from strength.adventure.chain_catalog import require

from support13 import enabled, shares
from support_check import events, read
from support_report import profile_trace


def try_cases(where):
    fixtures = {}
    for j in (0, 4, 28):
        players = read(where / "binding.json")["meta"]
        seed, slot, seats = players["opening"][j]
        for raw, track in profile_trace(where, j).values():
            identity, num = raw[:2]
            party = seats.copy()
            party[slot] = players["byRole"][identity][num]
            for i, row in enumerate(track):
                if row[1] in ("preserve", "spark", "grant", "rest", "muster", "spell"):
                    fixtures.setdefault(
                        row[1], (track, i, [identity, slot, party, True])
                    )
    total = []

    def fault(what, fn, text):
        v, i, args = fixtures[what]
        events(v, *args)
        k = deepcopy(v)
        fn(k[i])
        require(v != k, "no disturbance")
        try:
            events(k, *args)
        except ValueError as e:
            require(text in str(e), (what, text, str(e)))
            total.append(text)
        else:
            raise ValueError(("accepted", what, text))
        events(v, *args)

    fault("spark", lambda e: e.__setitem__(4, e[3]), "payment")
    fault("spark", lambda e: e[5][0].__setitem__(0, e[2]), "spark")
    fault("spark", lambda e: e[5][0].__setitem__(5, 35), "false range")
    fault("spark", lambda e: e[5][0].__setitem__(4, 40), "spark")
    fault("grant", lambda e: e.__setitem__(3, True), "unauthorized")
    fault("grant", lambda e: e.__setitem__(5, 4), "unauthorized")
    fault("rest", lambda e: e.__setitem__(4, e[3]), "short rest")
    fault("preserve", lambda e: e[5][0].__setitem__(4, e[5][0][4] + 1), "domain")
    fault("preserve", lambda e: e[5][0].__setitem__(3, 25), "half")
    fault("preserve", lambda e: e[5].append(e[5][0]), "payment")
    fault("muster", lambda e: e.__setitem__(11, 10), "healing ledger")
    fault("muster", lambda e: e.__setitem__(0, "reconstruction"), "replayed branch")
    fault("spell", lambda e: e.__setitem__(2, 1), "wrong caster")

    def hero(i, hp, maximum=107):
        return NS(i=i, hp=hp, active=True, life=NS(maximum=maximum, dead=False))

    a = hero(0, 0)
    b = hero(1, 41)
    c = hero(2, 54)
    d = hero(3, 0)
    d.life.dead = True
    require(
        [(q.i, h) for q, h in shares([b, c, d, a])] == [(0, 53), (1, 12)],
        "living bloodied patients",
    )
    a.card = NS(training=(("Cleric", 13),))
    a.level = lambda _: 13
    a.awake = True
    a.can_present = False
    a.stock = {"channel": 3}
    require(not enabled(a), "absent symbol")
    a.can_present = True
    require(enabled(a), "missing symbol")
    a.stock["channel"] = 0
    require(not enabled(a), "exhausted")
    print(len(total), "rejected and controls passed")


if __name__ == "__main__":
    try_cases(Path(sys.argv[1]))
