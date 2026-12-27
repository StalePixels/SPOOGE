# Build and share

```
make            build/debug/mygame.nex, for daily work
make release    build/release/mygame.nex, for players
make clean      deletes build/
```

The compiler looks for better code in a release, and takes longer. Each type has its own folder, so you can go from one to the other without `make clean`. `make V=1` prints the full commands. The framework's [tools.md](https://github.com/StalePixels/gitinit2gameshit/blob/main/docs/tools.md#how-a-project-is-laid-out) describes the build.

`make` also does these when their sources change:

- It checks `game.cfg` and writes `src/config.h`.
- It checks `gfx/pictures.json` and writes `src/disk/pics.h` and `src/disk/regions.h`.
- It adds the masks and the palettes to the NEX.

It does not make masks from your PNGs. Run `tools/masks.py make` for that ([pictures.md](pictures.md)).

The build does not need the original files. Only `tools/masks.py` reads them, in `original/`. So a person who clones your game can build it at once, after `git submodule update --init`.

## What goes on the card

Two things go in one folder on the SD card:

- `build/release/mygame.nex`. Everything of yours is in this one file.
- The original files, with the names in `game.cfg`. Leave out those with an `nbn_path`, which the program downloads.

## What to give to players

Give them the NEX, and say which original files it needs. Never put an original file in the zip or in git. The original belongs to its owner, and `.gitignore` already keeps `original/` and the finished PNGs out.
