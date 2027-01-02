/* The menu of the games that test start_menu and text_reader. */
#include <stdint.h>

#include "mem/mem.h"
#include "spooge.h"
#include "start_menu/start_menu.h"
#include "text_reader/text_reader.h"
#include "start/where.h"

extern uint8_t cheat_lives, cheat_time, theme;
extern text_file_t readme, guide;
extern orig_read_t guide_read;

static const char * const times[] = { "Short", "Normal", "Long" };
static const char * const themes[] = { "Day", "Twenty letters name.", "Night", "A name that is longer than a row of the screen" };
static const uint8_t colours[] = {
    0x1C,0, 0xFC,0, 0xE0,0, 0x80,0,  0x02,0, 0x4A,0, 0xFF,1, 0x03,1,
    0x10,0, 0x20,1, 0x92,0, 0x92,1,  0x92,0, 0xB6,1, 0xDB,0, 0x49,0
};

static const start_item_t cheat_items[] = {
    START_SWITCH("Lives", &cheat_lives),
    START_CHOICE("Time", &cheat_time, times, 3)
};
static const start_menu_t cheats = { "CHEATS", cheat_items, 2 };

static const start_item_t items[] = {
    START_GAME("Start"),
    START_TEXT("README", &readme),
    START_TEXT("Guide", &guide),
    START_MENU("Cheats", &cheats),
    START_COLOURS("Colours", &theme, themes, 4, colours, 4)
};
static const start_menu_t main_menu = { "TEST GAME", items, 5 };

void *front_page(void)
{
    guide_read.len = (uint16_t)orig_maps[1].size;
    if (sp_far8_ptr(orig_read, &guide_read, SPO_PAGE_DISK) == SPO_OK)
        guide.length = guide_read.len;
    sp_far8_ptr(readme_load, &readme, SPO_PAGE_DISK);
    return start_menu(&main_menu);
}
