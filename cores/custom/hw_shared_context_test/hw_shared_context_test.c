/* hw_shared_context_test — SET_HW_SHARED_CONTEXT with hardware rendering.
 *
 * The core asks for a shared context and fills each frame with green.
 * After each one it leaves face culling, blending and the scissor test on,
 * in a way that would blank whatever the frontend drew in the same context.
 * Before the next it checks that all three are still on,
 * and fills the frame with red if the frontend turned any of them off.
 *
 * With a frontend that can't give it an OpenGL context,
 * it presents the usual software frames.
 */

#include <string.h>

#include "sample_common.h"

/* --- Just enough OpenGL --------------------------------------------------- */

#if defined(_WIN32)
#define GLAPIENTRY __stdcall
#else
#define GLAPIENTRY
#endif

typedef unsigned char GLboolean;
typedef unsigned int  GLenum;
typedef unsigned int  GLbitfield;
typedef unsigned int  GLuint;
typedef int           GLint;
typedef int           GLsizei;
typedef float         GLclampf;

#define GL_ZERO             0u
#define GL_COLOR_BUFFER_BIT 0x00004000u
#define GL_FRONT_AND_BACK   0x0408u
#define GL_CULL_FACE        0x0B44u
#define GL_BLEND            0x0BE2u
#define GL_SCISSOR_TEST     0x0C11u
#define GL_FRAMEBUFFER      0x8D40u

typedef void(GLAPIENTRY *gl_bind_framebuffer_t)(GLenum target, GLuint framebuffer);
typedef void(GLAPIENTRY *gl_clear_color_t)(GLclampf r, GLclampf g, GLclampf b, GLclampf a);
typedef void(GLAPIENTRY *gl_clear_t)(GLbitfield mask);
typedef void(GLAPIENTRY *gl_toggle_t)(GLenum cap);
typedef GLboolean(GLAPIENTRY *gl_is_enabled_t)(GLenum cap);
typedef void(GLAPIENTRY *gl_cull_face_t)(GLenum mode);
typedef void(GLAPIENTRY *gl_blend_func_t)(GLenum sfactor, GLenum dfactor);
typedef void(GLAPIENTRY *gl_rect_t)(GLint x, GLint y, GLsizei width, GLsizei height);

static struct
{
    gl_bind_framebuffer_t BindFramebuffer;
    gl_clear_color_t      ClearColor;
    gl_clear_t            Clear;
    gl_toggle_t           Enable;
    gl_is_enabled_t       IsEnabled;
    gl_cull_face_t        CullFace;
    gl_blend_func_t       BlendFunc;
    gl_rect_t             Scissor;
} gl;

/* --- State ---------------------------------------------------------------- */

static struct retro_hw_render_callback hw_render;
static bool gl_ready;
static bool state_left;

static void hw_shared_context_reset(void)
{
    gl_ready   = false;
    state_left = false;

#define LOAD_GL(field, type, symbol)                                             \
    do                                                                           \
    {                                                                            \
        gl.field = (type)hw_render.get_proc_address(symbol);                     \
        if (!gl.field)                                                           \
            return;                                                              \
    } while (0)

    LOAD_GL(BindFramebuffer, gl_bind_framebuffer_t, "glBindFramebuffer");
    LOAD_GL(ClearColor, gl_clear_color_t, "glClearColor");
    LOAD_GL(Clear, gl_clear_t, "glClear");
    LOAD_GL(Enable, gl_toggle_t, "glEnable");
    LOAD_GL(IsEnabled, gl_is_enabled_t, "glIsEnabled");
    LOAD_GL(CullFace, gl_cull_face_t, "glCullFace");
    LOAD_GL(BlendFunc, gl_blend_func_t, "glBlendFunc");
    LOAD_GL(Scissor, gl_rect_t, "glScissor");

#undef LOAD_GL

    gl_ready = true;
}

static void hw_shared_context_destroy(void)
{
    gl_ready = false;
    memset(&gl, 0, sizeof(gl));
}

static void hw_register_env(void)
{
    sample_environ_cb(RETRO_ENVIRONMENT_SET_HW_SHARED_CONTEXT, NULL);
}

static bool hw_shared_context_load_game(const struct retro_game_info *info)
{
    (void)info;

    memset(&hw_render, 0, sizeof(hw_render));
    hw_render.context_type       = RETRO_HW_CONTEXT_OPENGL_CORE;
    hw_render.version_major      = 3;
    hw_render.version_minor      = 3;
    hw_render.context_reset      = hw_shared_context_reset;
    hw_render.context_destroy    = hw_shared_context_destroy;
    hw_render.bottom_left_origin = true;

    /* If refused, context_reset never comes and the frames stay in software */
    sample_environ_cb(RETRO_ENVIRONMENT_SET_HW_RENDER, &hw_render);
    return true;
}

static bool hw_shared_context_present_video(void)
{
    if (!gl_ready)
        return false;

    const bool kept = !state_left
        || (gl.IsEnabled(GL_CULL_FACE)
            && gl.IsEnabled(GL_BLEND)
            && gl.IsEnabled(GL_SCISSOR_TEST));

    gl.BindFramebuffer(GL_FRAMEBUFFER, (GLuint)hw_render.get_current_framebuffer());
    gl.Scissor(0, 0, SAMPLE_CORE_WIDTH, SAMPLE_CORE_HEIGHT);
    gl.ClearColor(kept ? 0.0f : 1.0f, kept ? 1.0f : 0.0f, 0.0f, 1.0f);
    gl.Clear(GL_COLOR_BUFFER_BIT);

    /* None of these affect glClear, but each would spoil a frontend's drawing */
    gl.Enable(GL_SCISSOR_TEST);
    gl.CullFace(GL_FRONT_AND_BACK);
    gl.Enable(GL_CULL_FACE);
    gl.BlendFunc(GL_ZERO, GL_ZERO);
    gl.Enable(GL_BLEND);
    state_left = true;

    if (sample_video_cb)
        sample_video_cb(RETRO_HW_FRAME_BUFFER_VALID, SAMPLE_CORE_WIDTH, SAMPLE_CORE_HEIGHT, 0);

    return true;
}

const struct sample_core_def sample_core = {
    .register_env_calls = hw_register_env,
    .load_game          = hw_shared_context_load_game,
    .present_video      = hw_shared_context_present_video,
};
