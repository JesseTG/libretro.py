/* calendar_test — exercises RETRO_ENVIRONMENT_GET_CALENDAR_TIME_INTERFACE.
 *
 * It asks for the interface when the game loads,
 * and calls its functions then and on each frame.
 * RETRO_MEMORY_SYSTEM_RAM holds the latest results, as a calendar_test_state.
 * Each output struct is zeroed before its function is called.
 */

#include <string.h>

#include "sample_common.h"

struct calendar_test_state
{
    uint32_t got_interface;
    uint32_t interface_version;
    uint32_t got_start_time;
    uint32_t got_current_time;
    uint32_t got_zone;
    struct retro_calendar_time start_time;
    struct retro_calendar_time current_time;
    struct retro_calendar_zone zone;
};

static struct calendar_test_state state;
static struct retro_calendar_time_interface calendar;

static void read_calendar(void)
{
    memset(&state.start_time, 0, sizeof(state.start_time));
    memset(&state.current_time, 0, sizeof(state.current_time));
    memset(&state.zone, 0, sizeof(state.zone));

    if (!state.got_interface)
        return;

    state.got_start_time   = calendar.get_start_time(&state.start_time);
    state.got_current_time = calendar.get_current_time(&state.current_time);
    state.got_zone         = calendar.get_zone(&state.zone);
}

static void cal_init(void)
{
    memset(&state, 0, sizeof(state));
    memset(&calendar, 0, sizeof(calendar));
}

static bool cal_load_game(const struct retro_game_info *info)
{
    (void)info;

    calendar.interface_version = RETRO_CALENDAR_TIME_INTERFACE_VERSION;
    state.got_interface = sample_environ_cb(
        RETRO_ENVIRONMENT_GET_CALENDAR_TIME_INTERFACE, &calendar);
    state.interface_version = calendar.interface_version;

    read_calendar();
    return true;
}

static void cal_run_frame(void)
{
    read_calendar();
}

static void *cal_get_memory_data(unsigned id)
{
    return id == RETRO_MEMORY_SYSTEM_RAM ? &state : NULL;
}

static size_t cal_get_memory_size(unsigned id)
{
    return id == RETRO_MEMORY_SYSTEM_RAM ? sizeof(state) : 0;
}

const struct sample_core_def sample_core = {
    .init            = cal_init,
    .load_game       = cal_load_game,
    .run_frame       = cal_run_frame,
    .get_memory_data = cal_get_memory_data,
    .get_memory_size = cal_get_memory_size,
};
