"""
Integration tests for the software frames of ``pixel_format_test``.

That core asks for XRGB8888, RGB565, and RGB1555 in turn, for 30 frames each,
and draws red, green, blue, and white quadrants
in whichever format the frontend last accepted.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

import pytest

from libretro.api.video import PixelFormat
from libretro.drivers import ArrayVideoDriver, Screenshot, VideoDriver
from libretro.session import Session

from .conftest import SampleCoreLoader

if TYPE_CHECKING:
    from libretro.core import Core

_WIDTH, _HEIGHT = 256, 224
_FRAMES_PER_FORMAT = 30

_RED = b"\xff\x00\x00\xff"
_GREEN = b"\x00\xff\x00\xff"
_BLUE = b"\x00\x00\xff\xff"
_WHITE = b"\xff\xff\xff\xff"

_TOP_ROW = _RED * (_WIDTH // 2) + _GREEN * (_WIDTH // 2)
_BOTTOM_ROW = _BLUE * (_WIDTH // 2) + _WHITE * (_WIDTH // 2)
_PICTURE = _TOP_ROW * (_HEIGHT // 2) + _BOTTOM_ROW * (_HEIGHT // 2)


def _moderngl() -> VideoDriver:
    pytest.importorskip("moderngl")
    from libretro.drivers.video.opengl.moderngl import ModernGlVideoDriver

    return ModernGlVideoDriver()


def _vulkan() -> VideoDriver:
    from libretro.drivers.video.vulkan import VulkanVideoDriver

    return VulkanVideoDriver()


def _screenshots(core: Core, driver: VideoDriver) -> list[Screenshot]:
    """Screenshot the first frame after each of the core's format requests."""
    shots: list[Screenshot] = []
    with Session(core, None, video=driver) as session:
        for frame in range(2 * _FRAMES_PER_FORMAT + 1):
            session.run()
            if frame % _FRAMES_PER_FORMAT == 0:
                # The core rotates too, but ModernGlVideoDriver doesn't apply it
                shot = driver.screenshot(prerotate=False)
                assert shot is not None, f"No screenshot of frame #{frame}"
                shots.append(shot)

    return shots


def _assert_pictures(shots: list[Screenshot], formats: list[PixelFormat]) -> None:
    """Check that each screenshot shows the whole picture, drawn from its format."""
    for shot, pixel_format in zip(shots, formats, strict=True):
        assert shot.pixel_format == pixel_format
        assert (shot.width, shot.height) == (_WIDTH, _HEIGHT)
        assert bytes(shot.data) == _PICTURE, pixel_format.name


@pytest.mark.parametrize(
    "make_driver",
    [
        pytest.param(ArrayVideoDriver, id="array"),
        pytest.param(
            _moderngl,
            id="moderngl",
            marks=[pytest.mark.opengl, pytest.mark.isolated(group="pixel-format-moderngl")],
        ),
        pytest.param(
            _vulkan,
            id="vulkan",
            marks=[pytest.mark.vulkan, pytest.mark.isolated(group="pixel-format-vulkan")],
        ),
    ],
)
def test_frames_arrive_in_each_format(
    load_core: SampleCoreLoader, make_driver: Callable[[], VideoDriver]
) -> None:
    """Every format reaches the screen with the same colors in the same places."""
    core = load_core("custom", "pixel_format_test")

    _assert_pictures(
        _screenshots(core, make_driver()),
        [PixelFormat.XRGB8888, PixelFormat.RGB565, PixelFormat.RGB1555],
    )


@pytest.mark.parametrize(
    ("accepted", "sent"),
    [
        pytest.param(
            [PixelFormat.RGB565, PixelFormat.RGB1555],
            [PixelFormat.RGB565, PixelFormat.RGB565, PixelFormat.RGB1555],
            id="no-xrgb8888",
        ),
        pytest.param([PixelFormat.XRGB8888], [PixelFormat.XRGB8888] * 3, id="only-xrgb8888"),
        pytest.param([PixelFormat.RGB1555], [PixelFormat.RGB1555] * 3, id="only-rgb1555"),
    ],
)
def test_refused_formats_are_not_sent(
    load_core: SampleCoreLoader, accepted: list[PixelFormat], sent: list[PixelFormat]
) -> None:
    """The core keeps to the last format that the frontend accepted."""
    core = load_core("custom", "pixel_format_test")

    _assert_pictures(_screenshots(core, ArrayVideoDriver(pixel_formats=accepted)), sent)
