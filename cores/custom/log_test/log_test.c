/* log_test — exercises RETRO_ENVIRONMENT_GET_LOG_INTERFACE.
 *
 * Loading logs one message for each thing that a printf-style callback can get wrong.
 * The expected text is in tests/integration/test_log_driver.py, in the same order.
 */

#include "sample_common.h"

static bool log_load_game(const struct retro_game_info *info)
{
    struct retro_log_callback callback = {NULL};
    retro_log_printf_t log;

    (void)info;
    if (!sample_environ_cb(RETRO_ENVIRONMENT_GET_LOG_INTERFACE, &callback) || !callback.log)
        return false;

    log = callback.log;

    log(RETRO_LOG_DEBUG, "no arguments\n");
    log(RETRO_LOG_INFO, "%s\n", "one string");
    log(RETRO_LOG_WARN, "%d%% of %s", 100, "100%");
    log(RETRO_LOG_ERROR, "%c %5d|%-5d|%05d %#x", 'c', 42, 42, 42, 42u);

    /* Wider than int */
    log(RETRO_LOG_INFO, "%lld %llu %d", (long long)INT64_MIN, (unsigned long long)UINT64_MAX, -1);

    /* More than any ABI passes in registers */
    log(RETRO_LOG_INFO, "%d %d %d %d %d %d %d %d %d %d %d %d",
        1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12);
    log(RETRO_LOG_INFO, "%.1f %.1f %.1f %.1f %.1f %.1f %.1f %.1f %.1f %.1f",
        0.5, 1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5, 9.5);

    /* Some ABIs pass integers and doubles in separate registers */
    log(RETRO_LOG_INFO, "%d %.2f %s %.2f %d %.2f %s %.2f",
        1, 0.25, "two", 2.25, 3, 4.25, "five", 6.25);

    /* Longer than the callback's stack buffer */
    log(RETRO_LOG_INFO, "%0*d", 5000, 7);

    /* Finished messages that aren't valid format strings.
     * Formatting the last two would end the process on Windows.
     */
    log(RETRO_LOG_INFO, "loaded 100%");
    log(RETRO_LOG_INFO, "100% natural");
    log(RETRO_LOG_INFO, "Read%20The%20Manual");

    return true;
}

const struct sample_core_def sample_core = {
    .load_game = log_load_game,
};
