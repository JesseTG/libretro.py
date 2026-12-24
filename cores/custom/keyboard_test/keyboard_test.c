/* keyboard_test — exercises RETRO_ENVIRONMENT_SET_KEYBOARD_CALLBACK.
 *
 * RETRO_MEMORY_SYSTEM_RAM lists the events since retro_init, four uint32_t each:
 * down, keycode, character, key_modifiers. The rest is zeroes.
 */

#include <string.h>

#include "sample_common.h"

#define KEYBOARD_TEST_MAX_EVENTS 64u

static uint32_t key_events[KEYBOARD_TEST_MAX_EVENTS][4];
static unsigned key_event_count;

static void on_keyboard_event(bool down, unsigned keycode,
                              uint32_t character, uint16_t key_modifiers)
{
    if (key_event_count >= KEYBOARD_TEST_MAX_EVENTS)
        return;

    uint32_t *event = key_events[key_event_count++];
    event[0] = down;
    event[1] = keycode;
    event[2] = character;
    event[3] = key_modifiers;
}

static void kb_init(void)
{
    memset(key_events, 0, sizeof(key_events));
    key_event_count = 0;
}

static void kb_register_env(void)
{
    struct retro_keyboard_callback kb = { .callback = on_keyboard_event };
    sample_environ_cb(RETRO_ENVIRONMENT_SET_KEYBOARD_CALLBACK, &kb);
}

static void *kb_get_memory_data(unsigned id)
{
    return id == RETRO_MEMORY_SYSTEM_RAM ? key_events : NULL;
}

static size_t kb_get_memory_size(unsigned id)
{
    return id == RETRO_MEMORY_SYSTEM_RAM ? sizeof(key_events) : 0;
}

const struct sample_core_def sample_core = {
    .init               = kb_init,
    .register_env_calls = kb_register_env,
    .get_memory_data    = kb_get_memory_data,
    .get_memory_size    = kb_get_memory_size,
};
