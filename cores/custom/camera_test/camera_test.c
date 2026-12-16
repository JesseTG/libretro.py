/* camera_test — exercises RETRO_ENVIRONMENT_GET_CAMERA_INTERFACE.
 *
 * Core options:
 *   camera_test_frames  raw|planar|both|opengl    frames to ask for
 *   camera_test_camera  on|off                    retro_run starts or stops the camera to match
 *   camera_test_stop    unload_game|deinit|never  where to stop a camera that's still on
 *
 * It asks for CAMERA_TEST_WIDTH x CAMERA_TEST_HEIGHT frames,
 * sets every frame callback so that the frontend has to go by caps,
 * and registers its camera again in retro_reset.
 *
 * RETRO_MEMORY_SYSTEM_RAM holds a NUL-terminated log of space-separated events:
 *   init, load, reset, run, unload, deinit  libretro entry points
 *   interface:<0|1>                         GET_CAMERA_INTERFACE's result
 *   start:<0|1>, stop                       camera calls
 *   initialized, deinitialized              lifetime callbacks
 *   raw:<w>x<h>/<pitch>                     a raw framebuffer frame
 *   planar:<w>x<h>/<y>,<cb>,<cr>/<chroma step>/<rotation>/<flags>
 *                                           a planar frame, with its strides
 *   opengl                                  an OpenGL texture frame
 *
 * RETRO_MEMORY_VIDEO_RAM holds the last frame without row padding:
 * XRGB8888 pixels for a raw frame, or the Y, Cb, then Cr samples of a planar one.
 */

#include <stdarg.h>
#include <stdio.h>
#include <string.h>

#include "sample_common.h"

#define CAMERA_TEST_WIDTH  64u
#define CAMERA_TEST_HEIGHT 48u

static char event_log[4096];
static size_t event_log_length;
static uint8_t last_frame[256u * 256u * 4u];

static struct retro_camera_callback camera;
static bool camera_on;
static bool start_tried;
static char stop_in[16];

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

static void camera_raw_framebuffer(const uint32_t *buffer, unsigned width, unsigned height, size_t pitch)
{
    log_event("raw:%ux%u/%u", width, height, (unsigned)pitch);

    size_t row = (size_t)width * sizeof(uint32_t);
    if (!buffer || row * height > sizeof(last_frame))
        return;

    for (unsigned y = 0; y < height; y++)
        memcpy(last_frame + y * row, (const uint8_t *)buffer + y * pitch, row);
}

static void camera_opengl_texture(unsigned texture_id, unsigned texture_target, const float *affine)
{
    (void)texture_id;
    (void)texture_target;
    (void)affine;
    log_event("opengl");
}

static void camera_planar(const struct retro_camera_planar_frame *frame)
{
    if (!frame)
        return;

    log_event("planar:%ux%u/%u,%u,%u/%u/%u/%u",
              frame->width, frame->height,
              (unsigned)frame->strides[0], (unsigned)frame->strides[1], (unsigned)frame->strides[2],
              (unsigned)frame->chroma_step, frame->rotation, frame->flags);

    unsigned chroma_width  = (frame->width + 1) / 2;
    unsigned chroma_height = (frame->height + 1) / 2;
    size_t size = (size_t)frame->width * frame->height
                + 2 * (size_t)chroma_width * chroma_height;
    if (!frame->planes[0] || !frame->planes[1] || !frame->planes[2] || size > sizeof(last_frame))
        return;

    uint8_t *out = last_frame;
    for (unsigned y = 0; y < frame->height; y++, out += frame->width)
        memcpy(out, frame->planes[0] + y * frame->strides[0], frame->width);

    /* Gathers interleaved chroma (NV12, NV21) into separate planes, as in I420. */
    for (unsigned plane = 1; plane < 3; plane++)
        for (unsigned y = 0; y < chroma_height; y++)
            for (unsigned x = 0; x < chroma_width; x++)
                *out++ = frame->planes[plane][y * frame->strides[plane] + x * frame->chroma_step];
}

static void camera_initialized(void)
{
    log_event("initialized");
}

static void camera_deinitialized(void)
{
    log_event("deinitialized");
}

