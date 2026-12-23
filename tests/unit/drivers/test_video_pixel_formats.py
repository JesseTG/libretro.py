"""Unit tests for the pixel formats that each video driver accepts and draws."""

from __future__ import annotations

from collections.abc import Callable
from ctypes import c_int
from sys import byteorder
from typing import TYPE_CHECKING, Any, cast

import pytest

from libretro.api import (
    EnvironmentCall,
    HardwareContext,
    PixelFormat,
    retro_game_geometry,
    retro_system_av_info,
    retro_system_timing,
)
from libretro.drivers import ArrayVideoDriver, MultiVideoDriver, VideoDriver
from libretro.error import UnsupportedEnvCall

from .video_stand_ins import composite, env_call

if TYPE_CHECKING:
    from libretro.drivers.video.opengl.moderngl import ModernGlVideoDriver
    from libretro.drivers.video.vulkan import VulkanVideoDriver

WIDTH, HEIGHT = 4, 2
AV_INFO = retro_system_av_info(
    retro_game_geometry(WIDTH, HEIGHT, WIDTH, HEIGHT), retro_system_timing(60, 44100)
)

BLACK, WHITE = "000000", "ffffff"
RED, GREEN, BLUE = "ff0000", "00ff00", "0000ff"

FRAMES: dict[PixelFormat, list[tuple[int, str]]] = {
    PixelFormat.RGB1555: [
        (0x0000, BLACK),
        (0x7FFF, WHITE),
        (0x7C00, RED),
        (0x03E0, GREEN),
        (0x001F, BLUE),
        (0x4210, "848484"),  # 16 of 31
        (0x0421, "080808"),
        (0x0443, "081018"),
    ],
    PixelFormat.XRGB8888: [
        (0x00000000, BLACK),
        (0x00FFFFFF, WHITE),
        (0x00FF0000, RED),
        (0x0000FF00, GREEN),
        (0x000000FF, BLUE),
        (0x00808080, "808080"),
        (0xFF000000, BLACK),  # The high byte is ignored
        (0xFF123456, "123456"),
    ],
    PixelFormat.RGB565: [
        (0x0000, BLACK),
        (0xFFFF, WHITE),
        (0xF800, RED),
        (0x07E0, GREEN),
        (0x001F, BLUE),
        (0x8410, "848284"),  # Green is 32 of 63
        (0x0821, "080408"),
        (0x0843, "080818"),
    ],
    PixelFormat.XRGB2101010: [
        (0x00000000, BLACK),
        (0x3FFFFFFF, WHITE),
        (0x3FF00000, RED),
        (0x000FFC00, GREEN),
        (0x000003FF, BLUE),
        (0x20080200, "808080"),  # 512 of 1023
        (0xC0300C03, BLACK),  # The high bits are ignored, and the low ones are too fine
        (0x04834158, "123456"),
    ],
}
"""A frame in each format, and its pixels as RGB."""


def _frame(format: PixelFormat, padding: int = 0) -> tuple[memoryview[int], int]:
    """
    Return the frame for a format, and its pitch.

    :param padding: The number of bytes to add after each row.
    """
    size = format.bytes_per_pixel
    pixels = b"".join(pixel.to_bytes(size, byteorder) for pixel, _ in FRAMES[format])
    rows = (pixels[start:][: WIDTH * size] for start in range(0, len(pixels), WIDTH * size))
    return memoryview(b"".join(row + b"\xaa" * padding for row in rows)), WIDTH * size + padding


def _screenshot(format: PixelFormat) -> str:
    """Return what the frame for a format looks like in a screenshot."""
    return " ".join(rgb + "ff" for _, rgb in FRAMES[format])


def _draw(driver: VideoDriver, frame: memoryview[int], pitch: int) -> str:
    """Draw a frame, and return its screenshot."""
    driver.refresh(frame, WIDTH, HEIGHT, pitch)
    shot = driver.screenshot()
    assert shot is not None
    return bytes(shot.data).hex(" ", -4)


def _moderngl(**kwargs: Any) -> ModernGlVideoDriver:
    pytest.importorskip("moderngl")
    from libretro.drivers.video.opengl.moderngl import ModernGlVideoDriver

    return ModernGlVideoDriver(**kwargs)


def _vulkan(**kwargs: Any) -> VulkanVideoDriver:
    from libretro.drivers.video.vulkan import VulkanVideoDriver

    return VulkanVideoDriver(**kwargs)


type Make = Callable[..., VideoDriver]

