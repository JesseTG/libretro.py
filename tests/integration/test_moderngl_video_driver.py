"""
Integration tests for :class:`.ModernGlVideoDriver`, mostly driven by ``hw_geometry_test``.

That core declares a maximum geometry eight times its base size on both axes,
resizes its output as it runs, and presents its frames through the hardware path
for one pass over its size schedule and the software path for the next.
Every frame is four quadrants of flat, distinct colour,
and every texel outside the frame carries a fifth colour
that a correct frontend never presents.

Counting colours in a screenshot is therefore enough to catch a frontend
that samples the wrong part of its render texture,
or that keeps drawing through the viewport it started with.
The quadrants are laid out asymmetrically as well,
so where each colour lands catches a frontend
that presents either kind of frame the wrong way up.
"""

from __future__ import annotations

import gc
import subprocess
import sys
import weakref
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING

import pytest

from libretro.api.video import (
    HardwareContext,
    PixelFormat,
    retro_hw_context_reset_t,
    retro_hw_render_callback,
)
from libretro.drivers import (
    ArrayVideoDriver,
    FrameBufferSpecial,
    MultiVideoDriver,
    Screenshot,
)
from libretro.session import Session

from .conftest import SampleCoreLoader

if TYPE_CHECKING:
    import moderngl

    from libretro.core import Core
    from libretro.drivers.video.opengl.moderngl import ModernGlVideoDriver

    def get_current_context() -> int | None: ...

    # PyOpenGL ships no type stubs
    def is_culling_faces() -> bool: ...
else:
    # Skip this whole module unless the libretro.py[opengl] extra is installed.
    moderngl = pytest.importorskip("moderngl")
    driver_module = pytest.importorskip("libretro.drivers.video.opengl.moderngl")
    ModernGlVideoDriver = driver_module.ModernGlVideoDriver
    # Not PyOpenGL's, which asks EGL on Wayland and so sees none of these contexts
    get_current_context = driver_module._current_context
    GL = pytest.importorskip("OpenGL.GL")

    def is_culling_faces():
        """Return whether the current context has face culling on."""
        return bool(GL.glIsEnabled(GL.GL_CULL_FACE))


pytestmark = pytest.mark.opengl

# The four colours hw_geometry_test paints its quadrants,
# and the colour it paints everywhere else in the frontend's render texture.
_QUADRANTS = ((255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255))
_SENTINEL = (255, 0, 255)

# Where each of those quadrants belongs in a screenshot,
# which runs top-down like a software frame
# no matter which origin the core rendered with.
_CORNERS = {
    "top-left": (0, 0, 255),
    "top-right": (255, 255, 255),
    "bottom-left": (255, 0, 0),
    "bottom-right": (0, 255, 0),
}

# The core walks four frame sizes, once on the hardware path
# and once on the software path, so eight frames covers each combination
# and both switches between the two paths.
_SIZE_COUNT = 4
_FRAME_COUNT = _SIZE_COUNT * 2

# A shader that can't be confused with the pass-through the driver ships:
# it drops the blue channel, turning the core's blue quadrant black
# and its white quadrant yellow.
# Pixels that reach the frame without passing through it keep their own colour.
_DROP_BLUE_FRAG = """\
#version 330

uniform sampler2D screenTexture;
in vec2 transformedTexCoord;
out vec4 pixelColor;

void main() {
    vec3 pixel = texture(screenTexture, transformedTexCoord).rgb;
    pixelColor = vec4(pixel.r, pixel.g, 0.0, 1.0f);
}
"""

_SHADED_QUADRANTS = ((255, 0, 0), (0, 255, 0), (0, 0, 0), (255, 255, 0))

# A script whose driver is a global,
# so it's finalized only once Python is shutting down.
_KEEP_A_DRIVER_UNTIL_EXIT = """\
from libretro import ModernGlVideoDriver, Session
from libretro.samples.custom import hw_geometry_test

video = ModernGlVideoDriver()
with Session(hw_geometry_test, None, video=video) as session:
    session.run()
"""

