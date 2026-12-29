# Pictures

The original's pictures have one bit for each pixel. You draw a version with up to 256 colours, and SPO/OGE stores the difference between the two, the mask. The NEX has only the mask. On the Next, the program reads the original bytes from the player's own file and puts the mask over them.

To replace the original's pictures completely, with no mask, see [own-data.md](own-data.md#replace-all-the-graphics).

This page takes one picture through all the steps. Every field of `gfx/pictures.json`, every command of `tools/masks.py` and the form of the files are in [gfx/README.md](../template/gfx/README.md), which is also in your game.

## 1. Find the picture

You need the address of the picture in the original's memory, its width in bytes and its height. A disassembly gives them, or an emulator or tool that shows memory as graphics.

You also need to know where that memory is in the file. In the invented tape of [loading-screen.md](loading-screen.md#in-a-tap), the code is the block `7086:16384`, and it loads at 0x8000. In a DSK, a block has a piece for each part between two track headers, as the loading screen has. In a .z80 at 48K, the offset is the address less 0x4000, and one piece can have all of the memory ([game-cfg.md](game-cfg.md#a-z80-snapshot)).

## 2. Describe it

This `gfx/pictures.json` has one picture, 16 by 16 pixels at 0x9000, and a map of 512 bytes at 0xB000:

```json
{
 "regions": [
  {"name": "main", "page": 48, "first": "0x8000",
   "pieces": [{"file": 1, "offset": 7086, "length": 16384}]}
 ],
 "groups": [
  {"name": "main", "region": "main", "page": 50, "pages": 1, "pictures": ["player"]}
 ],
 "sets": [
  {"name": "common", "first": 0, "count": 128}
 ],
 "pictures": [
  {"id": "player/car", "region": "main", "address": "0x9000", "kind": "bitmap",
   "width_bytes": 2, "height": 16, "sets": ["common"]}
 ],
 "data": [
  {"id": "map", "region": "main", "address": "0xB000", "length": 512}
 ]
}
```

- The region is the block of memory. Its 16384 bytes fill two 8K pages, 48 and 49.
- The group has the pictures that load together, and page 50 is where they go when they are finished. One page holds 8192 pixels.
- The set gives the picture palette indexes 0 to 127. The other indexes stay free for the pictures of other sets.
- `data` gives the map a name in C.

[memory.md](memory.md) has the pages that you can use.

`tools/masks.py list` shows what the tables say:

```
player/car  16x16  plain
loading/screen  256x192  plain
```

## 3. Get a PNG

```
tools/masks.py png player
```

This writes `art/player/car.png`, the original in black and white. If it looks like noise or is moved to one side, correct the address or the width, and run it again with `--force`.

## 4. Draw

Draw in the PNG with an editor that keeps palette PNGs.

- Keep the size, and keep it an 8-bit palette PNG. An editor that sorts the palette or removes unused colours changes the indexes.
- Use the indexes of the picture's sets only, here 0 to 127. The black and white start uses index 255, so draw over all of it.
- Index 227 is transparent, in every picture.

You can change every pixel. The shape does not have to be the original's.

## 5. Make the palette and the mask

```
tools/masks.py palette common art/player/car.png
tools/masks.py make player
tools/masks.py check
```

`palette` writes `gfx/palettes/common.nxp` from the colours of the PNG. All pictures of a set share its colours, so do this once for a set, and again when you change its colours. `make` writes `gfx/masks/player/car.msk`. `check` compares each PNG with its mask.

The masks and the palettes go in git. The PNGs do not, because they have the shapes of the original. When you lose one, `tools/masks.py png` makes it again from the mask and the original file.

## 6. Build

```
make
```

The masks and the palettes are now in the NEX. To see the picture, the game loads its group and draws it ([game-code.md](game-code.md#load-and-draw)).

You do not need a mask to begin. Without one, the game gets the picture in black and white, so you can write the code first and draw later.

## Limits

`make` stops with a message when the tables break one of these:

- The original's bytes of one picture are inside two 8K pages of its region, one after the other, and start in the first 64K of it.
- A picture of more than 8192 pixels is 32 bytes wide.
- The pictures of a group fit in its pages. No picture crosses the end of a page, except one of more than 8192 pixels.
- A group's pages are not those of its own region.
- Each first part of an id, such as `player`, is in one group, and its pictures are in that group's region.
- The name `loading` is taken, for a group and for a set.

`make` does not compare the pages of two groups or two regions, because they can replace each other. It also does not compare them with the banks of your code. That is for you to check.
