/* Data of your own, from the files in gfx/own/. make puts them after the
 * program in the NEX, and their numbers in src/disk/own.h: gfx/own/title.bin is
 * OWN_TITLE, with OWN_LEN_TITLE bytes.
 *
 * docs/library.md of SPO/OGE describes the function. */
#ifndef OWN_H
#define OWN_H

#include <stdint.h>

#include "disk/own.h"

/* Reads a whole OWN_* to the start of page `page`, and on into the pages after
 * it. The rules for load_group in disk/disk.h are also the rules here. Returns
 * SPO_OK or SPO_PROGRAM. */
uint8_t own_load(uint8_t own, uint8_t page);

/* In page disk: own plus 256 times page. */
void *own_read(void *what);

#endif