# A script with an off-screen session and then two in windows,
# so the first window's driver is still around during the second's.
_SESSIONS_IN_WINDOWS = """\
import ctypes
import gc
import sys
import warnings

import pyglet

from libretro import ModernGlVideoDriver, Session
from libretro.samples.custom import hw_geometry_test

RED, GREEN, BLUE, WHITE = (
    bytes((*colour, 255))
    for colour in ((255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255))
)

# Session only warns if it can't tear a driver down
warnings.filterwarnings("error", message="Couldn't")


def run(window):
    video = ModernGlVideoDriver(window=window)
    with Session(hw_geometry_test, None, video=video) as session:
        for index in range(8):  # Every size, on both the hardware and software paths
            session.run()
            shot = video.screenshot()
            columns, rows = shot.width // 2, shot.height // 2
            expected = (BLUE * columns + WHITE * columns) * rows
            expected += (RED * columns + GREEN * columns) * rows
            assert bytes(shot.data) == expected, f"{window}: frame #{index} is wrong"
    return video


def repaint_windows():
    # An unanswered WM_PAINT for one window used to hang the next one
    if sys.platform == "win32":
        for window in pyglet.app.windows:
            ctypes.windll.user32.RedrawWindow(window._hwnd, None, None, 0x81)


run(None)
first = run("pyglet")
assert len(pyglet.app.windows) == 1, "Reinitializing should close the old window"
repaint_windows()
second = run("pyglet")
assert len(pyglet.app.windows) == 2

first.cycle = first  # So that the garbage collector releases it
del first
gc.collect()
assert len(pyglet.app.windows) == 1, "Releasing a driver should close its window"
# The second driver is left for Python to release as it shuts down
"""


def _pixel_at(pixels: memoryview[int], width: int, x: int, y: int, /) -> tuple[int, int, int]:
    """Return the RGB triple at ``(x, y)`` of a four-component, top-down frame."""
    offset = (y * width + x) * 4
    return (pixels[offset], pixels[offset + 1], pixels[offset + 2])


@dataclass(frozen=True)
class _Frame:
    """One presented frame, reduced to its dimensions and a colour census."""

    index: int
    width: int
    height: int
    kind: str
    counts: Mapping[tuple[int, int, int], int]
    corners: Mapping[str, tuple[int, int, int]]

    @property
    def pixels(self) -> int:
        return self.width * self.height

    def count(self, colour: tuple[int, int, int]) -> int:
        return self.counts.get(colour, 0)


def _capture(
    core: Core,
    video: ModernGlVideoDriver,
    after_first_frame: Callable[[], None] | None = None,
) -> list[_Frame]:
    """
    Run ``core`` for :data:`_FRAME_COUNT` frames and return what the driver presented.

    ``refresh`` is wrapped rather than replaced,
    only so each frame can be labelled with the path it came in on;
    the real driver still does all the work.

    :param after_first_frame: Called once between the first and second frames, if given.
    """
    kinds: list[str] = []
    refresh = video.refresh

    def record(
        data: memoryview[int] | FrameBufferSpecial, width: int, height: int, pitch: int
    ) -> None:
        match data:
            case FrameBufferSpecial.HARDWARE:
                kinds.append("hardware")
            case FrameBufferSpecial.DUPE:
                kinds.append("duped")
            case _:
                kinds.append("software")
        refresh(data, width, height, pitch)

    video.refresh = record

    frames: list[_Frame] = []
    with Session(core, None, video=video) as session:
        for index in range(_FRAME_COUNT):
            if index == 1 and after_first_frame:
                after_first_frame()

            session.run()
            screenshot = video.screenshot()
            assert screenshot is not None, f"No frame to show after run #{index}"

            # The driver reads its framebuffer with four components
            # regardless of the pixel format it reports, so these bytes are RGBA.
            pixels = memoryview(screenshot.data).cast("B")
            assert len(pixels) == screenshot.width * screenshot.height * 4

            right = screenshot.width - 1
            bottom = screenshot.height - 1
            pixel = partial(_pixel_at, pixels, screenshot.width)

            frames.append(
                _Frame(
                    index=index,
                    width=screenshot.width,
                    height=screenshot.height,
                    kind=kinds[-1],
                    counts=Counter(
                        (pixels[i], pixels[i + 1], pixels[i + 2]) for i in range(0, len(pixels), 4)
                    ),
                    corners={
                        "top-left": pixel(0, 0),
                        "top-right": pixel(right, 0),
                        "bottom-left": pixel(0, bottom),
                        "bottom-right": pixel(right, bottom),
                    },
                )
            )

    return frames


@pytest.fixture(autouse=True)
def require_gl_context() -> None:
    """
    Skip when this machine can't create an OpenGL context at all.

    Checked up front so that a failure *inside* the driver
    is reported as a failure rather than mistaken for a missing GPU.
    """
    try:
        moderngl.create_context(standalone=True).release()
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"Couldn't create an OpenGL context: {exc}")


