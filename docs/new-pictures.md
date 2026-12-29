# New pictures

SPO/OGE has two ways to give an old game new pictures.

| | A mask | A replacement |
|---|---|---|
| Your picture | is painted over the original's, and keeps its shapes | is new, and can show anything |
| In git and in the NEX | the difference between the two pictures | the whole picture |
| Needs the original's picture | yes, on your computer and on the Next | no, it is never read |
| Tool | `tools/masks.py` | a small program of your own, on this page |

[Pictures](pictures.md) is about masks. This page is about replacements.

Use a replacement when the new picture must not have the original's shapes, or when a mask would show too much. A mask is your picture XOR the original's, and a set pixel of the original is 0xFF. When your colours are all below 128, the top bit of the mask is the original's picture. For line art that says little. For a digitised photo, it is the photo.

The rest of the game still comes from the player's file: the fonts, the texts, the tables and the tunes.

This page has two sets of colours, `title` and `scenes`, and three pictures: a title and two scenes.

## 1. Find the places

For each picture of the original, write in your map when it shows, for how long, its size, what the game prints on it, and what ends it. That is all that a replacement needs.

## 2. Draw

Draw one picture for each place, with any editor or with a program. Save it in `art/new/` as an 8-bit palette PNG of 256x192. Each colour has 3 bits for red, green and blue. Do not use index 227, which is transparent. Leave a quiet area where the game prints.

`.gitignore` hides the PNGs in `art/`, because a picture made with a mask has the original's shapes. Yours have none, so let them in with a line at its end:

```
!/art/new/*.png
```

## 3. Make the palettes

A palette file belongs to a set in `gfx/pictures.json`, also when no picture there uses the set. When you replace every picture, the file has sets and nothing else:

```json
{
 "regions": [],
 "groups": [],
 "sets": [
  {"name": "title", "first": 0, "count": 256},
  {"name": "scenes", "first": 0, "count": 256}
 ],
 "pictures": [],
 "data": []
}
```

Take the colours of each set from a picture:

```
tools/masks.py palette title art/new/title.png
tools/masks.py palette scenes art/new/scene1.png
```

Pictures that share a set must have the same palette, with the colours in the same order.

## 4. Pack them into the NEX

