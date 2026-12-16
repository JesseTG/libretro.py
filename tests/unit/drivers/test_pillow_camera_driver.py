"""Unit tests for :class:`.PillowCameraDriver`."""

from __future__ import annotations

import subprocess
import sys
import warnings
from collections.abc import Iterable
from ctypes import POINTER, addressof, c_char_p, c_uint8, c_uint32, cast, string_at
from dataclasses import dataclass
from typing import TYPE_CHECKING

import pytest

from libretro.api import (
    CameraCapabilityFlags,
    CameraPlanarFlags,
    retro_camera_frame_planar_t,
    retro_camera_frame_raw_framebuffer_t,
    retro_camera_planar_frame,
)
from libretro.ctypes import TypedPointer
from libretro.drivers import (
    CameraDriver,
    OpenGlCameraDriver,
    PlanarCameraDriver,
    RawFramebufferCameraDriver,
)

if TYPE_CHECKING:
    from PIL import Image

    from libretro.drivers.camera.pillow import PillowCameraDriver, PillowCameraFrame
else:
    Image = pytest.importorskip("PIL.Image")
    PillowCameraDriver = pytest.importorskip("libretro.drivers.camera.pillow").PillowCameraDriver

RAW = CameraCapabilityFlags.RAW_FRAMEBUFFER
PLANAR = CameraCapabilityFlags.PLANAR
OPENGL = CameraCapabilityFlags.OPENGL_TEXTURE
XRGB8888 = "BGRX" if sys.byteorder == "little" else "XRGB"


@dataclass(frozen=True)
class RawFrame:
    """What a core's raw framebuffer callback received."""

    pixels: bytes
    width: int
    height: int
    pitch: int


@dataclass(frozen=True)
class PlanarFrame:
    """What a core's planar callback received."""

    address: int
    width: int
    height: int
    strides: tuple[int, ...]
    chroma_step: int
    rotation: int
    flags: int
    y: bytes
    cb: bytes
    cr: bytes


class FakeCore:
    """Stands in for a core's frame callbacks and records what reaches them."""

    def __init__(self) -> None:
        self.frames: list[RawFrame | PlanarFrame] = []
        self.raw = retro_camera_frame_raw_framebuffer_t(self._on_raw)
        self.planar = retro_camera_frame_planar_t(self._on_planar)

    def _on_raw(self, buffer: TypedPointer[c_uint32], width: int, height: int, pitch: int) -> None:
        self.frames.append(RawFrame(string_at(buffer, pitch * height), width, height, pitch))

    def _on_planar(self, frame: TypedPointer[retro_camera_planar_frame]) -> None:
        f = frame[0]
        strides = tuple(f.strides)
        chroma_height = (f.height + 1) // 2
        self.frames.append(
            PlanarFrame(
                address=addressof(f),
                width=f.width,
                height=f.height,
                strides=strides,
                chroma_step=f.chroma_step,
                rotation=f.rotation,
                flags=f.flags,
                y=string_at(f.planes[0], strides[0] * f.height),
                cb=string_at(f.planes[1], strides[1] * chroma_height),
                cr=string_at(f.planes[2], strides[2] * chroma_height),
            )
        )


def _started(
    items: Iterable[PillowCameraFrame],
    core: FakeCore,
    caps: CameraCapabilityFlags,
    *,
    size: tuple[int, int] = (0, 0),
    scale: bool = True,
) -> PillowCameraDriver:
    """Return a started driver, wired as the environment driver would for ``caps``."""
    driver = PillowCameraDriver(items, scale=scale)
    driver.caps = caps
    driver.width, driver.height = size
    driver.frame_raw_framebuffer = core.raw if RAW in caps else None
    driver.frame_planar = core.planar if PLANAR in caps else None
    assert driver.start()
    return driver


def _gradient(width: int, height: int) -> Image.Image:
    """Return an RGB image whose neighboring pixels all differ."""
    pixels = bytes(
        channel
        for y in range(height)
        for x in range(width)
        for channel in (x * 16 % 256, y * 16 % 256, (x + y) * 8 % 256)
    )
    return Image.frombytes("RGB", (width, height), pixels)