@pytest.fixture
def frames(load_core: SampleCoreLoader, require_gl_context: None) -> list[_Frame]:  # noqa: ARG001
    """Every frame ``hw_geometry_test`` presents through a stock driver."""
    return _capture(load_core("custom", "hw_geometry_test"), ModernGlVideoDriver())


def test_the_core_covers_both_paths_and_several_frame_sizes(frames: list[_Frame]) -> None:
    """
    The run exercises what the other tests in this module assume it does.

    Without this, a core that stopped resizing or stopped using one of its two
    paths would quietly turn every other test here into a weaker one.
    """
    assert {frame.kind for frame in frames} == {"hardware", "software"}
    assert len({(frame.width, frame.height) for frame in frames}) == _SIZE_COUNT


def test_no_frame_shows_texels_the_core_never_drew(frames: list[_Frame]) -> None:
    """
    No presented frame contains the sentinel colour.

    Regression test: the driver used to sample its entire render texture,
    which is sized for the core's *maximum* geometry,
    into a viewport sized for the core's *base* geometry.
    That shrank each frame by ``base / max`` and padded it
    with texels the core never rendered to.
    """
    offenders = {frame.index: frame.count(_SENTINEL) for frame in frames if frame.count(_SENTINEL)}
    assert not offenders, f"Frames showing texels the core never drew: {offenders}"


def test_every_frame_is_four_equal_quadrants(frames: list[_Frame]) -> None:
    """
    Each frame is exactly one quarter of each quadrant colour.

    This is the strong form of "the whole frame arrived, at the right scale":
    it fails if any part of the frame is missing, duplicated, or resampled.
    """
    for frame in frames:
        quarter = frame.pixels // 4
        census = {colour: frame.count(colour) for colour in _QUADRANTS}
        assert census == dict.fromkeys(_QUADRANTS, quarter), (
            f"Frame #{frame.index} ({frame.kind}, {frame.width}x{frame.height}) "
            f"is not four equal quadrants: {census}"
        )


def test_every_frame_comes_out_the_right_way_up(frames: list[_Frame]) -> None:
    """
    Each frame's quadrants land in the corners the core painted them in.

    Regression test: the driver used to turn every frame over as it drew it,
    then turn the readback over again only for cores that render in software,
    so a hardware frame came out upside down on screen
    and a software frame came out upside down in a screenshot.
    Which way up a frame sits depends on where it came from --
    a software frame arrives top row first even from a core that renders in
    hardware, and a hardware frame sits whichever way up the core said it would --
    so this checks both of the core's paths.

    Counting colours can't catch this, because a flip preserves the census.
    """
    for frame in frames:
        assert frame.corners == _CORNERS, (
            f"Frame #{frame.index} ({frame.kind}, {frame.width}x{frame.height}) "
            f"is not the right way up: {frame.corners}"
        )


@pytest.mark.parametrize(
    ("category", "name", "pixel_format"),
    [
        ("video", "software_rendering", PixelFormat.XRGB8888),
        ("input", "button_test", PixelFormat.RGB565),
        ("tests", "test_advanced", PixelFormat.RGB1555),
    ],
)
def test_software_cores_look_the_same_as_in_software(
    load_core: SampleCoreLoader, category: str, name: str, pixel_format: PixelFormat
) -> None:
    """
    A core that never asks for OpenGL gets the same picture as with :class:`.ArrayVideoDriver`.

    Regression test: the driver could only draw XRGB8888 frames.
    """
    core = load_core(category, name)
    shots: list[Screenshot] = []
    for driver in (ArrayVideoDriver(), ModernGlVideoDriver()):
        with Session(core, None, video={HardwareContext.NONE: lambda d=driver: d}) as session:
            for _ in range(3):
                session.run()

            shot = session.video.screenshot()
            assert shot is not None
            shots.append(shot)

    software, opengl = shots
    assert opengl.pixel_format == pixel_format
    assert opengl == software
    assert len(set(opengl.data.cast("I"))) > 1, "A flat frame proves little"


def test_a_cap_below_the_request_refuses_the_context(load_core: SampleCoreLoader) -> None:
    """
    A ``max_gl_version`` below what the core asks for makes ``SET_HW_RENDER`` fail.

    ``hw_geometry_test`` asks for a 3.3 core context
    and fails to load if the frontend won't provide it,
    which is how the refusal shows up here.
    """
    core = load_core("custom", "hw_geometry_test")
    with (
        pytest.raises(RuntimeError, match="Failed to load game"),
        Session(core, None, video=ModernGlVideoDriver(max_gl_version=(3, 2))),
    ):
        pass


