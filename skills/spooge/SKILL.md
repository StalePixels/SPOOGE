---
name: spooge
description: Turn a classic ZX Spectrum game, from its tape, disk or .z80 file, into a finished enhanced game for the ZX Spectrum Next with SPO/OGE.
argument-hint: "[name] [file] [dir]"
arguments: [name, file, dir]
disable-model-invocation: true
---

# Enhance a classic game

- Program name, GAMENAME: `$name`
- Original file, FILENAME: `$file`
- Project folder: `$dir`

You take a game that somebody played on a 48K or 128K Spectrum and make it a program of its own for the ZX Spectrum Next. The player gets the same game, with 256-colour pictures, hardware sprites and a full frame rate. SPO/OGE makes the start of the program: it finds the player's original file, checks it, shows its loading screen, and reads bytes from it. You write the engine that plays that file on the Next.

## What an enhancer is

**Reuse everything that you can, and write code only for what you cannot reuse. Do not redo it all in C: that is the wrong idea.** Pictures, levels, tables, texts, tunes and sounds come out of the player's file as they are. The start-up, the download, the masks and the loading come from SPO/OGE, and the drawing, sprites, DMA and sound calls from the framework. What is left for you is the engine that joins them.

- **It is nothing without the player's own file.** The graphics, levels, texts, tunes and sounds are read from that file at run time. Without it, the program stops at its start-up screen.
- **What you publish is your own work**: an engine, and masks and pictures that you drew. Nothing of the original is in it.
- **It is not the original converted to C.** Never take the original's routines and turn them into C or assembly one after the other. Learn what the game does, write that down in the map, and build an engine from the map for the Next's own hardware: sprites, Layer 2, DMA, the copper, 2 MB of RAM.
- **C is optional.** Use C, assembly or both, as each part needs.
- **It plays the same game**, by the same rules, because that is what the player's file holds. The enhancement is how it looks, sounds and moves.

Do all nine parts below, in order, to the end. A part is finished when its **Finished** line is true, and not before.

## The arguments

- **name** has letters, digits and `_`, and starts with a letter.
- **file** is the bare name of a file in the folder where this session started. If it is a path, or the file is not there, stop and say so. If it is a zip, stop and ask for the tape, disk or snapshot file that is inside. If it is a `.z80`, read "Snapshots" in [references/mapping.md](references/mapping.md) first: a tape or disk of the same game is better.
- **dir** is the folder of the finished project. It must be new or empty. The project is `dir` itself, not a folder in it.

When one is empty above, ask for everything that is missing in one question. After that, ask only about a choice that changes what the player gets and that neither the original nor these files settle.

If `dir` has a `PROGRESS.md`, an earlier session started this work. Read that file, then go on from the first part that is not finished. If `dir` has anything else in it, stop and say so.

## Rules

1. **Nothing of the original goes into git, the NEX or a release.** No code, data, text or picture made from it, and no text of it in a comment. The game reads all of that from the player's own file at run time.
2. **The game never runs the original's code.** You read that code to learn what the game does. The engine is your own, in C or assembly, and is not a translation of it.
3. **The same game.** Same rules, timing, controls, names, texts and faults. Add and change nothing that the user did not ask for.
4. **SPO/OGE reads, and the game handles what was read.** What only this game needs, such as unpacking, is code of this game. Leave `src/boot/`, `src/disk/`, `src/spooge.h`, `spooge.mk`, `tools/config.py`, `tools/originals.py`, `tools/pack.py`, `tools/pictures.py` and `tools/masks.py` as they are. `make` writes `src/config.h`, `src/disk/pics.h` and `src/disk/regions.h`.
5. **Look before you write.** Search `src/disk/disk.h` and the framework's docs for a function before you write a routine.
6. **A download only when the user gives a server folder.** Then it goes in `nbn_path`. Otherwise the player puts the file on the card. Tell the user once, at the start, that they must own the original or be allowed to use it.
7. **The user commits.** Make no commit, push, publication or version number unless the user asks for it. The framework in `lib/` is a pinned dependency: never edit it.
8. **Report what you saw.** Say which checks ran and which did not. When a doc is wrong or a function does not do what its doc says, tell the user and give the function's name.

## Where to read

`SPOOGE` in these files is the folder of SPO/OGE, which part 1 finds. Its docs are the reference, and this skill does not repeat them. Read `SPOOGE/README.md` and all of `SPOOGE/docs/` in part 1. In the project, read `lib/gitinit2gameshit/AGENTS.md` before you write C. Its rules are yours. Read the page in `lib/gitinit2gameshit/docs/` for each library folder that you use.

Two finished games show the whole method. Clone them outside the project and read them. Copy no code without its reason.

