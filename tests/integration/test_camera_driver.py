"""
Integration tests for the camera driver against the ``camera_test`` sample core.

``camera_test`` logs what happens to it as space-separated events
and keeps a copy of the last frame it received;
see ``cores/custom/camera_test/camera_test.c`` for both formats.
"""

from __future__ import annotations

import itertools
import sys
import warnings
from collections.abc import Iterator
from ctypes import POINTER, addressof, c_char_p, c_uint8, cast
from typing import TYPE_CHECKING

import pytest

from libretro.api import (
    RETRO_MEMORY_SYSTEM_RAM,
    RETRO_MEMORY_VIDEO_RAM,
    CameraPlanarFlags,
    retro_camera_planar_frame,
)
from libretro.session import Session

from .conftest import SampleCoreLoader

if TYPE_CHECKING:
    from PIL import Image

    from libretro.core import Core
    from libretro.drivers.camera.pillow import PillowCameraDriver
else:
    Image = pytest.importorskip("PIL.Image")
    PillowCameraDriver = pytest.importorskip("libretro.drivers.camera.pillow").PillowCameraDriver

XRGB8888 = "BGRX" if sys.byteorder == "little" else "XRGB"

SIZE = (64, 48)
"""The frame size that ``camera_test`` asks for."""

RAW_FRAME = "raw:64x48/256"
"""A 64x48 raw framebuffer frame with a pitch of 256 bytes."""

PLANAR_FRAME = "planar:64x48/64,32,32/1/0/1"
"""A 64x48 I420 frame: strides 64, 32, and 32; chroma step 1; no rotation; full range."""


def _log(core: Core) -> str:
    ram = core.get_memory(RETRO_MEMORY_SYSTEM_RAM)
    assert ram is not None
    return bytes(ram).split(b"\0", 1)[0].decode()


def _last_frame(core: Core, size: int) -> bytes:
    vram = core.get_memory(RETRO_MEMORY_VIDEO_RAM)
    assert vram is not None
    return bytes(vram[:size])


def _gradient(width: int, height: int) -> Image.Image:
    pixels = bytes(
        channel
        for y in range(height)
        for x in range(width)
        for channel in (x * 16 % 256, y * 16 % 256, (x + y) * 8 % 256)
    )
    return Image.frombytes("RGB", (width, height), pixels)


def _i420(image: Image.Image) -> bytes:
    y, cb, cr = image.convert("YCbCr").split()
    return y.tobytes() + cb.reduce(2).tobytes() + cr.reduce(2).tobytes()


def _numbered_frames() -> Iterator[tuple[bytes, int, int, int]]:
    """Yield raw frames whose widths count up from 1, so the log shows which one arrived."""
    for n in itertools.count(1):
        yield bytes(4 * n), n, 1, 4 * n


@pytest.mark.parametrize(
    ("frames", "event"),
    [("raw", RAW_FRAME), ("planar", PLANAR_FRAME), ("both", PLANAR_FRAME)],
)
def test_core_gets_images_in_the_format_it_asked_for(
    load_core: SampleCoreLoader, frames: str, event: str
) -> None:
    core = load_core("custom", "camera_test")
    image = _gradient(16, 12)
    driver = PillowCameraDriver(itertools.repeat(image))
    with Session(core, None, camera=driver, options={"camera_test_frames": frames}) as session:
        for _ in range(3):
            session.run()

    assert _log(core) == (
        "init load interface:1 initialized "
        f"run start:1 {event} run {event} run "
        "unload stop deinitialized deinit"
    )
    scaled = image.resize(SIZE)
    expected = scaled.tobytes("raw", XRGB8888) if event == RAW_FRAME else _i420(scaled)
    assert _last_frame(core, len(expected)) == expected


def test_core_that_asks_for_opengl_frames_cant_start_the_camera(
    load_core: SampleCoreLoader,
) -> None:
    core = load_core("custom", "camera_test")
    driver = PillowCameraDriver(itertools.repeat(_gradient(16, 12)))
    with Session(core, None, camera=driver, options={"camera_test_frames": "opengl"}) as session:
        for _ in range(2):
            session.run()

        assert not driver.started

    assert (
        _log(core)
        == "init load interface:1 initialized run start:0 run unload deinitialized deinit"
    )