def test_a_cap_at_the_request_changes_nothing(load_core: SampleCoreLoader) -> None:
    """A ``max_gl_version`` equal to the core's request lets it render as usual."""
    frames = _capture(
        load_core("custom", "hw_geometry_test"),
        ModernGlVideoDriver(max_gl_version=(3, 3)),
    )
    assert {frame.kind for frame in frames} == {"hardware", "software"}


def test_a_forced_version_is_what_the_core_gets(load_core: SampleCoreLoader) -> None:
    """
    ``gl_version`` decides the context that's created, not the core's request.

    Whether the platform honors an exact version request is up to its OpenGL implementation
    (some return the newest version they support instead),
    so this skips rather than fails when it doesn't.
    """
    video = ModernGlVideoDriver(gl_version=(3, 2))
    with Session(load_core("custom", "hw_geometry_test"), None, video=video) as session:
        session.run()

        assert video.context is not None
        if video.context.version_code != 320:
            pytest.skip(
                f"This OpenGL implementation returned {video.context.version_code} "
                "for a 3.2 request instead of honoring it exactly"
            )

        assert video.screenshot() is not None


def test_hardware_frames_pass_through_the_shader_in_their_entirety(
    load_core: SampleCoreLoader,
) -> None:
    """
    Every pixel of a resized hardware frame goes through the driver's shader.

    The hardware path blits the core's texture into the display framebuffer
    before drawing the screen quad over it,
    so a viewport that lags behind the frame size leaves *unshaded* pixels
    standing rather than blank ones.
    With the driver's stock pass-through shader the two are identical
    and the fault is invisible, which is why this test supplies its own.
    """
    frames = _capture(
        load_core("custom", "hw_geometry_test"),
        ModernGlVideoDriver(fragment_shader=_DROP_BLUE_FRAG),
    )
    hardware = [frame for frame in frames if frame.kind == "hardware"]
    assert hardware, "The core presented no hardware frames"

    for frame in hardware:
        quarter = frame.pixels // 4
        census = {colour: frame.count(colour) for colour in _SHADED_QUADRANTS}
        assert census == dict.fromkeys(_SHADED_QUADRANTS, quarter), (
            f"Frame #{frame.index} ({frame.width}x{frame.height}) "
            f"did not come out of the shader intact: {census}"
        )


@pytest.mark.parametrize("video_class", [ModernGlVideoDriver, MultiVideoDriver])
def test_a_shared_context_keeps_the_cores_state_from_the_driver(
    load_core: SampleCoreLoader, video_class: type[ModernGlVideoDriver | MultiVideoDriver]
) -> None:
    """
    A core that asks for a shared context gets one of its own, and draws with it.

    ``hw_shared_context_test`` leaves on state that would blank the driver's frames,
    and fills its own with red if the driver turns any of that state off.
    """
    core = load_core("custom", "hw_shared_context_test")
    with Session(core, None, video=video_class()) as session:
        for index in range(4):
            if index == 2:
                session.video.reinit()

            session.run()
            screenshot = session.video.screenshot()
            assert screenshot is not None
            pixels = bytes(screenshot.data)
            assert pixels == bytes((0, 255, 0, 255)) * (screenshot.width * screenshot.height), (
                f"Frame #{index} isn't all green; it begins with {tuple(pixels[:4])}"
            )


def test_a_shared_context_is_left_current_between_frames(load_core: SampleCoreLoader) -> None:
    """The core's state stays in its context, which is current whenever the driver isn't."""
    video = ModernGlVideoDriver()
    with Session(load_core("custom", "hw_shared_context_test"), None, video=video) as session:
        session.run()
        video.screenshot()

        assert is_culling_faces()
        assert video.context is not None
        with video.context:
            assert not is_culling_faces()


@pytest.mark.parametrize("context_type", [HardwareContext.OPENGL, HardwareContext.OPENGL_CORE])
@pytest.mark.parametrize("shared", [False, True])
def test_the_callbacks_run_in_the_cores_context(
    load_core: SampleCoreLoader, context_type: HardwareContext, shared: bool
) -> None:
    contexts: list[int | None] = []
    callback = retro_hw_context_reset_t(lambda: contexts.append(get_current_context()))
    video = ModernGlVideoDriver()
    with Session(load_core("custom", "video_query_test"), None, video=video):
        video.shared_context = shared
        video.set_context(
            retro_hw_render_callback(
                context_type=context_type,
                context_reset=callback,
                context_destroy=callback,
                version_major=3,
                version_minor=3,
            )
        )
        video.reinit()
        assert video.context is not None
        with video.context:
            drivers_context = get_current_context()

    reset, destroy = contexts
    assert reset == destroy
    assert (reset != drivers_context) == shared


