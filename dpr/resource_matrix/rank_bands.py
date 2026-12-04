"""Frozen DPR calibration. These thresholds never change a damage roll."""
from fractions import Fraction
from math import isfinite

# Ordinary grades use effective HP removal. EX requires separate named-target evidence.
DPR_SCALE_VERSION = "dpr-v2.3"
RANKS = "S+ S S- A+ A A- B+ B B- C+ C C- D E E- F".split()
# The D boundary is strictly above 3%. All boundaries from C- upward are inclusive.
E_MIN_PERCENT, E_MAX_PERCENT = .97, 3
LOW_BOUNDS = (E_MAX_PERCENT, E_MIN_PERCENT, 0, 0)
BANDS = {
    "sustained": (29.66, 26.67, 22.98, 20.38, 18.51, 15.63, 14.14, 13.2, 12.34, 11.02, 10.16, 9.3, *LOW_BOUNDS),
    "burst":     (39.63, 34.06, 30.45, 27.83, 23.78, 20.05, 16.57, 15.38, 12.3, 9.61, 8.31, 7.23, *LOW_BOUNDS),
    "aoe":       (45, 40, 34.96, 29.17, 25.18, 21.57, 17.45, 14.24, 12.5, 10.14, 8.54, 5.86, *LOW_BOUNDS),
}
T4_BURST_BANDS = (30.23, 28.37, 26.21, 24.22, 22.27, 19.57, 17.17, 14.84, 12.34, 10.14, 100/12, 7.34, *LOW_BOUNDS)
BAND_STATUS = dict.fromkeys(BANDS, "定稿")
RAW_EX_SCREEN_PERCENT = {"sustained": 45, "burst": 100, "aoe": 100}
EX_MIN_SUCCESS_PROBABILITY = 0.50


# Historical reachability anchors for the shared tier ranges. Actual display
# cuts are fitted separately to the saved official stage measurements.
REFERENCE_OPENINGS = {"sustained":30, "burst":40, "aoe":45}
# Subsequent measurements are published in official/tiers.csv and checked
# against their own independent leaders in official/ceiling-check.csv.
CALIBRATED_PEAKS = {
    "sustained": (30.07903189724781, 27.660785326817965, 28.626262326951604, 30.201143193980002),
    "burst": (32.36956926814802, 31.80258260876495, 40.646388055494256, 31.218227993755416),
    "aoe": (30.882140387941625, 38.617154063600616, 35.12725164207211, 49.519053286211275),
}

def verified_opening_cutoff(kind, measured, independent):
    """Largest opening grid point reached in both all-tier measurements."""
    step={"sustained":2,"burst":5,"aoe":5}[kind]
    if any(len(v)!=4 or any(not isfinite(x) or x<0 for x in v) for v in (measured,independent)):
        raise ValueError("an opening cutoff needs four finite tier peaks from each measurement")
    peak=min(max(measured),max(independent))
    return step*int(Fraction(str(peak))//step)


def calibrate_tiers(bounds, peaks):
    """Carry the entire scale forward while any remaining tier reaches its S+."""
    if len(peaks) != 4 or any(not isfinite(p) or p < 0 for p in peaks):
        raise ValueError("calibration needs four finite nonnegative tier peaks")
    overall = max(peaks)
    if overall < bounds[0]:
        raise ValueError("the opening S+ threshold exceeds the measured corpus peak")
    active = bounds
    result = []
    for i in range(len(peaks)):
        remaining = max(peaks[i:])
        if remaining < active[0]:
            # Preserve the opening S+ to peak ratio without compounding rounding.
            top = int(bounds[0] * Fraction(str(remaining)) / Fraction(str(overall)))
            scale = Fraction(top - 20, bounds[0] - 20)
            active = tuple(
                20 + int((cut - 20) * scale + Fraction(1, 2)) if cut > 20 else cut
                for cut in bounds
            )
            if any(a <= b for a, b in zip(active[:-4], active[1:-4])):
                raise ValueError("the measured peak requires recalibrating the bands above 20%")
        result.append(active)
    return tuple(result)


TIER_BANDS = {"sustained": (BANDS["sustained"],)*4,
              "burst": (BANDS["burst"],)*3 + (T4_BURST_BANDS,),
              "aoe": (BANDS["aoe"],)*4}
# The three-target T4 high bands use Meteor Swarm and the exceptional
# non-Meteor area result as references. A+ and lower use the common AoE scale.
T4_RANGED_AOE_TOP_BOUNDS = (49, 46.7, 38.19)


def bands_for(lane, tier):
    if type(tier) is not int or not 1 <= tier <= 4:
        raise ValueError("DPR tier must be an integer from 1 through 4")
    bounds=TIER_BANDS[lane.rsplit("_", 1)[-1]][tier-1]
    if lane=="ranged_aoe" and tier==4:
        return T4_RANGED_AOE_TOP_BOUNDS + bounds[3:]
    return bounds


def grade(lane, percent, tier=1):
    """Grade a tier's unrounded effective HP percentage. Two arguments use the opening scale."""
    bounds = bands_for(lane, tier)
    if not isfinite(percent) or percent < 0:
        raise ValueError("effective HP percentage must be finite and nonnegative")
    if percent == 0:
        return "F"
    if percent < E_MIN_PERCENT:
        return "E-"
    if percent <= E_MAX_PERCENT:
        return "E"
    return next(rank for rank, lower in zip(RANKS, bounds) if percent >= lower)