def test_camera_takes_no_items_while_off(load_core: SampleCoreLoader) -> None:
    core = load_core("custom", "camera_test")
    with Session(core, None, camera=PillowCameraDriver(_numbered_frames())) as session:
        for _ in range(3):
            session.run()

        session.options.variables["camera_test_camera"] = "off"
        for _ in range(2):
            session.run()

        session.options.variables["camera_test_camera"] = "on"
        for _ in range(2):
            session.run()

    assert _log(core) == (
        "init load interface:1 initialized "
        "run start:1 raw:1x1/4 run raw:2x1/8 run "
        # The session polls the camera before retro_run, which is where the core stops it
        "raw:3x1/12 run stop run "
        "run start:1 raw:4x1/16 run "
        "unload stop deinitialized deinit"
    )


def test_session_stops_a_camera_the_core_left_on(load_core: SampleCoreLoader) -> None:
    core = load_core("custom", "camera_test")
    driver = PillowCameraDriver(itertools.repeat(None))
    with pytest.warns(UserWarning, match="didn't stop its camera"):
        with Session(core, None, camera=driver, options={"camera_test_stop": "never"}) as session:
            session.run()

    assert not driver.started
    assert _log(core).endswith("run start:1 unload deinitialized deinit")


@pytest.mark.parametrize(
    ("stop", "ending"),
    [
        ("unload_game", "unload stop deinitialized deinit"),
        ("deinit", "unload deinitialized deinit stop"),
    ],
)
def test_core_that_stops_its_camera_gets_no_warning(
    load_core: SampleCoreLoader, stop: str, ending: str
) -> None:
    core = load_core("custom", "camera_test")
    driver = PillowCameraDriver(itertools.repeat(None))
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        with Session(core, None, camera=driver, options={"camera_test_stop": stop}) as session:
            session.run()

    assert [str(w.message) for w in caught if "camera" in str(w.message)] == []
    assert not driver.started
    assert _log(core).endswith(f"run start:1 {ending}")


def test_core_can_register_its_camera_again_on_reset(load_core: SampleCoreLoader) -> None:
    core = load_core("custom", "camera_test")
    driver = PillowCameraDriver(_numbered_frames())
    with Session(core, None, camera=driver) as session:
        session.run()
        session.run()
        session.reset()
        session.run()

        assert driver.started

    assert _log(core) == (
        "init load interface:1 initialized "
        "run start:1 raw:1x1/4 run "
        "reset interface:1 raw:2x1/8 run "
        "unload stop deinitialized deinit"
    )


def test_core_gets_no_camera_without_a_camera_driver(load_core: SampleCoreLoader) -> None:
    core = load_core("custom", "camera_test")
    with Session(core, None) as session:
        session.run()

    assert _log(core) == "init load interface:0 run unload deinit"


def test_planar_frame_reaches_the_core_as_is(load_core: SampleCoreLoader) -> None:
    core = load_core("custom", "camera_test")
    # NV12: 4x2 luma, then one buffer of interleaved Cb and Cr samples
    y, uv = bytes(range(8)), bytes([10, 20, 11, 21])
    luma = cast(c_char_p(y), POINTER(c_uint8))
    chroma = cast(c_char_p(uv), POINTER(c_uint8))
    frame = retro_camera_planar_frame(
        planes=(luma, chroma, cast(addressof(chroma.contents) + 1, POINTER(c_uint8))),
        strides=(4, 4, 4),
        chroma_step=2,
        width=4,
        height=2,
        rotation=90,
        flags=CameraPlanarFlags.BT709,
    )
    driver = PillowCameraDriver([frame])
    with Session(core, None, camera=driver, options={"camera_test_frames": "planar"}) as session:
        session.run()
        session.run()

    assert "run start:1 planar:4x2/4,4,4/2/90/2 run" in _log(core)
    assert _last_frame(core, 12) == y + bytes([10, 11]) + bytes([20, 21])


def test_odd_sized_image_reaches_a_planar_core(load_core: SampleCoreLoader) -> None:
    core = load_core("custom", "camera_test")
    image = _gradient(5, 3)
    driver = PillowCameraDriver([image], scale=False)
    with Session(core, None, camera=driver, options={"camera_test_frames": "planar"}) as session:
        session.run()
        session.run()

    assert "run start:1 planar:5x3/5,3,3/1/0/1 run" in _log(core)
    assert _last_frame(core, 27) == _i420(image)
