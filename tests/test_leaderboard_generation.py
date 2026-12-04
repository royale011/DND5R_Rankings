from __future__ import annotations

from pathlib import Path
import sys
import unittest


TOOLS = Path(__file__).resolve().parents[1] / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

from ranking_scale import OverallReview, OverallRow  # noqa: E402
from rebuild_class_leaderboards_from_reviews import (  # noqa: E402
    NON_FIRST_PARTY_BASE_CLASSES,
    leaderboard_block_start,
    render_leaderboard,
)


class LeaderboardGenerationTests(unittest.TestCase):
    def test_all_external_base_class_ecosystems_keep_a_main_board(self) -> None:
        self.assertTrue(
            {"Scholar", "Tamer", "Treasure Hunter", "Warden"}
            <= NON_FIRST_PARTY_BASE_CLASSES
        )

    def test_rebuild_replaces_the_earliest_old_leaderboard_variant(self) -> None:
        text = (
            "before\n\n"
            "## UA/合作方/第三方子职分阶段排行榜\nold external\n\n"
            "## 分阶段子职排行榜\nold main\n\n"
            "## 设计相关评分\nafter\n"
        )
        self.assertEqual(
            leaderboard_block_start(text),
            text.index("## UA/合作方/第三方子职分阶段排行榜"),
        )

    def test_legacy_ex_is_versioned_and_visibly_namespaced(self) -> None:
        review = OverallReview(
            "overall-v1.0",
            (OverallRow("Tier 1（1-4）", "EX", "legacy reason"),),
        )
        output = render_leaderboard("test board", {"option": review})
        self.assertIn("| T1 | legacy_EX | overall-v1.0 | option |", output)
        self.assertNotIn("| T1 | EX |", output)

    def test_mixed_version_board_fails_before_render(self) -> None:
        old = OverallReview(
            "overall-v1.0",
            (OverallRow("Tier 1（1-4）", "A", "old"),),
        )
        new = OverallReview(
            "overall-v2.0",
            (OverallRow("Tier 1（1-4）", "A", "new"),),
        )
        with self.assertRaisesRegex(ValueError, "mixes overall scale versions"):
            render_leaderboard("mixed board", {"old": old, "new": new})


if __name__ == "__main__":
    unittest.main()
