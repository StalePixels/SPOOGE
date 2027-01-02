#include <stdint.h>

#include "mem/mem.h"
#include "orig/orig.h"

uint8_t orig8(uint16_t address)
{
    return sp_peek(address - orig_first, orig_page);
}
