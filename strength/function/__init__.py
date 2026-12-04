"""Source-backed function scores, scenario observations and causal replays."""
from .store import FunctionStore

def build(output_dir, **options):
    from .release import build as render
    return render(output_dir,**options)

def verify(output_dir, **options):
    from .build import verify as validate
    from .release import verified
    from pathlib import Path
    report=validate(output_dir,**options)
    current=verified(Path(output_dir))
    return {**report,"current_signed_files":len(current["files"]) if current else 0}

__all__=("FunctionStore","build","verify")
