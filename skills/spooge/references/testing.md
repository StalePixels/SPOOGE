# Run, test and finish

## What you need to run it

A ZX Spectrum Next emulator that starts NextZXOS from an SD card image and lets a script read memory and press keys. MAME's `tbblue` driver with Lua does this. It needs its ROM set, and an SD card image of the NextZXOS distribution. The user must have both. Look for them once, and ask for their places if you do not find them.

**With no such emulator**, do not stop. Everything on your computer still works: the map check, `masks.py`, the build, `sp.py audit`, and Python checks of formulas. At the end of each part give the user the NEX, with what to do and what they must see. Go on with work that does not depend on the answer. Write in `PROGRESS.md` and in the report that this part has not run.

## Start the program like a player

Always from NextZXOS on the SD card. Loading a NEX in some other way leaves out the file system, and the program needs it for the original.

1. Make a copy of the SD image for the tests, outside the project. Never write to the only copy.
2. Close the emulator. Put the NEX and the original in one folder of the image, with a tool that writes FAT images, such as `mcopy` of mtools. It takes the start of the partition in bytes: `mcopy -i card.img@@OFFSET`.
3. Start the emulator and type `.nexload` with the name of the NEX at the NextZXOS command line, in that folder, or put that line in the image's `autoexec.bas`.

Two programs must never have the same image open.

With MAME, without a window:

```
mame tbblue -hard1 card.img -video none -sound none -seconds_to_run 60 -autoboot_script check.lua
```

Give every run a time limit, so that no emulator stays behind.

## Wait for a state, never for a time

A test gives the same result in each run. Before the script presses a key or checks something, it waits for a state of the machine: a variable, a text on the screen, or the program reading the keyboard. It looks once a frame. It never acts at a set second, because the program is ready at another moment on a busy computer.

A time is only a limit. A test that reaches it fails, and says what it waited for. The run ends with its last check, so a test made this way is also faster. When a test fails only sometimes, find out why. Do not add time, and do not run it again until it passes.

## Read memory, not pictures

Let the script read variables and write a text file, and let a Python program judge the file. Screenshots are for questions about the picture itself.

- `build/release/tmp/GAMENAME.map` has the address of every public variable. Read it by name in the script. An address changes with each build.
- MAME's `program` space of the CPU shows what is mapped at that moment. State in main memory is always there. For a bank, read when the program is in it, or read the physical RAM.
- Keep what `install_read_tap`, `install_write_tap` and `emu.add_machine_frame_notifier` return in global variables. Lua removes it otherwise, and the script goes quiet.
- Press keys through the input ports. Hold each key until the program has read it, then let it go. A tap of one frame can fall between two reads.
- To reach a late level, write the state from the script. Then the test takes seconds and starts the same each time.
- Speed is safe to measure in emulated time, whatever the speed of your computer.

What to read, by part:

| Part | Check |
|---|---|
| start-up | Layer 2 has one byte for each pixel. With a mask, those are the indexes of `art/loading/screen.png`. Without one, work out the Spectrum colour of each pixel from the 6912 bytes, and compare it with the palette entry of the index |
| loads | each region is the original's bytes, and each picture is its PNG |
| rules | state against the original, or against the formula |
| sprites | attributes, and pattern RAM against the tiles that should be there |
| colours | the hardware palettes against `gfx/palettes/` |
| frame rate | pictures and frames counted, in the worst scene |
| sound | AY registers in each frame |

After a change, run only the tests of what changed. Run all of them once, before you finish. Keep the tests in `test/`, with a README that says what each needs and checks. A test finds the emulator, the image and the original through variables of the shell, and names the one that is missing.

Test the release build. It has other code than the debug build, so a fault with time or a missing value can be in one only.

## Finish

1. Delete what the work left behind: code that is not used, old tools, and pictures that no scene shows.
2. Run `make clean`, then `make release`, and read all of the output.
3. Play the release from its title to its end, by script, on a fresh copy of the SD image with only the NEX and the original in the folder. Without the original, the start-up must say that it is missing.
4. `README.md`: what the game is, which original file it needs, controls, how to build. For a player first.
5. `AGENTS.md`: keep what `spooge.py` wrote, and add how this game works: files, banks and pages, time, picture, sound, and rules for a change. It says what is, and has no history and no test results.
6. Compare every doc with the code. Move what is still true from `PROGRESS.md` to `AGENTS.md` or `docs/map.md`, then delete `PROGRESS.md`.

Look at what git would take, with `git status --short --untracked-files=all`. Then check each file.

| In git | Never in git |
|---|---|
| source, tools, tests, docs, the map | the original files, and blocks or listings of them |
| masks and palettes | finished pictures over the original's, in `art/` |
| pictures that are wholly yours. If they are in `art/`, change `.gitignore` for that folder only | screenshots, unless the user asks for them |
| `game.cfg`, `gfx/pictures.json` | `build/` |

The work is finished when all of this is true:

- Each **Finished** line in `SKILL.md` is true, or the report says why it is not.
- `make release` gives no warning.
- No file that git would take, and no part of the NEX, has data, text or a picture of the original. `tools/leaks.py` proves it, for the NEX and for git. Give it the unpacked form of data that is packed in the NEX too.
- The user has the report, and the first commit is theirs to make.
