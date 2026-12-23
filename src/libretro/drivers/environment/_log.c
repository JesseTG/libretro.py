/* _log.c — formats log messages for CompositeEnvironmentDriver,
 * since ctypes callbacks can't read variadic arguments.
 *
 * retro_log_printf_t takes no user data,
 * so callers can only be told apart by which function they were given.
 * _log.py lends each copy to one environment driver at a time.
 */

#include <stdarg.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <libretro.h>

/* Receives finished messages; the same type in ctypes, which leaves off the "..." */
typedef void (RETRO_CALLCONV *log_sink_t)(enum retro_log_level level, const char *message);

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

RETRO_API const size_t libretro_py_log_slot_count = SLOT_COUNT;

/* NULL where the callback isn't lent out */
RETRO_API log_sink_t libretro_py_log_sinks[SLOT_COUNT];

/* Skips a width or precision */
static const char *skip_number(const char *fmt)
{
    return *fmt == '*' ? fmt + 1 : fmt + strspn(fmt, "0123456789");
}

/* Whether every conversion in fmt is standard and isn't %n.
 * Finished messages can break this by accident, as "100% natural" does with its "% n".
 * vsnprintf could crash on those, and on Windows it ends the process on purpose.
 */
static bool is_valid_format(const char *fmt)
{
    for (fmt = strchr(fmt, '%'); fmt; fmt = strchr(fmt + 1, '%')) {
        const char *conversions = "diouxXcspfFeEgGaA";

        if (*++fmt == '%')
            continue;

        fmt = skip_number(fmt + strspn(fmt, "-+ #0"));
        if (*fmt == '.')
            fmt = skip_number(fmt + 1);

        if (strncmp(fmt, "hh", 2) == 0 || strncmp(fmt, "ll", 2) == 0) {
            fmt += 2;
        } else if (strncmp(fmt, "I64", 3) == 0 || strncmp(fmt, "I32", 3) == 0) {
            fmt += 3; /* Not standard, but common on Windows */
        } else if (*fmt == 'L') {
            fmt++;
            conversions = "fFeEgGaA";
        } else if (*fmt && strchr("hljzt", *fmt)) {
            fmt++;
        }

        if (!*fmt || !strchr(conversions, *fmt))
            return false;
    }

    return true;
}

static void format(log_sink_t sink, enum retro_log_level level, const char *fmt, va_list args)
{
    char buffer[1024];
    char *message = buffer;
    va_list args_again;
    int length;

    if (!sink)
        return; /* The environment driver is gone */

    va_copy(args_again, args);
    length = fmt && is_valid_format(fmt) ? vsnprintf(buffer, sizeof(buffer), fmt, args) : -1;

    if (length >= (int)sizeof(buffer)) {
        message = malloc((size_t)length + 1);
        if (message)
            vsnprintf(message, (size_t)length + 1, fmt, args_again);
        else
            message = buffer; /* Better cut short than lost */
    }
    va_end(args_again);

    /* If it couldn't be formatted, show what the core sent */
    sink(level, length < 0 ? fmt : message);

    if (message != buffer)
        free(message);
}

#define DEFINE_CALLBACK(n)                                                     \
    static void RETRO_CALLCONV callback_##n(enum retro_log_level level,        \
                                            const char *fmt, ...)              \
    {                                                                          \
        va_list args;                                                          \
        va_start(args, fmt);                                                   \
        format(libretro_py_log_sinks[n], level, fmt, args);                    \
        va_end(args);                                                          \
    }
SLOTS(DEFINE_CALLBACK)

#define CALLBACK_NAME(n) callback_##n,
RETRO_API const retro_log_printf_t libretro_py_log_callbacks[SLOT_COUNT] = {SLOTS(CALLBACK_NAME)};
