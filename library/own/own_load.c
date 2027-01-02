/* The part of own_load that is in main memory. */
#include <stdint.h>

#include "mem/mem.h"
#include "spooge.h"
#include "own/own.h"

uint8_t own_load(uint8_t own, uint8_t page)
{
    return (uint8_t)(uint16_t)sp_far8_ptr(own_read, (void *)(((uint16_t)page << 8) | own), SPO_PAGE_DISK);
}