This program cuts each picture into the six 8K pages of Layer 2 and packs each page with zx7. It ends the file with a table of their places, as [Data of your own](own-data.md#more-than-one-item) describes. It needs Pillow.

`tools/pack_new.py`:

```python
#!/usr/bin/env python3
"""usage: tools/pack_new.py OUT WORK [zx7 command ...]

OUT ends with a table. Its entry for each page has 6 bytes: the place of the
page, as an offset from the end of OUT (4 bytes, negative), and its packed
length (2 bytes). WORK is a folder for the pages, which zx7 packs."""
import os
import struct
import subprocess
import sys

from PIL import Image

NAMES = ['title', 'scene1', 'scene2']   # in the order of the numbers in src/scene.h
PAGE, LONGEST = 8192, 4096

out, work, zx7 = sys.argv[1], sys.argv[2], sys.argv[3:]
os.makedirs(work, exist_ok=True)
files = []
for name in NAMES:
    im = Image.open(f'art/new/{name}.png')
    if im.mode != 'P' or im.size != (256, 192):
        sys.exit(f'{name}.png is not an 8-bit palette PNG of 256x192')
    data = im.tobytes()
    for page in range(6):
        files.append(f'{name}_{page}')
        with open(f'{work}/{files[-1]}', 'wb') as f:
            f.write(data[page * PAGE:(page + 1) * PAGE])
loop = f'for f in {" ".join(files)}; do z88dk-zx7 -f $f $f.zx7 > /dev/null; done'
subprocess.run([*zx7, 'sh', '-ec', loop], cwd=work, check=True)
packed = [open(f'{work}/{f}.zx7', 'rb').read() for f in files]
if max(map(len, packed)) > LONGEST:
    sys.exit(f'a packed page is longer than {LONGEST} bytes')
at = -sum(map(len, packed)) - 6 * len(packed)
with open(out, 'wb') as f:
    f.write(b''.join(packed))
    for p in packed:
        f.write(struct.pack('<iH', at, len(p)))
        at += len(p)
```

When a page is longer than 4096 bytes, make `LONGEST` larger here and in `src/scene.c`.

In the `Makefile`, add a rule for the file. Then add the file to the rule that links, as in [Add it to the NEX](own-data.md#add-it-to-the-nex):

```make
$(TMP_DIR)/new.bin: $(wildcard art/new/*.png) tools/pack_new.py | dirs
	$(SAY) "  PACK  $@"
	$(Q)python3 tools/pack_new.py $@ $(TMP_DIR)/new $(call Z88DK_RUN,$(abspath $(TMP_DIR)/new))

$(SPOOGE_LINKED): $(TMP_DIR)/main.o $(SP_BANK_OBJS) $(TMP_DIR)/new.bin
	$(SAY) "  LINK  $@"
	$(Q)rm -f $(TMP_DIR)/$(NAME)_*.bin
	$(Q)$(call Z88DK_RUN,$(abspath $(TMP_DIR))) zcc $(CFLAGS) -m main.o $(notdir $(SP_BANK_OBJS)) \
		-o$(NAME) -create-app -subtype=nex -Cz"--clean --fullsize --main-fence 0xC000"
	$(Q)mv $(TMP_DIR)/$(NAME).nex $@
	$(Q)cat $(TMP_DIR)/new.bin >> $@
```

`.nexload` does not load this part of the NEX, so the pictures take no RAM.

## 5. Show one

```
python3 lib/gitinit2gameshit/tools/sp.py lib add sp_nex_data_seek main
python3 lib/gitinit2gameshit/tools/sp.py lib add sp_nex_data_read main
python3 lib/gitinit2gameshit/tools/sp.py lib add sp_l2_256_zx7_load_page main
python3 lib/gitinit2gameshit/tools/sp.py lib remove sp_l2_show boot
python3 lib/gitinit2gameshit/tools/sp.py lib remove sp_l2_hide boot
python3 lib/gitinit2gameshit/tools/sp.py lib add sp_l2_show main
python3 lib/gitinit2gameshit/tools/sp.py lib add sp_l2_hide main
```

`sp_l2_show` and `sp_l2_hide` are in page `boot` in a new game. In main memory, the start-up and your game can both call them.

`src/scene.h`:

```c
#ifndef SCENE_H
#define SCENE_H

#include <stdint.h>

#define SCENE_TITLE 0
#define SCENE_1 1
#define SCENE_2 2
#define SCENES 3

/* Shows a picture on Layer 2, 256x192. Returns SPO_OK or SPO_PROGRAM. */
uint8_t scene_show(uint8_t n);

#endif
```

`src/scene.c`:

```c
#include <stdint.h>
#include <arch/zxn.h>

#include "file/file.h"
#include "layer2/layer2.h"
#include "spooge.h"
#include "scene.h"

#define PAGES 6                 /* 8K pages in one picture */
#define LONGEST 4096            /* the longest packed page: tools/pack_new.py checks it */

typedef struct {
    int32_t at;                 /* from the start of SPO/OGE's data, negative */
    uint16_t length;
} entry_t;

static entry_t table[PAGES];
static uint8_t packed[LONGEST];

uint8_t scene_show(uint8_t n)
{
    uint8_t page;

    if (sp_nex_data_seek((uint32_t)-(int32_t)((SCENES - n) * sizeof table))
        || sp_nex_data_read(table, sizeof table) != sizeof table)
        return SPO_PROGRAM;
    sp_l2_hide();
    load_palette(n == SCENE_TITLE ? SET_TITLE : SET_SCENES, RPC_SELECT_LAYER_2_PALETTE_0);
    for (page = 0; page < PAGES; ++page) {
        if (sp_nex_data_seek((uint32_t)table[page].at)
            || sp_nex_data_read(packed, table[page].length) != table[page].length)
            return SPO_PROGRAM;
        sp_l2_256_zx7_load_page(page, packed);
    }
    sp_l2_show();
    return SPO_OK;
}
```

Add the line `scene.c` to `src/main.lst`. Call `scene_show` after `boot_run`, which opens the data of the NEX.

## 6. Check that the original is not there

No file in git and no part of the NEX may have a picture of the original. Look for its bytes in each file that git takes and in the release: as they are, inverted, and as the top bits of pixels, which is where a mask shows them.
