#include <stdint.h>

#include "orig/orig.h"

uint8_t orig_page;
uint16_t orig_first;

void orig_memory(uint8_t page, uint16_t first)
{
    orig_page = page;
    orig_first = first;
}
