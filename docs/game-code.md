# In the game

`src/main.c` is where your game starts. `new` writes this `main`:

```c
int main(void)
{
    intrinsic_di();
    ZXN_NEXTREG(REG_TURBO_MODE, 0x03);      /* 28 MHz */
    sp_far8(boot_run, SPO_PAGE_BOOT);
    for (;;)
        ;
}
```

Put your code after `boot_run`. At that point:

- Every original file is open, and has the size and the CRC32 of `game.cfg`.
- Layer 2 is in 256x192 mode, at 16K bank 9, and shows the loading screen. With no loading screen, it is off.
- The ULA screen and the tilemap are off.
- Interrupts are off. They stay off until you turn them on.

A small game can be all in `main.c`. A larger one goes in banks, because main memory is small. For everything that is not about the original's files, use the framework: Layer 2, sprites, the tilemap, keys, sound and more, each with a page in its [docs folder](https://github.com/StalePixels/gitinit2gameshit/tree/main/docs). Your game has the same pages in `lib/gitinit2gameshit/docs/`.

## The calls

`src/disk/disk.h` describes each of these in full. `#include "spooge.h"` brings it in.

| Call | What it does |
|---|---|
| `load_group(GROUP_MAIN)` | reads the group's region from the original file, then makes its pictures |
| `load_palette(SET_COMMON, select)` | writes the colours of a set to a hardware palette. The other indexes stay as they are |
| `pic_get(PIC_PLAYER_CAR, &pic)` | tells where a finished picture is, and its size |
| `sp_far8_ptr(pictures_again, group, SPO_PAGE_DISK)` | makes the pictures of a group again from the region in RAM |
| `sp_far8_ptr(orig_read, &request, SPO_PAGE_DISK)` | reads any bytes of an original file to any page. For a .z80, copies them from its unpacked memory |

The names come from `gfx/pictures.json`. `player/car` is `PIC_PLAYER_CAR`, for example. `make` writes them in `src/disk/pics.h`.

All of these can be called from main memory and from a 16K bank. All but `pic_get` read the SD card, or the pages of a .z80. While one of them runs, an interrupt handler must keep to the rules in `disk.h`.

## Load and draw