- [ChaseHQ](https://github.com/StalePixels/ChaseHQ): an action game from a disk. Masks, scaled sprites, two Layer 2 buffers, music, speech. Its `AGENTS.md` explains the engine, and `docs/dsk-map.md` is the map of the original.
- [UrbanUpstart](https://github.com/StalePixels/UrbanUpstart): a text adventure in BASIC from a tape. Texts and rules from the BASIC program, pictures that the original draws with commands, and whole new pictures.

## Progress

Keep `PROGRESS.md` in the project folder from part 1 on. Write it for an agent that knows nothing of this session: the path of SPOOGE, the parts that are finished, the next step, decisions with their reasons, and facts about the original that are not in the map yet. Change it at each step that you finish. Keep it out of git with a line in `.git/info/exclude`.

## 1. Set up

Find SPO/OGE. This skill is in its repository, unless somebody copied the skill alone:

```
SPOOGE=$(cd -P "${CLAUDE_SKILL_DIR}" && cd ../.. && pwd)
if [ ! -f "$SPOOGE/spooge.py" ]; then
    SPOOGE="$HOME/.cache/SPOOGE"
    [ -d "$SPOOGE" ] || git clone https://github.com/StalePixels/SPOOGE.git "$SPOOGE"
fi
make -C "$SPOOGE"
```

You need git, GNU make, Python 3.9 or later, and Docker, which must be running. If one is missing, say which and stop. You also need a Next emulator, with its ROM set and an SD card image. The first section of [references/testing.md](references/testing.md) says which, and what to do without one. Read that page now, and ask for what is missing before you build.

`spooge.py new` makes a folder with the program's name in the current folder, and needs the original there. So run it in a temporary folder, then move the result to `dir`. The project can have any folder name, and its submodule still works.

```
work=$(mktemp -d)
cp "FILENAME" "$work/"
(cd "$work" && "$SPOOGE/spooge.py" new GAMENAME "FILENAME")
mkdir -p "DIR" && rmdir "DIR" && mv "$work/GAMENAME" "DIR"
rm -r "$work"
```

`rmdir` fails when `DIR` is not empty, and then nothing is moved. If the game has a second side or disk, the user gives that file too: name both in `new`.

Then:

1. Set `title` in `game.cfg` to the name that the original has on its own title screen, or on its loading screen. With neither, use the name of the file.
2. Find the loading screen with `SPOOGE/docs/loading-screen.md` and set `place`. For a TZX, a Speedlock tape or any other loader that is not the ROM's, first read "TZX files and protected tapes" in [references/mapping.md](references/mapping.md). The script there is `python3 "${CLAUDE_SKILL_DIR}/scripts/tzx.py" FILE`. Use a TZX as it is, and never convert it. Run `tools/masks.py png loading` and look at `art/loading/screen.png`. If the game has no loading screen, or a packed one, leave `place` empty and note it.
3. Run `make release`. Read all of its output.
4. Start it in the emulator. The empty game shows nothing new after the start-up, so read memory: the program counter stays in the loop at the end of `_main` in the link map, and Layer 2 has the loading screen.

**Finished:** `make release` gives `build/release/GAMENAME.nex` with no warning. The PNG of the loading screen is the right picture. In the emulator, the program goes past its start-up and Layer 2 has the loading screen. `PROGRESS.md` is there.

## 2. Map the original

Read [references/mapping.md](references/mapping.md). Find and decode every picture, map, text, table, tune, sound and speech sample. Learn from the code how the game behaves. Write `docs/map.md`, `tools/map/map.json`, and `tools/map/check.py`.

**Finished:** the check decodes every item and has no error. It names every byte of the original file that is in no item, and `docs/map.md` says for each such range what it is or that it is unknown. You have looked at every decoded picture. `docs/map.md` has the rules of the game with enough detail to write the game from it alone.

## 3. The engine

Read [references/game.md](references/game.md) and `SPOOGE/docs/game-code.md`. Build the engine from the map, in C, assembly or both. It plays the player's file from the title to the end, with the original's pictures as they are, in black and white or in the original's colours. No masks yet.

**Finished:** the player can go from the title through every level, screen and ending, and back to the title, with the original's controls, scores and timing. A comparison with the original, as `game.md` describes, finds no difference that you cannot explain.

## 4. The graphics

Read [references/pictures.md](references/pictures.md). Give every picture its colours: sprites, fonts, panels, backgrounds, title and loading screen.

**Finished:** every picture that the player sees has a mask or is wholly your own. `tools/masks.py check` passes. No picture in `tools/masks.py list` is plain without a reason in `PROGRESS.md`. You have looked at each group on one sheet beside the original.

## 5. The sprites

Read the first half of [references/screen.md](references/screen.md). Put everything that moves on hardware sprites.

**Finished:** in the busiest scene that the game can have, every thing is there, in the right order, cut at the right edges, and with its own pattern. The check reads this from sprite memory.

## 6. The frame rate

Read the second half of [references/screen.md](references/screen.md). First measure, then change what the measurement shows.

**Finished:** the busiest scene shows a new picture on every frame on average, or `PROGRESS.md` says why the game cannot. The rules run at the original's speed at 50 Hz and at 60 Hz.

## 7. Memory

`SPOOGE/docs/memory.md` has the page plan. Plan pages before you write part 3, and check the plan here.

- **One table of pages** in one header of the game, with everything that uses a page above 23: code banks, the memory of a .z80, regions, groups, buffers, tables.
- **Code stays in RAM.** The NEX loads every bank at the start, and nothing writes over one.
- **All 2 MB are there to be used.** Pages 96 to 223 keep things in RAM that would otherwise load again. The game then needs a 2 MB Next: add `--nex-2mb` as the doc says, and tell the user. A game that fits in 1 MB stays there.
- **What only one scene needs stays on the card**, in the NEX after the program, and loads when the scene starts. `SPOOGE/docs/own-data.md` shows how.
- **Give two things the same pages only when they are never needed together.** If a common thing loads again on each change of scene because something wrote over it, give it pages of its own.
- `lib/gitinit2gameshit/tools/sp.py size` shows how full each bank is, and `sp.py audit` finds a call between banks that cannot work. `make` does not compare the pages of your code with those in `gfx/pictures.json`: compare them yourself.

**Finished:** no two things that are in use together share a page. `sp.py audit` finds nothing. No load happens during play, and none happens twice for the same scene.

## 8. The sound

Read [references/sound.md](references/sound.md).

**Finished:** every tune, effect and speech sample of the original plays at its own time, speed and pitch, from the data in the player's file. Sound does not slow the picture.

## 9. Test and finish

Follow [references/testing.md](references/testing.md#finish).

**Finished:** its last list is true. Then give the user a short report: what the game is, how to run it, what you checked, what you could not check, and what is left for them to decide.
