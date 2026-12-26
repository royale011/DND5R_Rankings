import subprocess
import unittest

from strength.adventure import spire_recovery as r


class Rest(unittest.TestCase):
    def test_recheck(self):
        r.run()

    def one(self, state, kind="short", **patch):
        return r.replay([(state, r.request(kind) | patch)])[0]

    def test_clock(self):
        for ready, span in ((False, 3672), (True, 3648)):
            s = r.initial(ready=ready)
            self.assertEqual(
                self.one(s, deadline=s["now"] + span - 1)["status"], "insufficient-time"
            )
            done = self.one(s, deadline=s["now"] + span)
            self.assertEqual(done["elapsed"], span)
            self.assertEqual(done["state"]["pool"]["pact"], 3)
            self.assertEqual(done["state"]["pool"]["light"], 0)
            self.assertEqual(done["state"]["pool"]["hands"], 0)
            self.assertEqual(done["state"]["pool"]["focus"], 16)
            self.assertTrue(done["wardActive"])
            self.assertEqual(s["pool"]["focus"], 0)

    def test_partial(self):
        s = r.initial()
        for field in ("act", "h1"):
            q = r.initial()
            q["team"][1][field] = False
            self.assertEqual(self.one(q)["status"], "other-access-needed")
            self.assertEqual(self.one(q)["state"], q)
        for key in ("deathwhisper", "clearPath"):
            self.assertEqual(self.one(s, **{key: False})["status"], "unproven")
        self.assertEqual(self.one(r.initial(hp=0))["status"], "other-access-needed")
        self.assertEqual(self.one(s, "direct")["state"]["pool"]["eighth"], 0)

    def test_legal_clock(self):
        s = r.initial()
        self.assertEqual(self.one(s, "long", wait=False)["status"], "too-early")
        s["team"][0]["last"] = 3600
        after = self.one(s, "long")
        self.assertEqual(after["state"]["now"], 25 * 3600 + 24)
        self.assertFalse(after["wardActive"])
        self.assertEqual(after["state"]["pool"]["eighth"], 1)
        self.assertEqual(after["state"]["healing"], s["healing"])
        self.assertEqual(after["state"]["goldCP"], s["goldCP"])
        self.assertTrue(all(p["hp"] == p["max"] for p in after["state"]["team"]))

    def test_no_book_loan(self):
        s = r.initial()
        s["pool"]["book"] = False
        after = self.one(s, recoverFours=0)
        self.assertEqual(after["state"]["pool"]["fourth"], 0)
        reply = subprocess.run(
            ["node", "--v8-pool-size=1", str(r.HERE / "spire_rest.mjs")],
            input=r.encode([(s, r.request("short"))]),
            capture_output=True,
            check=False,
        )
        self.assertNotEqual(reply.returncode, 0)
        self.assertIn(b"cannot recover", reply.stderr)
