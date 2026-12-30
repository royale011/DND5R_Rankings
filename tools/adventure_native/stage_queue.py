"""Complete the isolated short-queue kit after dice_stage.py, without another GPU run."""

from pathlib import Path
import sys, shutil
from strength.adventure.chain_catalog import require
from strength.storage import checksum
import seed_source, wave_source


def main(folder, scratch):
    require(
        folder.resolve().is_relative_to("/tmp")
        and not folder.is_symlink()
        and not scratch.exists(),
        "fresh isolated directory",
    )
    scratch.mkdir()
    seed_source.export(folder, scratch / "one")
    wave_source.export(folder, scratch / "many")
    for name in (
        "short_bench.py",
        "short_queue.py",
        "independent.py",
        "long_queue.py",
        "balance.py",
        "cooperate.py",
        "seed_rows.cpp",
        "splice.cpp",
    ):
        target = folder / name
        require(not target.exists(), "existing module")
        shutil.copyfile(Path(__file__).with_name(name), target)
    require(
        checksum(folder / "waves.json")
        == "8bb66e854573695b811dad5eddf9c784cf007fa942f5b01e2ca02f0e20da736a"
        and checksum(folder / "seeds.json")
        == "5e24104057ff43ea690159bbaa6dc58f7d2351ce431aeee952fb4b7638fa825e",
        "review new references",
    )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:3]))
