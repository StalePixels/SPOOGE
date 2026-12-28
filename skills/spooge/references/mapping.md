# Map the original

The map says where each thing is in the original file, how to decode it, and how the game uses it. Every later part reads the map and not the original's code, so work here saves work everywhere.

ChaseHQ's `docs/dsk-map.md` and `tools/dskmap/` are the model.

## From the file to memory

1. List the parts of the file. `SPOOGE/docs/loading-screen.md` explains TAP blocks and DSK tracks. In a TAP, the header block before each data block has its type, name, length and load address. For a TZX, or a tape with a loader of its own, read [TZX files and protected tapes](#tzx-files-and-protected-tapes).
2. Read the loader, from the BASIC program on. It says what goes to which address and bank, in what order, and where the program starts.
3. Follow what the start-up does to memory: moves, XOR keys, unpacking, tables that it builds. A protection is a decoder that you only have to understand.
4. Write a small Python module that gives memory as the running game has it, and keeps the file offset of every byte, with its key when the byte is changed in place. A byte that the game unpacks or makes has no offset. All later tools read through it.

In a disk image, sector numbers and sizes can differ from track to track, and a file is in pieces. Find sectors by the ids in the track headers.

Use a Z80 disassembler. z88dk's image has one:

```
docker run --rm -v "$PWD:/w" -w /w z88dk/z88dk:latest z88dk-dis -mz80 -o 0x8000 build/map/block.bin
```

It shows 00 for a byte at address 0xFFFF, whatever is there. Read that byte from the file.

Extracted blocks and listings are parts of the original. Keep them in `build/` or `original/`, which git ignores.

If the game is in BASIC, list the program with its line numbers. The rules are in its lines, and the texts are in its strings and DATA.

## TZX files and protected tapes

SPO/OGE reads bytes at a place in a file. It does not load a tape. So the container, the speed of the bits and the tones of a protection do not matter to it, and a TZX works as the original as it is. Never convert it: the player's file and the server's file are the TZX, and the size, the CRC32 and every place must be those of that file.

### List the blocks

`scripts/tzx.py` in the folder of this skill lists the blocks of a TZX, with the data of each one as `offset:length` in the file:

```
python3 SKILL_FOLDER/scripts/tzx.py "GAME.tzx"
```

It takes the layouts from the [TZX specification](https://worldofspectrum.net/TZXformat.html). It stops at a block that is unknown or cut off, and says where. The data is in blocks 10, 11 and 14. Block 19 has data too, and its bytes are those of the game when each symbol is one bit. Blocks 15 and 18 are recordings of the signal, with no bytes of the game that you can point at. If the game is only in those, you need another copy of the tape: tell the user.

A place from the script has the whole block. When the block starts with a flag byte, the game's data starts 1 later. When it ends with a checksum, the data ends 1 earlier. The XOR of the flag, the data and the checksum is 0 in a standard block.

### Is it protected?

Speedlock shows itself by the text `Protected by SPEEDLOCK` in a BASIC loader, by group names such as `Speedlock 1 Block 1`, and by loops of tones and short pulses. After those come blocks 14 with bit lengths other than the 855 and 1710 T-states of the ROM. Other protections have other names and tones, and the same work finds their data.

**A protected block can have plain data.** Test that before you read the loader:

1. Take the longest block. Draw its first 6912 bytes as a screen, and look at it.
2. If it is no screen, try the offsets just before and after. A flag byte can be in a block of its own, in front of the long one. Then the data starts at the first byte of the long block.
3. Look for texts of the game and for long runs of zeros. Scrambled or packed data has neither.

### Where the data is in memory

The loader can put the data in one place and then move it. The last code that runs before the game often does that, and it is often at the end of the block: a load of HL, DE and BC, then LDIR and JP. HL is where the data was loaded, DE is where it goes, and the JP is the start of the game. While nothing else moves it:

```
offset in the file = start of the data in the file + (address - first address)
```

The first address is the one after the move, where the game runs. It is also `first` of the region in `gfx/pictures.json`. Check it at the start of the game: the bytes at that offset must be sensible code.

### When the data is scrambled

Later versions of Speedlock and other protections change the data. SPO/OGE still reads it as it is in the file, and the game undoes it after the read, with code of its own. Find the method in the loader: the key, how the key changes, and the order of the bytes. Write it in Python first. Then load the original in an emulator of its own machine, stop it when the load is complete, and compare its memory with your result.

- **Each byte changed in its place, such as an XOR:** a picture stays in `gfx/pictures.json`. `tools/masks.py` makes its mask from the bytes in the file, so it needs no code. With no mask it looks scrambled, and so does the loading screen. Other data needs the game's step. `SPOOGE/docs/game-code.md`, "Data that is not ready to use", has the rules, and what `pictures_again` then needs.
- **Bytes packed or put in another order:** the table cannot describe the picture. The mask is then made from the bytes after the game's own step: see "When the table cannot describe a picture" in [pictures.md](pictures.md). Leave `place` empty for such a loading screen, and let the game show it.

### An example

`Batman (The Hit Squad).tzx`, 49828 bytes, has Speedlock 1. It has two BASIC programs in standard blocks, then two Speedlock groups. The long block 14 is `2163:47664`, with its flag byte in the block before, at 2151, and a checksum as its last byte. The data is plain.

| What | Place | In memory |
|---|---|---|
| the loading screen | `2163:6912` | the screen, 0x4000 |
| the game | `9075:40751` | loaded to 0x60D1, then moved to 0x5B00 |

The code that moves it is the end of the block, and it jumps to 0x6580. So the offset in the file is 9075 + (address - 0x5B00), and the first byte that runs is at 11763. The region has `"first": "0x5B00"` and the piece `{"file": 1, "offset": 9075, "length": 40751}`.

This file is on the server `cdn.nextbestnetwork.com`, port 48128, in the folder `/pub/sinclair/games/b/Batman(TheHitSquad).tzx.zip_CONTENTS`.

## Snapshots

A `.z80` is the memory of the machine at one moment. Prefer a tape or a disk of the same game when there is one: ask the user once. With only the snapshot, all nine parts still work.

SPO/OGE unpacks it at start-up. `SPOOGE/docs/game-cfg.md`, "A .z80 snapshot", has the rules. For your own tools, `tools/originals.py` of the project gives the same bytes: `unpack(data)`. What is different from a tape:

- **Places are addresses.** At 48K, offset = address - 0x4000. At 128K, bank `n` starts at `n` * 16384. A region with all of a 48K memory has `"first": "0x4000"` and the piece `{"file": 1, "offset": 0, "length": 49152}`. Take smaller regions for what loads together.
- **There is no loader to read.** Steps 1 to 3 of "From the file to memory" are done: moves, keys and unpacking have run. Data that the game unpacks for each level is still packed, except for the level of that moment.
- **There is no start address.** Find the main loop from the interrupt routine, the keyboard reads or the writes to the screen. PC and SP in the header (bytes 6 and 8 of version 1, PC at 32 of the others) say where the machine was, which helps you to read. The new game does not use them.
- **There is no loading screen.** The screen of the moment is at `0:6912` at 48K. Look at it. Use it for `place` only when it is a picture worth showing, such as the title, and otherwise leave `place` empty.
- **The memory is from the middle of a run.** Scores, lives, positions, random seeds, tables, buffers and code that changes itself are as they were at that moment. Sprites can have a background under them, and a map can have things missing that the player took. Never take a start value from the dump. Read it in the game's own start-up code, which sets it, and compare what the code writes with what is there.
- **What the game wrote over is gone.** A title picture or a start-up routine can be missing. Tell the user what you cannot find.

In `docs/map.md`, mark each range that the game changes while it runs. `tools/map/check.py` lists what is in no item for the unpacked memory, not for the file. The pages of that memory are in your table of pages. They are free again after the last read, as `SPOOGE/docs/memory.md` says.

## Find the things

Start from the code that uses a thing, not from bytes that look like one. A plotter names its picture's address, width, height and format. A table that is followed to its end gives every item in it and no others.

- **Pictures:** find the writes to screen memory or to a back buffer, then the routine, then its callers, then the tables that they read.
- **Texts:** look for the print routine, and for how a string ends: bit 7 of the last character, a 0, or a length.
- **Maps:** find what the scroll or room routine reads. Write the format of its codes.
- **Sound:** the ports 0xFE and, on a 128K, 0xFFFD and 0xBFFD lead to the players.
- **Rules:** start at the main loop and name each call.

When no pointer leads to some data, decode it by its look, and write in the map that no code uses it. Such data is not in the new game.

## Formats that you will meet

| What | How to tell, and what to do |
|---|---|
| Plain pictures | one bit for each pixel. The plotter copies, ORs or XORs. `bitmap` in `gfx/pictures.json` |
| AND mask before each pixel byte | two bytes for every 8 pixels. `"masked": true` |
| Mask in another order | the mask after the pixels, in a block of its own, or rows that go left and right in turn. The table cannot describe it: see "When the table cannot describe a picture" in [pictures.md](pictures.md) |
| Bottom row first | the plotter works upwards. `"rows": "bottom-up"` |
| Rows in screen order | `"kind": "screen"` |
| Set bits are dark | ink is black on bright paper. `"ink": "black"` |
| Attributes | colours for cells of 8x8 pixels, in a block of their own or beside each picture. They are not in the mask. Map them, because they tell what colour the original gives a thing |
| Copies moved by some pixels | the original stores a sprite again at 2, 4 or 6 pixels to the right. A hardware sprite goes to any pixel, so only the first copy needs a picture |
| Copies in smaller sizes | one picture for each distance. Keep them all |
| Bytes changed in place | XOR with a key, for example. Pictures with a mask need no code for it. For other data, the game undoes it after the load |
| Packed data | the bytes in the file are not the bytes in memory. The game unpacks after the load |
| Pictures drawn by commands | lines, fills and characters. There is no bitmap in the file |

A wrong width shows as a slant, a wrong start as a picture that is cut and goes on at the other side, and a mask that you did not see as vertical stripes. Correct the map, not the picture.

## How the game behaves

Read the rules out of the code and write them in `docs/map.md` in your own words: formulas, limits, tables with their addresses, states, scores, random numbers, the order of work in a pass. Include:

- **Time.** What paces the main loop: the interrupt, a delay, or nothing. How many T-states a pass takes, and so how many passes there are in a second. All rates of the game are for each pass.
- **Controls:** every key and joystick, and how the game reads them.
- **Random numbers:** the formula, the seed, and each place that takes one.
- **Faults** of the original that a player can see. The new game has them too.

You can also run the original in an emulator of its own machine and watch its memory. That is a check on what you read, and it is good for the time that a pass takes.

## What you write

- `docs/map.md`: what this page asks for. Addresses, sizes, formats and formulas are facts about the game and go in git. Runs of its bytes, its texts, its pictures and listings of its code do not. Short names that a reader needs, such as those of the blocks on the tape, may.
- `tools/map/map.json`: a list of items. Each has an id, a kind, the pieces in the file as offset and length, the address when the game runs, and what its decoder needs. An id has two parts, `group/name`, as in `gfx/pictures.json`. The group is what loads together, such as `player` or `level1`. The name says what the thing is in the game. Code is an item too, one for each routine or block, and so are tape headers and the bytes around each block.

  ```json
  {"id": "player/walk1", "kind": "bitmap", "pieces": [{"file": 1, "offset": 7142, "length": 64}],
   "address": "0x8073", "width_bytes": 2, "height": 16, "masked": true, "rows": "bottom-up", "used_by": "plot, from the table at 0x8067"}
  ```

  A piece with bytes that are changed in place also has its key, such as `"xor": "0x5A"`.
- `tools/map/check.py`: decodes every item through the map and writes PNGs, sounds and texts to `build/map/`. It stops when an item is outside the file, when a pointer in a table leads to something that is not an item, or when a stream does not end where the next item starts. It then lists the ranges of the file that are in no item.
- `gfx/pictures.json`, from the map. For more than a few pictures, write a small program that makes it from `map.json`, as ChaseHQ's `tools/dskmap/tables.py` does. It must stop when the map and a region disagree about where an item's bytes are.

In `gfx/pictures.json`, `first` of a region is the address when the game runs, so that pointers in the data stay right. Choose the pages with `SPOOGE/docs/memory.md`.

When the tables are there, `tools/masks.py png` makes every picture from them. Those PNGs must show the same shapes as the ones from `check.py`. The two programs read the file by different paths, so an error in one shows.