def _i420(image: Image.Image) -> tuple[bytes, bytes, bytes]:
    y, cb, cr = image.convert("YCbCr").split()
    return y.tobytes(), cb.reduce(2).tobytes(), cr.reduce(2).tobytes()


def _nv12_frame(y: bytes, uv: bytes, width: int, height: int) -> retro_camera_planar_frame:
    """Return an NV12 frame over ``y`` and ``uv``, which the caller must keep alive."""
    luma = cast(c_char_p(y), POINTER(c_uint8))
    chroma = cast(c_char_p(uv), POINTER(c_uint8))
    return retro_camera_planar_frame(
        planes=(luma, chroma, cast(addressof(chroma.contents) + 1, POINTER(c_uint8))),
        strides=(width, width, width),
        chroma_step=2,
        width=width,
        height=height,
        rotation=90,
        flags=CameraPlanarFlags.BT709,
    )


def test_driver_delivers_raw_and_planar_frames_only() -> None:
    driver = PillowCameraDriver([])
    assert isinstance(driver, CameraDriver)
    assert isinstance(driver, RawFramebufferCameraDriver)
    assert isinstance(driver, PlanarCameraDriver)
    assert not isinstance(driver, OpenGlCameraDriver)


def test_frames_must_be_iterable() -> None:
    with pytest.raises(TypeError):
        # Passing one Image instead of an iterable of them is the mistake under test
        PillowCameraDriver(Image.new("RGB", (1, 1)))  # pyright: ignore[reportArgumentType]


def test_camera_starts_off() -> None:
    assert not PillowCameraDriver([]).started


@pytest.mark.parametrize("caps", [RAW, PLANAR, RAW | PLANAR], ids=["raw", "planar", "both"])
def test_start_succeeds_for_raw_or_planar_frames(caps: CameraCapabilityFlags) -> None:
    driver = _started([], FakeCore(), caps)
    assert driver.started


def test_start_fails_for_opengl_frames_only() -> None:
    driver = PillowCameraDriver([])
    driver.caps = OPENGL
    assert not driver.start()
    assert not driver.started


def test_stop_turns_the_camera_off() -> None:
    driver = _started([], FakeCore(), RAW)
    driver.stop()
    assert not driver.started


def test_image_becomes_xrgb8888_for_a_raw_core() -> None:
    core = FakeCore()
    driver = _started([Image.new("RGB", (3, 2), (0x12, 0x34, 0x56))], core, RAW)
    driver.poll()

    [frame] = core.frames
    assert isinstance(frame, RawFrame)
    assert (frame.width, frame.height, frame.pitch) == (3, 2, 12)
    assert memoryview(frame.pixels).cast("I").tolist() == [0x00123456] * 6


@pytest.mark.parametrize("caps", [PLANAR, RAW | PLANAR], ids=["planar", "both"])
def test_image_becomes_i420_for_a_planar_core(caps: CameraCapabilityFlags) -> None:
    image = _gradient(8, 6)
    core = FakeCore()
    driver = _started([image], core, caps)
    driver.poll()

    [frame] = core.frames
    assert isinstance(frame, PlanarFrame)
    assert (frame.width, frame.height) == (8, 6)
    assert frame.strides == (8, 4, 4)
    assert (frame.chroma_step, frame.rotation) == (1, 0)
    assert frame.flags == CameraPlanarFlags.FULL_RANGE
    assert (frame.y, frame.cb, frame.cr) == _i420(image)


@pytest.mark.parametrize(
    "rgb", [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255), (0, 0, 0), (12, 200, 90)]
)
def test_planar_samples_are_full_range_bt601(rgb: tuple[int, int, int]) -> None:
    core = FakeCore()
    _started([Image.new("RGB", (2, 2), rgb)], core, PLANAR).poll()

    [frame] = core.frames
    assert isinstance(frame, PlanarFrame)
    r, g, b = rgb
    expected = (
        0.299 * r + 0.587 * g + 0.114 * b,
        128 - 0.168736 * r - 0.331264 * g + 0.5 * b,
        128 + 0.5 * r - 0.418688 * g - 0.081312 * b,
    )
    for sample, value in zip((frame.y[0], frame.cb[0], frame.cr[0]), expected, strict=True):
        assert abs(sample - min(max(value, 0), 255)) <= 1


