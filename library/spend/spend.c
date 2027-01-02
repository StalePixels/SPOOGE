#include <stdint.h>

#include "irq/irq.h"
#include "spend/spend.h"

uint32_t spent;
uint32_t spend_length;
volatile uint8_t spend_ticks;
static uint8_t seen;            /* the frame that the last picture was for */

void spend_start(uint32_t frame)
{
    spend_length = sp_video_is_60hz() ? frame * 5 / 6 : frame;
    spent = 0;
    spend_sync();
}

void spend_tick(void)
{
    ++spend_ticks;
}

void spend_sync(void)
{
    seen = spend_ticks;
}

uint8_t spend_frame(void)
{
    if (spent < spend_length)
        return 0;
    do {
        spent -= spend_length;
        ++seen;
    } while ((int8_t)(spend_ticks - seen) > 0 && spent >= spend_length);
    while ((int8_t)(spend_ticks - seen) < 0)
        ;
    return 1;
}
