/* pixel_format_test — cycles SET_PIXEL_FORMAT, SET_ROTATION, SET_SYSTEM_AV_INFO.
 *
 * Draws four quadrants in the last pixel format that the frontend accepted:
 * red and green on top, blue and white below. */

#include "sample_common.h"

static const enum retro_pixel_format pixel_formats[] = {
    RETRO_PIXEL_FORMAT_XRGB8888,
    RETRO_PIXEL_FORMAT_RGB565,
    RETRO_PIXEL_FORMAT_0RGB1555,
};

/* Red, green, blue, and white */
static const uint32_t quadrant_colors[][4] = {
    [RETRO_PIXEL_FORMAT_0RGB1555] = { 0x7C00u, 0x03E0u, 0x001Fu, 0x7FFFu },
    [RETRO_PIXEL_FORMAT_XRGB8888] = { 0xFF0000u, 0x00FF00u, 0x0000FFu, 0xFFFFFFu },
    [RETRO_PIXEL_FORMAT_RGB565]   = { 0xF800u, 0x07E0u, 0x001Fu, 0xFFFFu },
};

static enum retro_pixel_format accepted_format;

static union
{
    uint32_t xrgb8888[SAMPLE_CORE_WIDTH * SAMPLE_CORE_HEIGHT];
    uint16_t packed16[SAMPLE_CORE_WIDTH * SAMPLE_CORE_HEIGHT];
} framebuffer;

static void pixfmt_request(enum retro_pixel_format fmt)
{
    if (sample_environ_cb(RETRO_ENVIRONMENT_SET_PIXEL_FORMAT, &fmt))
        accepted_format = fmt;
}

static void pixfmt_register_env_calls(void)
{
    /* libretro's default.
     * Ask again, as sample_common.c drops the answer. */
    accepted_format = RETRO_PIXEL_FORMAT_0RGB1555;
    pixfmt_request(SAMPLE_CORE_PIXEL_FORMAT);
}

static void pixfmt_run_frame(void)
{
    if (sample_frame_count % 30u != 0u)
        return;

    const unsigned step = (unsigned)(sample_frame_count / 30u) % 3u;

    pixfmt_request(pixel_formats[step]);

    unsigned rotation = step;
    sample_environ_cb(RETRO_ENVIRONMENT_SET_ROTATION, &rotation);

    if (step == 2u)
    {
        struct retro_system_av_info info;
        retro_get_system_av_info(&info);
        sample_environ_cb(RETRO_ENVIRONMENT_SET_SYSTEM_AV_INFO, &info);
    }
}

static bool pixfmt_present_video(void)
{
    const bool wide = accepted_format == RETRO_PIXEL_FORMAT_XRGB8888;

    for (unsigned y = 0; y < SAMPLE_CORE_HEIGHT; y++)
    {
        for (unsigned x = 0; x < SAMPLE_CORE_WIDTH; x++)
        {
            const unsigned quadrant = 2u * (y >= SAMPLE_CORE_HEIGHT / 2u)
                                    + (x >= SAMPLE_CORE_WIDTH / 2u);
            const uint32_t color = quadrant_colors[accepted_format][quadrant];
            const size_t i = (size_t)y * SAMPLE_CORE_WIDTH + x;

            if (wide)
                framebuffer.xrgb8888[i] = color;
            else
                framebuffer.packed16[i] = (uint16_t)color;
        }
    }

    if (sample_video_cb)
        sample_video_cb(&framebuffer, SAMPLE_CORE_WIDTH, SAMPLE_CORE_HEIGHT,
                        SAMPLE_CORE_WIDTH * (wide ? sizeof(uint32_t) : sizeof(uint16_t)));

    return true;
}

const struct sample_core_def sample_core = {
    .register_env_calls = pixfmt_register_env_calls,
    .run_frame          = pixfmt_run_frame,
    .present_video      = pixfmt_present_video,
};
