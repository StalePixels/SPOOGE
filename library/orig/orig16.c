#include <stdint.h>

#include "mem/mem.h"
#include "orig/orig.h"

uint16_t orig16(uint16_t address)
{
    return sp_peekw(address - orig_first, orig_page);
}
