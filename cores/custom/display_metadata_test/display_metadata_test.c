/* display_metadata_test — exercises RETRO_ENVIRONMENT_GET_HDR_METADATA
 * and RETRO_ENVIRONMENT_GET_DISPLAY_METADATA.
 *
 * It makes both calls when the game loads and on each frame.
 * RETRO_MEMORY_SYSTEM_RAM holds the latest results, as a display_metadata_test_state.
 * Each struct is zeroed, and its version and size set, before its call.
 */

#include <string.h>

#include "sample_common.h"

struct display_metadata_test_state
{
    uint32_t got_hdr;
    uint32_t got_display;
    struct retro_hdr_metadata hdr;
    struct retro_display_metadata display;
};

static struct display_metadata_test_state state;

static void read_metadata(void)
{
    memset(&state, 0, sizeof(state));

    state.hdr.version     = 1;
    state.hdr.size        = sizeof(state.hdr);
    state.display.version = 1;
    state.display.size    = sizeof(state.display);

    state.got_hdr = sample_environ_cb(
        RETRO_ENVIRONMENT_GET_HDR_METADATA, &state.hdr);
    state.got_display = sample_environ_cb(
        RETRO_ENVIRONMENT_GET_DISPLAY_METADATA, &state.display);
}

static bool display_load_game(const struct retro_game_info *info)
{
    (void)info;

    read_metadata();
    return true;
}

static void display_run_frame(void)
{
    read_metadata();
}

static void *display_get_memory_data(unsigned id)
{
    return id == RETRO_MEMORY_SYSTEM_RAM ? &state : NULL;
}

static size_t display_get_memory_size(unsigned id)
{
    return id == RETRO_MEMORY_SYSTEM_RAM ? sizeof(state) : 0;
}

const struct sample_core_def sample_core = {
    .load_game       = display_load_game,
    .run_frame       = display_run_frame,
    .get_memory_data = display_get_memory_data,
    .get_memory_size = display_get_memory_size,
};