def test_planar_chroma_averages_each_2x2_block() -> None:
    ycbcr = Image.merge(
        "YCbCr",
        (
            Image.new("L", (2, 2), 128),
            Image.frombytes("L", (2, 2), bytes([10, 20, 30, 40])),
            Image.frombytes("L", (2, 2), bytes([100, 100, 200, 200])),
        ),
    )
    core = FakeCore()
    _started([ycbcr], core, PLANAR).poll()

    [frame] = core.frames
    assert isinstance(frame, PlanarFrame)
    assert (frame.cb, frame.cr) == (bytes([25]), bytes([150]))


def test_planar_chroma_rounds_odd_sizes_up() -> None:
    core = FakeCore()
    _started([_gradient(5, 3)], core, PLANAR).poll()

    [frame] = core.frames
    assert isinstance(frame, PlanarFrame)
    assert frame.strides == (5, 3, 3)
    assert (len(frame.y), len(frame.cb), len(frame.cr)) == (15, 6, 6)


def test_ycbcr_image_keeps_its_samples_for_a_planar_core() -> None:
    # Out of RGB's gamut, so a round trip through RGB would change these samples
    ycbcr = Image.new("YCbCr", (2, 2), (16, 240, 16))
    core = FakeCore()
    _started([ycbcr], core, PLANAR).poll()

    [frame] = core.frames
    assert isinstance(frame, PlanarFrame)
    assert (frame.y, frame.cb, frame.cr) == (bytes([16] * 4), bytes([240]), bytes([16]))


@pytest.mark.parametrize(
    "mode",
    [
        "1",
        "L",
        "LA",
        "La",
        "P",
        "PA",
        "I",
        "I;16",
        "F",
        "RGBA",
        "RGBa",
        "RGBX",
        "CMYK",
        "YCbCr",
        "LAB",
        "HSV",
    ],
)
def test_image_of_any_mode_is_accepted(mode: str) -> None:
    core = FakeCore()
    _started([Image.new(mode, (3, 2))], core, RAW).poll()

    [frame] = core.frames
    assert isinstance(frame, RawFrame)
    assert (frame.width, frame.height, frame.pitch) == (3, 2, 12)


def test_alpha_is_dropped() -> None:
    core = FakeCore()
    _started([Image.new("RGBA", (1, 1), (0x12, 0x34, 0x56, 0))], core, RAW).poll()

    [frame] = core.frames
    assert isinstance(frame, RawFrame)
    assert memoryview(frame.pixels).cast("I").tolist() == [0x00123456]


@pytest.mark.parametrize(
    ("requested", "expected"),
    [((64, 48), (64, 48)), ((0, 48), (8, 48)), ((64, 0), (64, 6)), ((0, 0), (8, 6))],
    ids=["both", "height only", "width only", "neither"],
)
def test_image_is_stretched_to_the_requested_size(
    requested: tuple[int, int], expected: tuple[int, int]
) -> None:
    image = _gradient(8, 6)
    core = FakeCore()
    _started([image], core, RAW, size=requested).poll()

    [frame] = core.frames
    assert isinstance(frame, RawFrame)
    assert (frame.width, frame.height) == expected
    assert frame.pixels == image.resize(expected).tobytes("raw", XRGB8888)


def test_scale_false_keeps_the_image_size() -> None:
    core = FakeCore()
    _started([_gradient(8, 6)], core, RAW, size=(64, 48), scale=False).poll()

    [frame] = core.frames
    assert isinstance(frame, RawFrame)
    assert (frame.width, frame.height) == (8, 6)


def test_tuple_is_sent_as_is_to_a_raw_core() -> None:
    # Two rows of two pixels, each row padded to 12 bytes
    data = bytes(range(24))
    core = FakeCore()
    _started([(data, 2, 2, 12)], core, RAW, size=(64, 48)).poll()

    assert core.frames == [RawFrame(data, 2, 2, 12)]


