/* The part of own_load that is in page disk. tools/pack.py puts the files after
 * the masks, and writes the place of each one. */
#include <stdint.h>

#include "file/file.h"
#include "spooge.h"
#include "disk/inside.h"
#include "own/own.h"

static const struct {
    uint32_t pos;
    uint32_t length;
} files[] = {
OWN_ROWS
};

void *own_read(void *what)
{
    uint8_t own = (uint8_t)(uint16_t)what, page = (uint8_t)((uint16_t)what >> 8);
    uint32_t pos, left;
    uint16_t n;

    if (!nex_data || own >= OWN_COUNT)
        return RESULT(SPO_PROGRAM);
    pos = files[own].pos;
    for (left = files[own].length; left; left -= n) {
        n = left > 8192 ? 8192 : (uint16_t)left;
        if (sp_nex_map_read_page(pos, page, 0, n))
            return RESULT(SPO_PROGRAM);
        pos += n;
        ++page;
    }
    return RESULT(SPO_OK);
}
