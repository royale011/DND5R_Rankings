import sys
from pathlib import Path

from strength.adventure import giants_edition as gi
from strength.adventure import party_battle_edition as party
from strength.adventure import steading_choices as st


def create(folder, n):
    import shutil

    from strength.adventure.chain_catalog import require

    require(n in (5, 11), "unreviewed level")
    require(
        folder.resolve().is_relative_to(Path("/tmp"))
        and not folder.exists()
        and shutil.disk_usage(Path.home()).free > 317 << 30
        and shutil.disk_usage("/tmp").free > 10 << 30,
        "external scratch space",
    )
    size = 4 if n == 5 else 6
    picks = [
        f"{k}:{n}:0:0:{i}:0"
        for k in gi.CLASSES
        for i in (range(size) if k != "Rogue" else [0])
    ]
    choices = (
        {k: [q + "|XPHB" for q in v] for k, v in gi.CHOICES.items()}
        if n == 5
        else dict(zip(gi.CLASSES[:3], st.CANTRIPS.values(), strict=True))
    )
    pg = party.build(
        folder,
        picks,
        cantrip_choices={
            k: choices[k.split(":")[0]] for k in picks if k.split(":")[0] in choices
        },
        invocation_choices={
            k: st.invocation_journal()
            for k in picks
            if n == 11 and k.startswith("Warlock:")
        },
    )
    print(n, pg, flush=True)
    (folder / "ref").write_text(pg.name)


if __name__ == "__main__":
    create(Path(sys.argv[1]), int(sys.argv[2]))
