# Start a game

This page goes from nothing to a program that runs on the Next and checks your original file. You need a file of the original game, such as a TAP, a DSK or a .z80 snapshot.

## What you need

- git, GNU make, and Python 3.9 or later.
- Docker, with the image `z88dk/z88dk:latest` (`docker pull z88dk/z88dk:latest`). z88dk itself does not have to be on your computer.
- A network connection. SPO/OGE and each new game get the framework from GitHub.
- A ZX Spectrum Next, or an emulator that starts NextZXOS from an SD card image.

## Get SPO/OGE

```
git clone https://github.com/StalePixels/SPOOGE.git
cd SPOOGE
make
```

Or download the zip from GitHub, unpack it, and run `make` in its folder. `make` gets the framework, and in an unpacked zip it first turns the folder into a clone. You run it once.

## Make the game

Go to the folder that has your original file, and give `new` a name for the game and the name of the file. The examples in these pages use `mygame` and `GAME.TAP`.

```
path/to/SPOOGE/spooge.py new mygame GAME.TAP
```

The first name, `GAMENAME`, is that of the folder and of the NEX. It has letters, digits and `_`, and starts with a letter.

The second, `FILENAME`, is a name and not a path. The file has this one name everywhere: in the current folder when you run `new`, on the SD card, and on the server if there is a download. Use the server's name from the start if you want a download.

`new` makes the folder `mygame`:

| Path | What it is |
|---|---|
| `game.cfg` | the settings, with the size and the CRC32 of your file ([game-cfg.md](game-cfg.md)) |
| `original/` | the copy of your file, which git ignores |
| `src/main.c` | the start of your game ([game-code.md](game-code.md)) |
| `src/boot/`, `src/disk/` | the start-up, and the code that reads the original files |
| `gfx/` | the table of the pictures, and your masks ([pictures.md](pictures.md)) |
| `tools/`, `spooge.mk`, `Makefile`, `banks.mk` | the tools and the build ([building.md](building.md)) |
| `lib/gitinit2gameshit` | the framework, a submodule |

It is a git repository with no commit yet. The first commit is yours to make. When `new` cannot finish, it says why and leaves nothing behind.

## More than one file

A game has at most 4 original files. Name them all in `new`:

```
path/to/SPOOGE/spooge.py new mygame SIDE1.TAP SIDE2.TAP
```

Or add one later. Copy the file to `original/`, then run `add` in the folder of the game:

```
cp SIDE2.TAP mygame/original/
cd mygame
path/to/SPOOGE/spooge.py add SIDE2.TAP
```

`add` writes a new section in `game.cfg`, `[file2]` for the second file.

## Run it

```
cd mygame
make
```

Copy `build/debug/mygame.nex` and `GAME.TAP` to one folder on the SD card. Open the NEX in the NextZXOS Browser, or go to its folder and type `.nexload mygame.nex`.

The program checks the file, then the screen goes black. That is the empty game: `src/main.c` has nothing after the start-up yet, and `game.cfg` does not say where the loading screen is.

## What next

1. Give the game its title and colours, and a download if a server has the file: [game-cfg.md](game-cfg.md). What the player then sees is in [start-up.md](start-up.md).
2. Show the original loading screen: [loading-screen.md](loading-screen.md).
3. Take pictures from the original and colour them: [pictures.md](pictures.md).
4. Write the game: [game-code.md](game-code.md), with the RAM that you can use in [memory.md](memory.md).
