# Data of your own

Your game can have pictures, maps or music that are not in the original. Small data goes in a bank, with the framework's [`sp.py asset add`](https://github.com/StalePixels/gitinit2gameshit/blob/main/docs/tools.md#sppy-asset-add), and is in RAM from the start.

Data that the game needs only at times can stay on the card, inside the NEX. It goes after the program, where `.nexload` does not load it, and the game reads a part when it needs one. SPO/OGE keeps its masks and palettes there in the same way.
For whole files, use [`own_load`](library.md#data-of-your-own) of the library: put them in `gfx/own/`, and there is no `Makefile` to change. This page shows the other way, for data that the game reads in parts or finds through a table of its own.

Nothing of the original may be in this data.

## The order in the file

| Part | Who adds it |
|---|---|
| the program | the link |
| your data | your line in the `Makefile` |
| the palettes, the index and the masks | `spooge.mk` |
| the last 8 bytes, which say where SPO/OGE's data starts | `spooge.mk` |

The program finds the start of SPO/OGE's data from those last bytes. Your data ends exactly there, so you count back from that point.

SPO/OGE's data must be in the NEX for this. It is there when `gfx/pictures.json` has a picture or a set, or when the loading screen has a mask. A game with none of these has nothing to count from.

## Add it to the NEX

This example has one file, `data/extra.bin`, of 20000 bytes. In the `Makefile`, change the rule that links. Add the file to its first line, and add the last line:

```make
$(SPOOGE_LINKED): $(TMP_DIR)/main.o $(SP_BANK_OBJS) data/extra.bin
	$(SAY) "  LINK  $@"
	$(Q)rm -f $(TMP_DIR)/$(NAME)_*.bin
	$(Q)$(call Z88DK_RUN,$(abspath $(TMP_DIR))) zcc $(CFLAGS) -m main.o $(notdir $(SP_BANK_OBJS)) \
		-o$(NAME) -create-app -subtype=nex -Cz"--clean --fullsize --main-fence 0xC000"
	$(Q)mv $(TMP_DIR)/$(NAME).nex $@
	$(Q)cat data/extra.bin >> $@
```

`spooge.mk` then adds its own data after yours.

## Read it

```
python3 lib/gitinit2gameshit/tools/sp.py lib add sp_nex_data_seek main
python3 lib/gitinit2gameshit/tools/sp.py lib add sp_nex_data_read main
```

`src/extra.h`:

```c
#ifndef EXTRA_H
#define EXTRA_H

#include <stdint.h>

#define EXTRA_SIZE 20000UL      /* the size of data/extra.bin */

/* Reads n bytes from offset `at` of data/extra.bin. `to` is below 0xC000.
 * Returns SPO_OK or SPO_PROGRAM. */
uint8_t extra_read(uint32_t at, void *to, uint16_t n);

#endif
```

`src/extra.c`:

```c
#include <stdint.h>

#include "file/file.h"
#include "spooge.h"
#include "extra.h"

uint8_t extra_read(uint32_t at, void *to, uint16_t n)
{
    if (sp_nex_data_seek(at - EXTRA_SIZE) || sp_nex_data_read(to, n) != n)
        return SPO_PROGRAM;
    return SPO_OK;
}
```

Add the line `extra.c` to `src/main.lst`. Call `extra_read` after `boot_run`, which opens the data of the NEX.

`sp_nex_data_seek` counts from the start of SPO/OGE's data. `at - EXTRA_SIZE` is a negative offset from there, so it reaches your data. Do not add `sp_nex_data_open` with `sp.py`. The start-up has called it already, and it is in page `disk`, where code outside that page cannot call it.

## More than one item

Join the items into one file with a small program of your own, and put a table of their places at the end of it. Write each place as a negative offset from the end of the file, in 4 bytes. The game reads an entry of the table, and gives the value to `sp_nex_data_seek` as it is. The table has a fixed size, so the game always finds it, and the items can change size with no change to the code.

Packed items make the NEX smaller. The framework unpacks zx7 straight to Layer 2 with [`sp_l2_256_zx7_load_page`](https://github.com/StalePixels/gitinit2gameshit/blob/main/docs/layer2.md#sp_l2_256_zx7_load_page).

## Replace all the graphics

Your own pictures can take the place of the original's, with no mask. The game then never reads the original's. [New pictures](new-pictures.md) has every step.
