#include <stdint.h>
#include <string.h>

#include "mem/mem.h"
#include "orig/orig.h"

void orig_copy(void *to, uint16_t address, uint16_t n)
{
    uint8_t *out = to;
    uint8_t old = sp_mmu_slot_get(7), page;
    uint16_t at = address - orig_first, part;

    page = orig_page + (uint8_t)(at >> 13);
    at &= 0x1FFF;
    while (n) {
        part = 0x2000 - at;
        if (part > n)
            part = n;
        sp_mmu_slot_map(7, page);
        memcpy(out, SP_PTR(0xE000 + at), part);
        out += part;
        n -= part;
        at = 0;
        ++page;
    }
    sp_mmu_slot_map(7, old);
}