each_driver = pytest.mark.parametrize(
    "make",
    [
        pytest.param(ArrayVideoDriver, id="array"),
        pytest.param(
            _moderngl,
            id="moderngl",
            marks=[pytest.mark.opengl, pytest.mark.isolated(group="formats-moderngl")],
        ),
        pytest.param(
            _vulkan,
            id="vulkan",
            marks=[pytest.mark.vulkan, pytest.mark.isolated(group="formats-vulkan")],
        ),
    ],
)


@each_driver
@pytest.mark.parametrize("padding", [0, 4], ids=["packed", "padded"])
@pytest.mark.parametrize("format", FRAMES)
def test_sdr_frames_are_drawn(make: Make, format: PixelFormat, padding: int) -> None:
    driver = make()
    assert env_call(composite(driver), EnvironmentCall.SET_PIXEL_FORMAT, c_int(format))
    driver.system_av_info = AV_INFO

    frame, pitch = _frame(format, padding)
    blank = memoryview(bytes(len(frame)))
    assert _draw(driver, blank, pitch) != _screenshot(format)
    assert _draw(driver, frame, pitch) == _screenshot(format)


@each_driver
def test_the_core_may_change_formats(make: Make) -> None:
    driver = make()
    driver.system_av_info = AV_INFO

    for format in FRAMES:
        driver.pixel_format = format
        assert _draw(driver, *_frame(format)) == _screenshot(format)


@pytest.mark.parametrize(
    "format", [PixelFormat.HDR10_2101010, PixelFormat.SCRGB_RGBA16F, 99, -1, 0x7FFFFFFF]
)
@each_driver
def test_other_formats_are_refused(make: Make, format: int) -> None:
    driver = make()
    assert driver.supported_pixel_formats == FRAMES.keys()

    env = composite(driver)
    assert env_call(env, EnvironmentCall.SET_PIXEL_FORMAT, c_int(PixelFormat.XRGB8888))
    assert not env_call(env, EnvironmentCall.SET_PIXEL_FORMAT, c_int(format))
    assert driver.pixel_format == PixelFormat.XRGB8888


@each_driver
def test_tests_can_take_formats_away(make: Make) -> None:
    driver = make(pixel_formats=[PixelFormat.XRGB8888])
    assert driver.supported_pixel_formats == {PixelFormat.XRGB8888}

    env = composite(driver)
    assert env_call(env, EnvironmentCall.SET_PIXEL_FORMAT, c_int(PixelFormat.XRGB8888))
    assert not env_call(env, EnvironmentCall.SET_PIXEL_FORMAT, c_int(PixelFormat.RGB565))
    with pytest.raises(UnsupportedEnvCall):
        driver.pixel_format = PixelFormat.RGB565

    assert driver.pixel_format == PixelFormat.XRGB8888


@each_driver
def test_the_default_format_is_always_drawn(make: Make) -> None:
    """A core that never asks for a format gets RGB1555 from any frontend."""
    driver = make(pixel_formats=())
    env = composite(driver)
    assert not env_call(env, EnvironmentCall.SET_PIXEL_FORMAT, c_int(PixelFormat.RGB1555))

    driver.system_av_info = AV_INFO
    assert _draw(driver, *_frame(PixelFormat.RGB1555)) == _screenshot(PixelFormat.RGB1555)


@pytest.mark.parametrize(
    ("formats", "error"),
    [
        pytest.param([PixelFormat.RGB565, PixelFormat.HDR10_2101010], ValueError, id="undrawable"),
        pytest.param([1], TypeError, id="int"),
        pytest.param(PixelFormat.XRGB8888, TypeError, id="just-one"),
    ],
)
@each_driver
def test_drivers_only_accept_formats_they_can_draw(
    make: Make, formats: Any, error: type[Exception]
) -> None:
    with pytest.raises(error):
        make(pixel_formats=formats)


@each_driver
def test_pixel_format_must_be_a_pixel_format(make: Make) -> None:
    with pytest.raises(TypeError):
        make().pixel_format = cast(Any, 1)


def test_multi_supports_what_its_driver_does() -> None:
    array = ArrayVideoDriver(pixel_formats=[PixelFormat.RGB565])
    multi = MultiVideoDriver({HardwareContext.NONE: lambda: array})
    assert multi.supported_pixel_formats == {PixelFormat.RGB565}

    env = composite(multi)
    assert env_call(env, EnvironmentCall.SET_PIXEL_FORMAT, c_int(PixelFormat.RGB565))
    assert not env_call(env, EnvironmentCall.SET_PIXEL_FORMAT, c_int(PixelFormat.XRGB8888))
    assert multi.pixel_format == PixelFormat.RGB565
