"""Unit tests for :class:`ArrayVideoDriver`'s frame buffer and screenshots."""

from __future__ import annotations

import pytest

from libretro.api import retro_game_geometry, retro_system_av_info, retro_system_timing
from libretro.api.video import PixelFormat, Rotation
from libretro.drivers import ArrayVideoDriver, FrameBufferSpecial

WIDTH = 4
HEIGHT = 2
PITCH = WIDTH * 4


def av_info(width: int, height: int) -> retro_system_av_info:
    geometry = retro_game_geometry(
        base_width=width, base_height=height, max_width=width, max_height=height
    )
    return retro_system_av_info(geometry, retro_system_timing(fps=60.0, sample_rate=44100))


def xrgb8888_frame(width: int, height: int) -> bytes:
    """Return a frame with distinct pixels, stored as blue, green, red, and an unused byte."""
    return bytes(
        channel for i in range(width * height) for channel in (3 * i, 3 * i + 1, 3 * i + 2, 0)
    )


def rgba(frame: bytes) -> bytes:
    """Return the RGBA pixels that :meth:`.ArrayVideoDriver.screenshot` makes from a frame."""
    return bytes(
        channel
        for i in range(0, len(frame), 4)
        for channel in (frame[i + 2], frame[i + 1], frame[i], 255)
    )


@pytest.fixture
def video() -> ArrayVideoDriver:
    driver = ArrayVideoDriver()
    driver.pixel_format = PixelFormat.XRGB8888
    return driver


def test_reinit_allocates_a_black_frame(video: ArrayVideoDriver) -> None:
    """Setting the AV info reinitializes the driver with a zero-filled frame buffer."""
    video.system_av_info = av_info(WIDTH, HEIGHT)
    assert not video.needs_reinit

    video.refresh(FrameBufferSpecial.DUPE, WIDTH, HEIGHT, PITCH)

    screenshot = video.screenshot()
    assert screenshot is not None
    assert bytes(screenshot.data) == bytes((0, 0, 0, 255)) * WIDTH * HEIGHT


def test_a_larger_frame_grows_the_buffer(video: ArrayVideoDriver) -> None:
    """A frame larger than the AV info's maximum geometry replaces the buffer."""
    video.system_av_info = av_info(1, 1)
    frame = xrgb8888_frame(WIDTH, HEIGHT)

    video.refresh(memoryview(frame), WIDTH, HEIGHT, PITCH)

    screenshot = video.screenshot()
    assert screenshot is not None
    assert (screenshot.width, screenshot.height) == (WIDTH, HEIGHT)
    assert bytes(screenshot.data) == rgba(frame)


@pytest.mark.parametrize("pitch", [PITCH, 0])
def test_a_duplicate_keeps_the_last_frame(video: ArrayVideoDriver, pitch: int) -> None:
    """A duplicate has no rows, so the core may leave out their pitch."""
    video.system_av_info = av_info(WIDTH, HEIGHT)
    frame = xrgb8888_frame(WIDTH, HEIGHT)
    video.refresh(memoryview(frame), WIDTH, HEIGHT, PITCH)

    video.refresh(FrameBufferSpecial.DUPE, WIDTH, HEIGHT, pitch)

    screenshot = video.screenshot()
    assert screenshot is not None
    assert bytes(screenshot.data) == rgba(frame)


def test_a_hardware_frame_keeps_the_last_frame(video: ArrayVideoDriver) -> None:
    video.system_av_info = av_info(WIDTH, HEIGHT)
    frame = xrgb8888_frame(WIDTH, HEIGHT)
    video.refresh(memoryview(frame), WIDTH, HEIGHT, PITCH)

    with pytest.warns(UserWarning, match="RETRO_HW_FRAME_BUFFER_VALID"):
        video.refresh(FrameBufferSpecial.HARDWARE, WIDTH, HEIGHT, 0)

    screenshot = video.screenshot()
    assert screenshot is not None
    assert bytes(screenshot.data) == rgba(frame)


@pytest.mark.parametrize(
    ("width", "height"), [(WIDTH * 2, HEIGHT * 2), (WIDTH, HEIGHT), (WIDTH // 2, HEIGHT // 2)]
)
def test_new_av_info_discards_the_last_frame(
    video: ArrayVideoDriver, width: int, height: int
) -> None:
    video.system_av_info = av_info(WIDTH, HEIGHT)
    video.refresh(memoryview(xrgb8888_frame(WIDTH, HEIGHT)), WIDTH, HEIGHT, PITCH)

    video.system_av_info = av_info(width, height)
    assert video.screenshot() is None

    video.refresh(FrameBufferSpecial.DUPE, width, height, 0)
    screenshot = video.screenshot()
    assert screenshot is not None
    assert bytes(screenshot.data) == bytes((0, 0, 0, 255)) * width * height


def test_a_new_pixel_format_discards_the_last_frame(video: ArrayVideoDriver) -> None:
    video.system_av_info = av_info(WIDTH, HEIGHT)
    video.pixel_format = PixelFormat.RGB565
    video.refresh(memoryview(b"\xff\xff" * WIDTH * HEIGHT), WIDTH, HEIGHT, WIDTH * 2)

    video.pixel_format = PixelFormat.XRGB8888
    assert video.screenshot() is None

    assert video.needs_reinit
    video.reinit()
    video.refresh(FrameBufferSpecial.DUPE, WIDTH, HEIGHT, 0)
    screenshot = video.screenshot()
    assert screenshot is not None
    assert bytes(screenshot.data) == bytes((0, 0, 0, 255)) * WIDTH * HEIGHT


@pytest.mark.parametrize("rotation", Rotation)
def test_screenshots_are_rotated(video: ArrayVideoDriver, rotation: Rotation) -> None:
    video.system_av_info = av_info(WIDTH, HEIGHT)
    video.rotation = rotation
    frame = xrgb8888_frame(WIDTH, HEIGHT)
    video.refresh(memoryview(frame), WIDTH, HEIGHT, PITCH)

    pixels = rgba(frame)
    rows = [
        [pixels[(y * WIDTH + x) * 4 :][:4] for x in range(WIDTH)]  # Top row first
        for y in range(HEIGHT)
    ]
    for _ in range(rotation):  # Turn it counter-clockwise by 90 degrees
        rows = [list(column) for column in zip(*rows)][::-1]

    screenshot = video.screenshot()
    assert screenshot is not None
    assert (screenshot.width, screenshot.height) == (len(rows[0]), len(rows))
    assert bytes(screenshot.data) == b"".join(pixel for row in rows for pixel in row)


def test_screenshots_need_rows_that_fit_the_format(video: ArrayVideoDriver) -> None:
    """A core that asks for XRGB8888 but sends 16-bit pixels has a bug, so don't hide it."""
    video.system_av_info = av_info(WIDTH, HEIGHT)
    video.refresh(memoryview(bytes(WIDTH * 2 * HEIGHT)), WIDTH, HEIGHT, WIDTH * 2)

    with pytest.raises(ValueError, match="XRGB8888"):
        video.screenshot()


def test_the_first_frame_is_kept_without_reinit(video: ArrayVideoDriver) -> None:
    """A frame that arrives before any AV info is stored, not just used to size the buffer."""
    frame = xrgb8888_frame(WIDTH, HEIGHT)

    video.refresh(memoryview(frame), WIDTH, HEIGHT, PITCH)

    screenshot = video.screenshot()
    assert screenshot is not None
    assert bytes(screenshot.data) == rgba(frame)
