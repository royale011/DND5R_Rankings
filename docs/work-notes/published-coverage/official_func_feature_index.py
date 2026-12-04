"""Publish the three tested seats for each of the eleven controlled functions."""
from math import fsum
from official_func_summary import HERE, SUBJECTS, AXES, CASES, controlled, levels, rows, export


def publish(feature=None):
    import official_paid_apply as paid
    assert paid.SCALE == 1 and len(AXES) == 11 and len(CASES) == 4 and abs(sum(CASES) - 1) < 1e-12
    if feature is None:
        _, _, feature = controlled(set(SUBJECTS), range(1, 5))
    out = []
    for who, cls in SUBJECTS.items():
        for t in range(1, 5):
            lvs = levels(t)
            for axis in AXES:
                cases = [(w, feature(who, lv, axis, c)) for lv in lvs for c, w in zip("ABCD", CASES)]
                assert len(cases) == 4 * len(lvs)
                points = [fsum(w * cell[seat] for w, cell in cases) / len(lvs) for seat in range(3)]
                assert all(0 <= x <= 1 for x in points), (who, t, axis, points)
                out.append((who, cls, t, axis, *points, len(lvs), 4))
    assert len(out) == len({(r[0], r[2], r[3]) for r in out}) == len(SUBJECTS) * 4 * len(AXES)
    file = "official-controlled-features.csv.gz"
    export(file, "身份 本职 Tier 分项 本席完成率 普通替补完成率 固定诗人完成率 实测等级数 题目数".split(), out)
    assert sum(1 for _ in rows(HERE / file)) == len(out)
    print("受控三席、逐阶十一项", len(out), flush=True)


if __name__ == "__main__":
    publish()