static void camera_register(void)
{
    const char *frames = get_option("camera_test_frames", "raw");
    uint64_t caps = UINT64_C(1) << RETRO_CAMERA_BUFFER_RAW_FRAMEBUFFER;
    if (!strcmp(frames, "planar"))
        caps = UINT64_C(1) << RETRO_CAMERA_BUFFER_PLANAR;
    else if (!strcmp(frames, "both"))
        caps |= UINT64_C(1) << RETRO_CAMERA_BUFFER_PLANAR;
    else if (!strcmp(frames, "opengl"))
        caps = UINT64_C(1) << RETRO_CAMERA_BUFFER_OPENGL_TEXTURE;

    /* On the stack, so a frontend that keeps pointers into it breaks. */
    struct retro_camera_callback request = {
        .caps                  = caps,
        .width                 = CAMERA_TEST_WIDTH,
        .height                = CAMERA_TEST_HEIGHT,
        .frame_raw_framebuffer = camera_raw_framebuffer,
        .frame_opengl_texture  = camera_opengl_texture,
        .initialized           = camera_initialized,
        .deinitialized         = camera_deinitialized,
        .frame_planar          = camera_planar,
    };

    bool available = sample_environ_cb(RETRO_ENVIRONMENT_GET_CAMERA_INTERFACE, &request);
    log_event("interface:%d", available);
    if (available)
        camera = request;
}

static void camera_stop(void)
{
    if (camera.stop)
        camera.stop();
    camera_on = false;
    log_event("stop");
}

static void camera_register_env(void)
{
    static const struct retro_variable variables[] = {
        { "camera_test_frames", "Frames to ask for; raw|planar|both|opengl" },
        { "camera_test_camera", "Camera; on|off" },
        { "camera_test_stop", "Where to stop a camera that's still on; unload_game|deinit|never" },
        { NULL, NULL },
    };
    sample_environ_cb(RETRO_ENVIRONMENT_SET_VARIABLES, (void *)variables);
}

static void camera_init(void)
{
    event_log_length = 0;
    event_log[0]     = '\0';
    memset(&camera, 0, sizeof(camera));
    camera_on   = false;
    start_tried = false;
    snprintf(stop_in, sizeof(stop_in), "%s", "unload_game");
    log_event("init");
}

static void camera_deinit(void)
{
    log_event("deinit");
    if (camera_on && !strcmp(stop_in, "deinit"))
        camera_stop();
}

static void camera_reset(void)
{
    log_event("reset");
    camera_register();
}

static bool camera_load_game(const struct retro_game_info *info)
{
    (void)info;
    log_event("load");
    snprintf(stop_in, sizeof(stop_in), "%s", get_option("camera_test_stop", "unload_game"));
    camera_register();
    return true;
}

static void camera_unload_game(void)
{
    log_event("unload");
    if (camera_on && !strcmp(stop_in, "unload_game"))
        camera_stop();
}

static void camera_run_frame(void)
{
    log_event("run");

    bool wanted = strcmp(get_option("camera_test_camera", "on"), "off") != 0;
    if (!wanted)
    {
        start_tried = false;
        if (camera_on)
            camera_stop();
    }
    else if (!camera_on && !start_tried && camera.start)
    {
        /* Tries once each time the option turns on, so a refusal logs once. */
        start_tried = true;
        camera_on   = camera.start();
        log_event("start:%d", camera_on);
    }
}

static void *camera_get_memory_data(unsigned id)
{
    switch (id)
    {
        case RETRO_MEMORY_SYSTEM_RAM:
            return event_log;
        case RETRO_MEMORY_VIDEO_RAM:
            return last_frame;
        default:
            return NULL;
    }
}

static size_t camera_get_memory_size(unsigned id)
{
    switch (id)
    {
        case RETRO_MEMORY_SYSTEM_RAM:
            return sizeof(event_log);
        case RETRO_MEMORY_VIDEO_RAM:
            return sizeof(last_frame);
        default:
            return 0;
    }
}

const struct sample_core_def sample_core = {
    .init               = camera_init,
    .deinit             = camera_deinit,
    .reset              = camera_reset,
    .register_env_calls = camera_register_env,
    .load_game          = camera_load_game,
    .unload_game        = camera_unload_game,
    .run_frame          = camera_run_frame,
    .get_memory_data    = camera_get_memory_data,
    .get_memory_size    = camera_get_memory_size,
};