@pytest.mark.parametrize(
    "item",
    [
        (b"", 0, 1, 0),
        (bytes(4), 1, 0, 4),
        (bytes(8), -1, 2, 4),
        (bytes(8), 2, 1, 4),
        (bytes(15), 2, 2, 8),
        (bytes(17), 2, 2, 8),
    ],
    ids=[
        "zero width",
        "zero height",
        "negative width",
        "pitch too small",
        "too short",
        "too long",
    ],
)
def test_tuple_that_doesnt_fit_raises_value_error(item: tuple[bytes, int, int, int]) -> None:
    driver = _started([item], FakeCore(), RAW)
    with pytest.raises(ValueError):
        driver.poll()


def test_tuple_is_checked_even_if_the_core_didnt_ask_for_raw_frames() -> None:
    driver = _started([(bytes(15), 2, 2, 8)], FakeCore(), PLANAR)
    with pytest.raises(ValueError):
        driver.poll()


def test_tuple_is_skipped_with_a_warning_for_a_planar_core() -> None:
    core = FakeCore()
    driver = _started([(bytes(16), 2, 2, 8)], core, PLANAR)
    with pytest.warns(UserWarning, match="raw framebuffer frame"):
        driver.poll()

    assert core.frames == []


@pytest.mark.parametrize("caps", [PLANAR, RAW | PLANAR], ids=["planar", "both"])
def test_planar_frame_is_sent_as_is(caps: CameraCapabilityFlags) -> None:
    y, uv = bytes(range(8)), bytes([10, 20, 11, 21])
    frame = _nv12_frame(y, uv, 4, 2)
    core = FakeCore()
    _started([frame], core, caps, size=(64, 48)).poll()

    [received] = core.frames
    assert isinstance(received, PlanarFrame)
    assert received.address == addressof(frame)
    assert (received.width, received.height, received.strides) == (4, 2, (4, 4, 4))
    assert (received.chroma_step, received.rotation) == (2, 90)
    assert received.flags == CameraPlanarFlags.BT709


def test_planar_frame_is_skipped_with_a_warning_for_a_raw_core() -> None:
    y, uv = bytes(range(8)), bytes([10, 20, 11, 21])
    core = FakeCore()
    driver = _started([_nv12_frame(y, uv, 4, 2)], core, RAW)
    with pytest.warns(UserWarning, match="planar frame"):
        driver.poll()

    assert core.frames == []


@pytest.mark.parametrize(
    "item",
    ["frame", 42, (bytes(4), 1, 1), (bytearray(4), 1, 1, 4), (bytes(4), 1.0, 1, 4)],
    ids=["str", "int", "3-tuple", "bytearray", "float width"],
)
def test_unknown_item_raises_type_error(item: object) -> None:
    # Items of the wrong type are what's under test
    driver = _started([item], FakeCore(), RAW)  # pyright: ignore[reportArgumentType]
    with pytest.raises(TypeError):
        driver.poll()


def test_none_sends_nothing() -> None:
    core = FakeCore()
    driver = _started([None, (bytes(4), 1, 1, 4)], core, RAW)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        driver.poll()
    assert core.frames == []

    driver.poll()
    assert core.frames == [RawFrame(bytes(4), 1, 1, 4)]


def test_polling_while_off_takes_nothing() -> None:
    items = [(bytes(4 * n), n, 1, 4 * n) for n in (1, 2)]
    core = FakeCore()
    driver = _started(items, core, RAW)
    driver.poll()
    driver.stop()
    driver.poll()
    driver.poll()
    assert driver.start()
    driver.poll()

    assert [frame.width for frame in core.frames] == [1, 2]


def test_camera_stays_on_after_the_iterable_runs_out() -> None:
    core = FakeCore()
    driver = _started([(bytes(4), 1, 1, 4)], core, RAW)
    for _ in range(3):
        driver.poll()

    assert len(core.frames) == 1
    assert driver.started


def test_libretro_imports_without_pillow() -> None:
    code = "\n".join(
        [
            "import sys",
            "sys.modules['PIL'] = None",  # Makes any import of PIL raise ImportError
            "import libretro",
            "assert not hasattr(libretro, 'PillowCameraDriver')",
            "assert hasattr(libretro, 'PlanarCameraDriver')",
        ]
    )
    subprocess.run([sys.executable, "-c", code], check=True)
