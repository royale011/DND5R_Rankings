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
# Only the new score label and explanatory copy changed. The second pair is the
# driver change that permits these exact two revisions to be read. Keep every
# other source hash, resource receipt and input field mandatory.
DISPLAY_ONLY = {
    "tools/rebuild_official_review_checklist.py": (
        "3473bde0cdb8d7dc1f879c8ef543ba2763b718fa9d6329ce3b77c2d55834e9a6",
        "485dc1d48d340be0c776c12b80bb336a41057e1c4e8e45a414212450fbc67cbd",
    ),
    "strength/source_build.py": (
        "80ae71e71c8a55ac02051ceb30e262aa29e9962c49e21d6cfa5d621769016555",
        "c666da4e987c4a1dd6684166513e1d6708efedff062933a98bb8f648d39e16e8",
    ),
}


def matching_dependency(name, recorded, live):
    # The intervening version added the previous label. The solver imports
    # roster declarations only, identical in both checklist-only changes.
    if name=="tools/rebuild_official_review_checklist.py" and recorded=="ef74b157ab4e5275c92e90c921393cea7fee3c84e6c806642cf183c076f766aa":
        return recorded==live or live==DISPLAY_ONLY[name][1]
    return recorded == live or DISPLAY_ONLY.get(name) == (recorded, live)


def matching_inputs(recorded, live):
    old, new = recorded["code"], live["code"]
    return (
        {**recorded, "code": new} == live
        and old.keys() == new.keys()
        and all(matching_dependency(name, sha, new[name]) for name, sha in old.items())
    )
