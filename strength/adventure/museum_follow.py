"""Track the eastern sentry along a witnessed retreat. XDMG pp. 52-53."""

from .chain_catalog import require
from .museum_floor import die


class Tail:
    def __init__(self, edges, seed, n, role, log):
        self.edges = edges
        self.seed, self.n, self.role, self.log = seed, n, role, log
        self.start = next(i + 1 for i, e in enumerate(edges) if e.to == (-1, 6, 0))
        self.turn = next(i + 1 for i, e in enumerate(edges) if e.to == (-1, -1, 0))
        self.bend = next(i + 1 for i, e in enumerate(edges) if e.to == (6, -1, 0))
        self.top = next(i + 1 for i, e in enumerate(edges) if e.to == (6, 0, 6))
        self.window = next(i + 1 for i, e in enumerate(edges) if e.part == "outside")
        self.position = None
        self.done = False
        self.dashes = [0, 0]
        self.fatigue = [0, 0]
        self.round = 0

    def stride(self):
        return max(0, 30 - 5 * self.fatigue[0])

    def wear(self, i, t):
        self.dashes[i] += 1
        mod = self.role["con"] if not i else 1
        if self.dashes[i] <= 3 + mod:
            return
        d = die(self.seed, self.n, "chase/con/" + str(i) + "/" + str(self.round))
        # Use Constitution saves, not the ability modifier alone.
        bonus = self.role["conSave"] if not i else 1
        if d + bonus - 2 * self.fatigue[i] < 10:
            self.fatigue[i] += 1
        self.log.append([t, "fatigue", i, d, bonus, self.fatigue[i]])

    def follow(self, t, index, watched):
        if self.done or index < self.start:
            return None
        if self.position is None:
            if watched:
                self.position = self.start
            elif index < self.start + 4:
                # Coming from (-2,2), before the junction has been crossed.
                held = (
                    die(self.seed, self.n, "V12/first") + max(self.role["saves"]) < 11
                )
                self.log.append([t, "meet", index, held])
                if held:
                    return "caught-in-V12"
                self.position = index - 1
                return None
            else:
                self.position = self.start + 3
        self.round += 1
        initial = self.position
        # The guard comes from the adjacent guard post, not inside the
        # runner's square. First lateral step costs 5 feet.
        spent = 5 if self.round == 1 else 0
        if (
            self.round == 1
            and not watched
            and initial == self.start + 3
            and index > initial + 1
        ):
            self.position += 1
        speed = max(0, 30 - 5 * self.fatigue[1])
        # Only upon seeing the next leg is the continuation followed.
        hidden = False

        def screened(a, b):
            return (
                a < self.turn < b
                or a < self.bend < b
                or a < self.top < b
                or a < self.window < b
            )

        hidden = screened(self.position, index)
        while self.position + 1 < index:
            e = self.edges[self.position]
            if e.part in ("drop", "descent"):
                break
            cost = e.factor * 5
            if spent + cost > speed * 2:
                break
            spent += cost
            self.position += 1
        near = self.position + 1 == index
        self.log.append(
            [t, "chase", initial, self.position, index, spent, speed, hidden]
        )
        require(self.position < index and spent <= 2 * speed, "illegal guard approach")
        if near and spent <= speed:
            held = (
                die(self.seed, self.n, "chase/action/" + str(self.round))
                + max(self.role["saves"])
                - 2 * self.fatigue[0]
                < 11
            )
            self.log.append([t, "intercept", held])
            if held:
                return "caught-on-route"
        if spent > speed:
            self.wear(1, t)
        if self.round > 1:
            self.wear(0, t)
        if self.stride() == 0:
            return "spent-runner"
        if self.fatigue[1] >= 5:
            self.done = True
        if hidden and not near and not self.done:
            # Uncrowded passage versus the attic with stacked crates.
            draws = [
                die(self.seed, self.n, "chase/hide/" + str(self.round) + "/" + str(j))
                for j in range(2)
            ]
            mod = self.role["stealth"] - 2 * self.fatigue[0]
            best = index > self.top and index < self.window
            face = max(draws) if best else min(draws)
            self.done = face + mod > 12
            self.log.append([t, "obscured", draws, best, mod, self.done])
        return None
