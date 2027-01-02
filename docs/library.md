# The library

SPO/OGE has functions that many games need and some do not. `new` does not put them in a game. Add the ones that you want, in the folder of the game:

```
path/to/SPOOGE/spooge.py lib list
path/to/SPOOGE/spooge.py lib add orig8 orig_copy
```

`lib add` copies the files of each function to `src/`, and adds them to the file lists of the game. It also adds what the function calls, from this library and from the framework. There is no bank to choose, because all of them must be in main memory. The part of `own_load` that reads the card goes in page `disk`.

The copies are yours to change. `lib add` never writes over a file that is there, and when it stops with an error it changes nothing.

For functions that do not need an original, such as sprites and Layer 2, use the framework's [`sp.py lib add`](https://github.com/StalePixels/gitinit2gameshit/blob/main/docs/tools.md#sppy-lib-add).

| Add | You get | Header |
|---|---|---|
| `orig_memory` | `orig_memory` | `orig/orig.h` |
| `orig8`, `orig16`, `orig_copy`, `orig_window` | the function, and `orig_memory` | `orig/orig.h` |
| `own_load` | `own_load` | `own/own.h` |
| `files_on` | `files_on`, `files_off` | `files/files.h` |
| `spend_frame` | `SPEND`, `spend_start`, `spend_tick`, `spend_frame`, `spend_sync` | `spend/spend.h` |

## The original's memory

Your map has addresses of the original. These functions read its bytes by those addresses, after `load_group` or the start-up has put them in RAM.

```c
#include "orig/orig.h"

load_group(GROUP_MAIN);
orig_memory(DATA_MAIN, 0x8000);     /* "first" of the region in gfx/pictures.json */
lives = orig8(0x9C40);
table = orig16(0x9C42);
orig_copy(row, 0xA000, 32);
```

`orig_memory` says which page has the first address. Call it again when you want another block. For a .z80 of a 48K machine, use its `page` in `game.cfg` and 0x4000. For bank `n` of a 128K machine, use `page + 2 * n` and the address where the original maps that bank.

- The address must be in the block. Nothing checks it.
- `orig8`, `orig16` and `orig_copy` map MMU7 and put it back, so code in a bank can call them. `orig_copy` writes below 0xE000 only.

Each call of `orig8` changes the MMU twice. For a loop over a large table, leave the pages mapped and use a pointer:

```c
orig_window(2, 0x8000, 2);          /* MMU2 and MMU3 have 0x8000 to 0xBFFF */
for (n = 0; n != 200; ++n)
    total += *ORIG(0x9C40 + n);
```

`orig_window` does not put the slots back. There is one window at a time, because `ORIG` uses the last one. Do not give it slot 6, or a slot with code, the stack or data of your program. Before a file call, put MMU2 and MMU3 back, or use `files_on`.

## Data of your own

Put files in `gfx/own/`, and `make` adds them to the NEX after the program. They stay on the card until the game reads one.

```c
#include "own/own.h"

if (own_load(OWN_TITLE, 60) != SPO_OK)      /* gfx/own/title.bin, to pages 60 and up */
    ...
```

`src/disk/own.h` has a number for each file, and its length: `OWN_TITLE` and `OWN_LEN_TITLE`. `-` and other signs in a name become `_`. Two files must not get the same name in C, and 255 files is the limit.

`own_load` reads the whole file to the start of a page and on into the next pages. The rules for `load_group` in `src/disk/disk.h` are also the rules here. It returns `SPO_OK` or `SPO_PROGRAM`.

Nothing of the original may be in these files. `tools/leaks.py` looks for it.

A game from an earlier SPO/OGE needs the new `spooge.mk` and `tools/pack.py` from `template/` first, and `/src/disk/own.h` in its `.gitignore`. `lib add` says so. [Data of your own](own-data.md) has another way, for data that you read in parts.

## File calls without the ROM

After the start-up, a game can map its own pages in MMU0 to MMU3, where the ROM and the system variables of NextZXOS are. A file call then fails or stops the machine. Put the call between these two:

```c
#include "files/files.h"

files_on();
r = load_group(GROUP_LEVEL2);
files_off();
```

`files_on` turns interrupts off, then maps the ROM in MMU0 and MMU1, and pages 10 and 11 in MMU2 and MMU3. `files_off` puts your four pages and your interrupts back. A pair can be inside another pair, and then only the outer one does something.

- Page 10 must still have the system variables, at 0x5B00 to 0x5FFF. A game that writes over them can make no file call again.
- The music stops during the load, because the interrupts are off.
- Neither the stack nor the code that calls these can be in MMU0 to MMU3.

## The time of the original

Many games have no clock. Their speed is how long their code takes. `SPEND` adds up that time in the rules, in T-states of the original, and `spend_frame` lets it go by in frames of this display.

```c
#include "spend/spend.h"

static void frame(void) { spend_tick(); }   /* the frame interrupt */

spend_start(SPEND_48K);                     /* or SPEND_128K */
for (;;) {
    rules_pass();                           /* with SPEND(1200); where the original worked */
    while (spend_frame())
        picture();
}
```

- `spend_frame` returns 1 for each frame of the original's time, at the start of that frame. It returns 0 when less than a frame is left. The rest counts for the next pass.
- When a picture takes too long, `spend_frame` leaves the next one out. The game keeps its speed.
- The speed is the same at 50 and 60 Hz. `spend_length` has the T-states in a frame of this display.
- Interrupts must be on, with `spend_tick` in the handler. Without it, `spend_frame` never returns.
- Call `spend_sync` after work that is not in `SPEND`, such as a load. If not, the game leaves out pictures to catch up. The count of late frames is right up to 127.
- Give `SPEND` the time of a whole routine, not of each instruction.

## Tools for the original

These are in `tools/` of every new game. They read the original from `original/`, by the names in `game.cfg`.

### tools/dis.py

Lists the original's code. It follows the code from where it starts, so data does not show up as instructions.

```
python3 tools/dis.py --block 9075:40751:0x5B00 6580
```

`--block` is a place in the file, a length, and the address when the game runs. Repeat it for each block. After it come the entry points, in hexadecimal. A .z80 needs neither: the tool knows its memory and its PC.

The listing goes to `build/map/code.lst`. It has the callers of each label, the ranges that no code reaches, and the code that uses each address. When a range that no code reaches is code, a table or a pointer leads there. Give its address as another entry point.

The listing is a part of the original, so keep it in `build/`, which git ignores.

### tools/z80.h

A 48K Spectrum in one C header, for tests on your computer. A test runs the original's own code with it, and compares the result with your rules.

```c
#include <stdio.h>
#include "z80.h"

static uint8_t port_in(uint16_t port) { (void)port; return 0xFF; }
static void port_out(uint16_t port, uint8_t v) { (void)port; (void)v; }

/* load the original to mem, then: */
sp = 0xFF00;
pc = 0x8F00;
while (pc != 0x8F20)
    step();
printf("%d T-states\n", (int)now);
```

Compile with `-Itools`. `now` has the time in T-states, so it also gives the numbers for `SPEND`. The top of the file describes the rest.

### tools/leaks.py

Looks for bytes of the original in the NEX of `build/release/`, and in each file that git would take.

```
make release
python3 tools/leaks.py
```

It finds every run of 16 bytes that is in an original file, or in the unpacked memory of a .z80. Run it before you share the game or push to git. When your own text has the same words as the original, such as the name of a maker, give them with `--allow "NAME"`. Packed data hides what is in it, so give the tool the unpacked file too.
