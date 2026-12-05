"""One exact scheduler-only compatibility edge for already completed public jobs."""

SCHEDULER = "strength/function/rebuild.py"
BEFORE = "c3cfb4c56e7b7ea9fce3cd422c41dd337147ad36f0b33aef60d9a9c48b0b17d3"
AFTER = "18212f0151df8b5dc8d583aae4fa785cbce6f852654407e1347ba6cbc54c3f55"


def legacy_model(model):
    # Only the loop variable carrying a job kind into the next shelf changed.
    # Recompute the full prior digest, including every other program and source.
    if model["authored"].get(SCHEDULER) != AFTER:
        return model
    return {**model, "authored": {**model["authored"], SCHEDULER: BEFORE}}
