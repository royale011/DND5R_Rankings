"""Exact compatibility edges for completed jobs with unchanged measurement inputs."""

SCHEDULER = "strength/function/rebuild.py"
BEFORE = "c3cfb4c56e7b7ea9fce3cd422c41dd337147ad36f0b33aef60d9a9c48b0b17d3"
AFTER = "18212f0151df8b5dc8d583aae4fa785cbce6f852654407e1347ba6cbc54c3f55"


def legacy_model(model):
    # Only the loop variable carrying a job kind into the next shelf changed.
    # Recompute the full prior digest, including every other program and source.
    if model["authored"].get(SCHEDULER) != AFTER:
        return model
    return {**model, "authored": {**model["authored"], SCHEDULER: BEFORE}}

# The resource roster imports REVIEW_SUCCESSIONS from the checklist generator.
# This compatibility applies only to the roster consumed by source jobs.
# f34d181e changed row_date() and main() (discovery and checklist copy).
# Row and REVIEW_SUCCESSIONS stayed identical. Preserve the original edges,
# and keep source versions, resource receipts and every other input mandatory.
CHECKLIST = "tools/rebuild_official_review_checklist.py"
INTERMEDIATE = "ef74b157ab4e5275c92e90c921393cea7fee3c84e6c806642cf183c076f766aa"
PRE_DISCOVERY = "485dc1d48d340be0c776c12b80bb336a41057e1c4e8e45a414212450fbc67cbd"
DISPLAY_ONLY = {
    CHECKLIST: (
        "3473bde0cdb8d7dc1f879c8ef543ba2763b718fa9d6329ce3b77c2d55834e9a6",
        "b03c5646eb424c047bd61130ca4be51dd3152b28c8518b18a46ab54e62780427",
    ),
    "strength/source_build.py": (
        "80ae71e71c8a55ac02051ceb30e262aa29e9962c49e21d6cfa5d621769016555",
        "c666da4e987c4a1dd6684166513e1d6708efedff062933a98bb8f648d39e16e8",
    ),
}


def matching_dependency(name, recorded, live):
    if name == CHECKLIST:
        oldest, current = DISPLAY_ONLY[CHECKLIST]
        if live == PRE_DISCOVERY and recorded in (oldest, INTERMEDIATE):
            return True
        if live == current and recorded in (INTERMEDIATE, PRE_DISCOVERY):
            return True
    return recorded == live or DISPLAY_ONLY.get(name) == (recorded, live)


def matching_inputs(recorded, live):
    old, new = recorded["code"], live["code"]
    return (
        {**recorded, "code": new} == live
        and old.keys() == new.keys()
        and all(matching_dependency(name, sha, new[name]) for name, sha in old.items())
    )
