from unittest import TestCase

from strength.adventure import snapshot_checks as trial


class SharedState(TestCase):
    def test_all_events(self):
        proof, rows = trial.verify()
        self.assertEqual(sum(int(t["events"]) for t in rows), 292961)
        for t in rows:
            raw = {
                "script": proof["reference"],
                "verified": True,
                "view": t["view"],
                "audit": {"count": int(t["events"]), "stamp": t["audit"]},
            }
            newer = {**raw, "script": proof["trial"]}
            trial.compare(t, raw, newer, proof)
            for field, v in (
                ("verified", False),
                ("view", "different"),
                ("script", raw["script"]),
                ("audit", {**raw["audit"], "count": 0}),
            ):
                self.assertRaises(
                    ValueError, trial.compare, t, raw, {**newer, field: v}, proof
                )