@pytest.mark.parametrize("shared", [False, True])
def test_collecting_one_driver_leaves_another_working(
    load_core: SampleCoreLoader, shared: bool
) -> None:
    """
    Garbage-collecting a driver doesn't disturb another one mid-session.

    Regression test: a collected driver's objects used to be released
    from whichever context was current,
    deleting any of the other driver's objects that shared their names.
    Releasing its own context then left no context current at all,
    so the other driver hung the next time it checked for OpenGL errors.
    """
    core = load_core("custom", "hw_geometry_test")
    # Kept alive until collect() runs,
    # so the collector can't free it before the second driver's session starts.
    garbage = [ModernGlVideoDriver()]
    _capture(core, garbage[0])
    # The session released the core's context, so give the driver another
    garbage[0].shared_context = shared
    garbage[0].set_context(
        retro_hw_render_callback(
            context_type=HardwareContext.OPENGL_CORE, version_major=3, version_minor=3
        )
    )
    garbage[0].reinit()
    collected = weakref.ref(garbage[0])

    def collect() -> None:
        context = get_current_context()
        garbage.clear()
        gc.collect()
        assert collected() is None, "Expected the first driver to be collected"
        assert get_current_context() == context, "Collecting a driver changed the current context"

    other = ModernGlVideoDriver()
    other.shared_context = shared
    for frame in _capture(core, other, after_first_frame=collect):
        quarter = frame.pixels // 4
        census = {colour: frame.count(colour) for colour in _QUADRANTS}
        assert census == dict.fromkeys(_QUADRANTS, quarter), (
            f"Frame #{frame.index} ({frame.kind}, {frame.width}x{frame.height}) "
            f"is not four equal quadrants: {census}"
        )


@pytest.mark.parametrize("gives_up", [False, True])
def test_leaving_the_session_destroys_the_context(
    load_core: SampleCoreLoader, gives_up: bool
) -> None:
    """
    The core hears about it even if it asked to stop using OpenGL,
    as its context lasts until the driver is next reinitialized.
    """
    log: list[str] = []
    reset = retro_hw_context_reset_t(lambda: log.append("reset"))
    destroy = retro_hw_context_reset_t(lambda: log.append("destroy"))
    core = load_core("custom", "video_query_test")
    with Session(core, None, video=ModernGlVideoDriver) as session:
        session.video.set_context(
            retro_hw_render_callback(
                context_type=HardwareContext.OPENGL_CORE,
                context_reset=reset,
                context_destroy=destroy,
                version_major=3,
                version_minor=3,
            )
        )
        session.video.reinit()
        if gives_up:
            session.video.set_context(retro_hw_render_callback(context_type=HardwareContext.NONE))

        assert log == ["reset"]

    assert log == ["reset", "destroy"]


def test_a_driver_alive_at_exit_is_released_quietly(load_core: SampleCoreLoader) -> None:
    """
    A driver that's still alive when Python exits is released without an error.

    Regression test: the driver's finalizer used to be the first code
    to load the function that identifies the current OpenGL context.
    Loading it imports modules, which fails once Python is shutting down,
    so a driver kept in a script's global printed a traceback at exit.
    The exit code stayed 0, so only stderr shows the failure.
    """
    load_core("custom", "hw_geometry_test")  # Skips if the script couldn't load it either
    result = subprocess.run(
        [sys.executable, "-c", _KEEP_A_DRIVER_UNTIL_EXIT], capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    assert "Exception ignored" not in result.stderr, result.stderr


def test_sessions_in_windows(load_core: SampleCoreLoader) -> None:
    """
    Window-backed drivers can be used one after another in a process.

    Regression test: windows were never closed, which hung the next one on Windows;
    screenshots read the back buffer after the swap;
    and tearing down a window after any other driver had run failed.
    On macOS, each frame raised ``GL_INVALID_ENUM``,
    and Python 3.14 printed an exception if a window was still open at exit.
    """
    pytest.importorskip("moderngl_window")
    load_core("custom", "hw_geometry_test")  # Skips if the script couldn't load it either
    result = subprocess.run(
        [sys.executable, "-c", _SESSIONS_IN_WINDOWS], capture_output=True, text=True, timeout=60
    )
    assert result.returncode == 0, result.stderr
    assert "Exception ignored" not in result.stderr, result.stderr
