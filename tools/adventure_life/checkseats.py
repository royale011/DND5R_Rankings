import os
import subprocess
from pathlib import Path

p = Path(os.environ["LC"])
(p / "seated").mkdir(exist_ok=True)
for lv in range(1, 21):
    subprocess.run(
        ["node", Path(__file__).with_name("verify_lineup.mjs"), str(lv)], check=True
    )
