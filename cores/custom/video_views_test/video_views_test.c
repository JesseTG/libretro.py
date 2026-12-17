/* video_views_test — exercises RETRO_ENVIRONMENT_GET_VIDEO_VIEWS_STATUS
 * and RETRO_ENVIRONMENT_SET_VIDEO_VIEWS.
 *
 * Core option:
 *   video_views_test_map  views|screens|empty|invalid  map to send
 *     views    two views, one per screen, without the SCREENS flag
 *     screens  the same views, plus three named screens;
 *              the third is an image drawn over the first
 *     empty    no views, which clears the map
 *     invalid  the screens map with both views on screen 0
 *
 * Every map but views has the SCREENS flag.
 * retro_load_game and each retro_run ask for the status, then send the map,
 * whatever the status, as libretro.h advises.
 * The map, its names and its image struct live on the stack
 * and are wiped after the call,
 * so a frontend that keeps pointers into them reads garbage.
 *
 * RETRO_MEMORY_SYSTEM_RAM holds a NUL-terminated log of space-separated events:
 *   init, load, run, unload, deinit  libretro entry points
 *   status:<0|1>/<flags>             GET_VIDEO_VIEWS_STATUS's result and flags
 *   views:<0|1>/<w>x<h>/<left out>   SET_VIDEO_VIEWS's result, then the
 *                                    recommended view size and screens_left_out
 * An output that the frontend didn't write is logged as "-".
 */

#include <limits.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>

#include "sample_common.h"

/* What each output holds until the frontend writes it. */
#define UNWRITTEN UINT_MAX

#define VIEW_HEIGHT  (SAMPLE_CORE_HEIGHT / 2)
#define IMAGE_WIDTH  32u
#define IMAGE_HEIGHT 16u

static char event_log[4096];
static size_t event_log_length;

/* Static, so they outlive the call: libretro.h lets the frontend
 * read an image's pixels only while it handles the map. */
static uint16_t image_pixels[IMAGE_WIDTH * IMAGE_HEIGHT];

/* Called through a volatile pointer,
 * so the compiler can't drop a wipe of memory that's about to die. */
static void *(*volatile wipe)(void *, int, size_t) = memset;

static void log_event(const char *format, ...)
{
    /* Leave room for a separator and the terminating NUL. */
    if (event_log_length + 2 >= sizeof(event_log))
        return;

    if (event_log_length)
        event_log[event_log_length++] = ' ';

    size_t space = sizeof(event_log) - event_log_length;
    va_list args;
    va_start(args, format);
    int written = vsnprintf(event_log + event_log_length, space, format, args);
    va_end(args);

    if (written > 0)
        event_log_length += (size_t)written < space ? (size_t)written : space - 1;
}

static const char *get_option(const char *key, const char *fallback)
{
    struct retro_variable var = { key, NULL };
    if (sample_environ_cb(RETRO_ENVIRONMENT_GET_VARIABLE, &var) && var.value)
        return var.value;
    return fallback;
}

/* Formats an output for the log. */
static const char *shown(unsigned value, char *buffer, size_t size)
{
    if (value == UNWRITTEN)
        return "-";

    snprintf(buffer, size, "%u", value);
    return buffer;
}

static void ask_status(void)
{
    unsigned status = UNWRITTEN;
    bool known = sample_environ_cb(RETRO_ENVIRONMENT_GET_VIDEO_VIEWS_STATUS, &status);

    char buffer[16];
    log_event("status:%d/%s", known, shown(status, buffer, sizeof(buffer)));
}