This example uses the tables of [pictures.md](pictures.md#2-describe-it). It has its game code in a bank of its own, and what must be in main memory in `main.c`. First make the bank and add the library functions:

```
python3 lib/gitinit2gameshit/tools/sp.py bank add play 16
python3 lib/gitinit2gameshit/tools/sp.py lib add sp_far16 main
python3 lib/gitinit2gameshit/tools/sp.py lib add sp_l2_256_blit16_masked main
```

Add the line `play.c` to `src/play/play.lst`.

`src/play/play.h`:

```c
#ifndef PLAY_H
#define PLAY_H

#include <stdint.h>
#include "spooge.h"

#define PLAY_BANK 16
#define PAGE_COPY 52            /* 8K of the original file */

/* Bank play: sp_far16(play_run, SP_BANK16(PLAY_BANK)). */
void *play_run(void);

/* Main memory. */
extern orig_read_t first_8k;
void picture_draw(uint16_t n, uint8_t x, uint8_t y);

#endif
```

`src/main.c`:

```c
#include <stdint.h>
#include <arch/zxn.h>
#include <intrinsic.h>

#include "mem/mem.h"
#include "layer2/layer2.h"
#include "spooge.h"
#include "play/play.h"

/* File 0, from offset 0, 8192 bytes, to the start of page PAGE_COPY. */
orig_read_t first_8k = { 0, 0, 8192, PAGE_COPY, 0 };

/* Draws a picture of 16 x 16 pixels. */
void picture_draw(uint16_t n, uint8_t x, uint8_t y)
{
    pic_t pic;
    uint8_t old = sp_mmu_slot_get(7);

    pic_get(n, &pic);
    sp_mmu_slot_map(7, pic.page);
    sp_l2_256_blit16_masked(x, y, SP_PTR(0xE000) + pic.off, PIC_TRANSPARENT);
    sp_mmu_slot_map(7, old);
}

int main(void)
{
    intrinsic_di();
    ZXN_NEXTREG(REG_TURBO_MODE, 0x03);      /* 28 MHz */
    sp_far8(boot_run, SPO_PAGE_BOOT);
    sp_far16(play_run, SP_BANK16(PLAY_BANK));
    for (;;)
        ;
}
```

`src/play/play.c`:

```c
#include <stdint.h>
#include <arch/zxn.h>

#include "mem/mem.h"
#include "play.h"

void *play_run(void)
{
    uint8_t x;

    if (load_group(GROUP_MAIN) != SPO_OK)
        return 0;
    load_palette(SET_COMMON, RPC_SELECT_LAYER_2_PALETTE_0);

    x = sp_peek(DAT_MAP, DATA_MAIN);        /* the first byte of the map */
    picture_draw(PIC_PLAYER_CAR, x & 127, 80);

    sp_far8_ptr(orig_read, &first_8k, SPO_PAGE_DISK);
    return 0;
}
```

The picture is on the loading screen when you run this. The loading screen now has the colours of `common` at indexes 0 to 127, so parts of it change colour. A game clears Layer 2 first.

What to take from it:

- A finished picture has one byte for each pixel, `pic.w` bytes to a row, with no gaps. `pic.page` and `pic.off` are its place. The blit here is for 16x16 only. Other sizes need another function of the framework, or a loop of your own.
- `picture_draw` is in main memory because it changes MMU7, and a 16K bank is itself in MMU6 and MMU7.
- Files are numbered from 0 in C and from 1 in `game.cfg` and `gfx/pictures.json`.
- The request for `orig_read` must be in main memory, not in a bank. So `first_8k` is in `main.c`. The data can be longer than 8K, and then runs on into the next pages.
- A result other than `SPO_OK` means that the card failed after the start-up. The results are in `src/spooge.h`.

`python3 lib/gitinit2gameshit/tools/sp.py audit` finds a call that goes from one bank to another by mistake. The linker does not.

## When the game changes its pictures

The pages of a group are yours after the load, and you can draw in them. To get the pictures back, call `pictures_again`. It takes the region that is still in RAM and does not read the original file:

```c
    sp_far8_ptr(pictures_again, (void *)GROUP_MAIN, SPO_PAGE_DISK);
```

If something else is in the region by then, call `load_group`.

## Data that is not ready to use

SPO/OGE reads the original's bytes and leaves them as they are. Only a .z80 is unpacked first, to the memory that the original had. The game handles what was read. Anything that only one game needs is code of that game, and runs after the read. Unpacking is such a thing, and so is undoing a disk's own scrambling.

For example, a disk can have its map with each byte XORed with 0x5A. This function in `main.c` loads the group and then puts the map right:

```c
#define MAP_KEY 0x5A

uint8_t map_load(void)
{
    uint8_t r = load_group(GROUP_MAIN);
    uint8_t old, *p;
    uint16_t n;

    if (r != SPO_OK)
        return r;
    old = sp_mmu_slot_get(7);
    sp_mmu_slot_map(7, DAT_PAGE(DATA_MAIN, DAT_MAP));
    p = SP_PTR(0xE000) + DAT_OFS(DAT_MAP);
    for (n = LEN_MAP; n; --n)
        *p++ ^= MAP_KEY;
    sp_mmu_slot_map(7, old);
    return SPO_OK;
}
```

The loop is right because this map is inside one page. An item can run on into the next one, and the code must then map that page too.

Pictures behave differently from other data:

- A scrambled picture works with no code when it has a mask, because `tools/masks.py` makes the mask from the bytes in the file. Without a mask it looks scrambled, on the Next and in the PNG.
- `pictures_again` needs the region as `load_group` left it. If you put a picture's bytes right in the region, scramble them again before the call, or use `load_group`.
- A packed picture cannot be in `gfx/pictures.json`. Read it with `orig_read`, or as `data`, and unpack it yourself. If you want your own version of it, store the whole picture as [data of your own](own-data.md).
