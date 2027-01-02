#include <stdint.h>

#include "mem/mem.h"
#include "orig/orig.h"

uint16_t orig_delta;

void orig_window(uint8_t slot, uint16_t address, uint8_t slots)
{
    uint16_t at = address - orig_first;
    uint8_t page = orig_page + (uint8_t)(at >> 13);

    orig_delta = ((uint16_t)slot << 13) + (at & 0x1FFF) - address;
    for (; slots; --slots) {
        sp_mmu_slot_map(slot, page);
        ++slot;
        ++page;
    }
}
