/* formatted.c — formats log messages for FormattedLogDriver,
 * since ctypes callbacks can't read variadic arguments.
 *
 * retro_log_printf_t has no user data,
 * so one function couldn't tell which session a message came from.
 * Each session borrows its own copy instead; formatted.py lends them out.
 */

#include <stdarg.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>

#ifdef _WIN32
#define EXPORT __declspec(dllexport)
#else
#define EXPORT __attribute__((visibility("default")))
#endif

/* retro_log_printf_t, declared here so that building this doesn't need libretro.h */
typedef void (*log_callback_t)(int level, const char *fmt, ...);

/* Receives finished messages; the same type in ctypes, which leaves off the "..." */
typedef void (*log_sink_t)(int level, const char *message);

/* Expands X(n) for each copy */
#define SLOTS(X) \
    X(0)  X(1)  X(2)  X(3)  X(4)  X(5)  X(6)  X(7)  \
    X(8)  X(9)  X(10) X(11) X(12) X(13) X(14) X(15) \
    X(16) X(17) X(18) X(19) X(20) X(21) X(22) X(23) \
    X(24) X(25) X(26) X(27) X(28) X(29) X(30) X(31) \
    X(32) X(33) X(34) X(35) X(36) X(37) X(38) X(39) \
    X(40) X(41) X(42) X(43) X(44) X(45) X(46) X(47) \
    X(48) X(49) X(50) X(51) X(52) X(53) X(54) X(55) \
    X(56) X(57) X(58) X(59) X(60) X(61) X(62) X(63)

#define PLUS_ONE(n) +1
enum { SLOT_COUNT = SLOTS(PLUS_ONE) };

EXPORT const size_t libretro_py_log_slot_count = SLOT_COUNT;

/* NULL where no session has borrowed the callback */
EXPORT log_sink_t libretro_py_log_sinks[SLOT_COUNT];

static void format(log_sink_t sink, int level, const char *fmt, va_list args)
{
    char buffer[1024];
    char *message = buffer;
    va_list args_again;
    int length;

    if (!sink)
        return; /* The core outlived its session */

    va_copy(args_again, args);
    length = fmt ? vsnprintf(buffer, sizeof(buffer), fmt, args) : -1;

    if (length >= (int)sizeof(buffer)) {
        message = malloc((size_t)length + 1);
        if (message)
            vsnprintf(message, (size_t)length + 1, fmt, args_again);
        else
            message = buffer; /* Better cut short than lost */
    }
    va_end(args_again);

    /* If formatting failed, show what the core sent */
    sink(level, length < 0 ? fmt : message);

    if (message != buffer)
        free(message);
}

#define DEFINE_CALLBACK(n)                                    \
    static void callback_##n(int level, const char *fmt, ...) \
    {                                                         \
        va_list args;                                         \
        va_start(args, fmt);                                  \
        format(libretro_py_log_sinks[n], level, fmt, args);   \
        va_end(args);                                         \
    }
SLOTS(DEFINE_CALLBACK)

#define CALLBACK_NAME(n) callback_##n,
EXPORT const log_callback_t libretro_py_log_callbacks[SLOT_COUNT] = {SLOTS(CALLBACK_NAME)};