static void send_map(void)
{
    const char *kind = get_option("video_views_test_map", "views");

    struct retro_video_view views[] = {
        { 0, 0, SAMPLE_CORE_WIDTH, VIEW_HEIGHT, 0, RETRO_VIDEO_VIEW_EYE_NONE, 0.0f },
        { 0, VIEW_HEIGHT, SAMPLE_CORE_WIDTH, VIEW_HEIGHT, 1, RETRO_VIDEO_VIEW_EYE_NONE, 0.0f },
    };
    char top[] = "Top";
    char bottom[] = "Bottom";
    char status[] = "Status";
    struct retro_video_screen_image image = {
        .data   = image_pixels,
        .width  = IMAGE_WIDTH,
        .height = IMAGE_HEIGHT,
        .pitch  = IMAGE_WIDTH * sizeof(image_pixels[0]),
        .format = RETRO_PIXEL_FORMAT_RGB565,
        .serial = 1,
    };
    struct retro_video_screen screens[] = {
        { .name = top, .flags = RETRO_VIDEO_SCREEN_FLAG_EMPHASIS, .swap_with = 2 },
        { .name = bottom },
        {
            .name   = status,
            .show   = RETRO_VIDEO_SCREEN_SHOW_OVER,
            .base   = 0,
            .size   = 0.25f,
            .anchor = RETRO_VIDEO_SCREEN_ANCHOR_BOTTOM_RIGHT,
            .image  = &image,
        },
    };
    unsigned left_out = UNWRITTEN;
    struct retro_video_views map = {
        .views                   = views,
        .num_views               = 2,
        .flags                   = RETRO_VIDEO_VIEWS_FLAG_SCREENS,
        .recommended_view_width  = UNWRITTEN,
        .recommended_view_height = UNWRITTEN,
        .num_screens             = 3,
        .screens                 = screens,
        .screens_left_out        = &left_out,
    };

    if (!strcmp(kind, "views"))
    {
        map.flags       = 0;
        map.num_screens = 0;
        map.screens     = NULL;
    }
    else if (!strcmp(kind, "empty"))
    {
        map.views       = NULL;
        map.num_views   = 0;
        map.num_screens = 0;
        map.screens     = NULL;
    }
    else if (!strcmp(kind, "invalid"))
        views[1].screen = 0;

    bool accepted = sample_environ_cb(RETRO_ENVIRONMENT_SET_VIDEO_VIEWS, &map);

    char width[16], height[16], screens_left_out[16];
    log_event("views:%d/%sx%s/%s", accepted,
              shown(map.recommended_view_width, width, sizeof(width)),
              shown(map.recommended_view_height, height, sizeof(height)),
              shown(left_out, screens_left_out, sizeof(screens_left_out)));

    wipe(views, 0xA5, sizeof(views));
    wipe(top, 0xA5, sizeof(top));
    wipe(bottom, 0xA5, sizeof(bottom));
    wipe(status, 0xA5, sizeof(status));
    wipe(&image, 0xA5, sizeof(image));
    wipe(screens, 0xA5, sizeof(screens));
    wipe(&map, 0xA5, sizeof(map));
}

static void views_register_env(void)
{
    static const struct retro_variable variables[] = {
        { "video_views_test_map", "Map to send; views|screens|empty|invalid" },
        { NULL, NULL },
    };
    sample_environ_cb(RETRO_ENVIRONMENT_SET_VARIABLES, (void *)variables);
}

static void views_init(void)
{
    event_log_length = 0;
    event_log[0]     = '\0';
    for (size_t i = 0; i < IMAGE_WIDTH * IMAGE_HEIGHT; i++)
        image_pixels[i] = (uint16_t)i;
    log_event("init");
}

static void views_deinit(void)
{
    log_event("deinit");
}

static bool views_load_game(const struct retro_game_info *info)
{
    (void)info;
    log_event("load");
    ask_status();
    send_map();
    return true;
}

static void views_unload_game(void)
{
    log_event("unload");
}

static void views_run_frame(void)
{
    log_event("run");
    ask_status();
    send_map();
}

static void *views_get_memory_data(unsigned id)
{
    return id == RETRO_MEMORY_SYSTEM_RAM ? event_log : NULL;
}

static size_t views_get_memory_size(unsigned id)
{
    return id == RETRO_MEMORY_SYSTEM_RAM ? sizeof(event_log) : 0;
}

const struct sample_core_def sample_core = {
    .init               = views_init,
    .deinit             = views_deinit,
    .register_env_calls = views_register_env,
    .load_game          = views_load_game,
    .unload_game        = views_unload_game,
    .run_frame          = views_run_frame,
    .get_memory_data    = views_get_memory_data,
    .get_memory_size    = views_get_memory_size,
};
