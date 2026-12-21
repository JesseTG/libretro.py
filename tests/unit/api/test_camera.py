"""Unit tests for :mod:`libretro.api.camera`."""

from __future__ import annotations

import copy
import gc
from ctypes import POINTER, addressof, c_uint8, cast

import pytest

from libretro.api import (
    CameraCapabilities,
    CameraCapabilityFlags,
    CameraPlanarFlags,
    retro_camera_callback,
    retro_camera_frame_planar_t,
    retro_camera_planar_frame,
)


def test_retro_camera_callback_kwarg_init() -> None:
    cb = retro_camera_callback(caps=CameraCapabilityFlags.RAW_FRAMEBUFFER, width=640, height=480)
    assert cb.caps == CameraCapabilityFlags.RAW_FRAMEBUFFER
    assert cb.width == 640
    assert cb.height == 480
    assert cb.start is None
    assert cb.stop is None


def test_retro_camera_callback_default_fields_are_zero_or_null() -> None:
    cb = retro_camera_callback()
    assert cb.caps == 0
    assert cb.width == 0
    assert cb.height == 0
    assert cb.start is None
    assert cb.stop is None
    assert cb.frame_raw_framebuffer is None
    assert cb.frame_opengl_texture is None
    assert cb.initialized is None
    assert cb.deinitialized is None


def test_retro_camera_callback_deepcopy() -> None:
    cb = retro_camera_callback(caps=1, width=640, height=480)
    dup = copy.deepcopy(cb)
    assert dup is not cb
    assert addressof(dup) != addressof(cb)
    assert dup.caps == cb.caps
    assert dup.width == cb.width
    assert dup.height == cb.height


def test_retro_camera_callback_default_planar_frame_is_none() -> None:
    assert retro_camera_callback().frame_planar is None


def test_retro_camera_callback_deepcopy_keeps_the_planar_callback() -> None:
    @retro_camera_frame_planar_t
    def on_frame(_frame: object) -> None:
        pass

    cb = retro_camera_callback(caps=CameraCapabilityFlags.PLANAR, frame_planar=on_frame)
    dup = copy.deepcopy(cb)
    assert dup.frame_planar is not None


def test_retro_camera_callback_deepcopy_without_the_planar_capability() -> None:
    # An older core's struct ends before frame_planar, so the copy must not read it.
    cb = retro_camera_callback(caps=CameraCapabilityFlags.RAW_FRAMEBUFFER)
    dup = copy.deepcopy(cb)
    assert dup.frame_planar is None


def test_camera_capabilities_flag_method() -> None:
    assert CameraCapabilities.OPENGL_TEXTURE.flag() == 1
    assert CameraCapabilities.RAW_FRAMEBUFFER.flag() == 2
    assert CameraCapabilities.PLANAR.flag() == 4


def test_camera_capabilities_planar_value() -> None:
    assert CameraCapabilities.PLANAR.value == 2
    assert CameraCapabilityFlags.PLANAR.value == 4


@pytest.mark.parametrize(
    ("flag", "value"),
    [(CameraPlanarFlags.FULL_RANGE, 1), (CameraPlanarFlags.BT709, 2)],
)
def test_camera_planar_flags_values(flag: CameraPlanarFlags, value: int) -> None:
    assert flag.value == value


def test_retro_camera_planar_frame_defaults() -> None:
    frame = retro_camera_planar_frame()
    assert not any(frame.planes)
    assert list(frame.strides) == [0, 0, 0]
    assert frame.chroma_step == 0
    assert frame.width == 0
    assert frame.height == 0
    assert frame.rotation == 0
    assert frame.flags == 0


def test_retro_camera_planar_frame_copies_i420_planes() -> None:
    # 4x2 luma at a stride of 6, then two separate 2x1 chroma planes at a stride of 3
    y = (c_uint8 * 10)(1, 2, 3, 4, 0, 0, 5, 6, 7, 8)
    cb = (c_uint8 * 2)(100, 101)
    cr = (c_uint8 * 2)(200, 201)
    frame = retro_camera_planar_frame(
        planes=(cast(y, POINTER(c_uint8)), cast(cb, POINTER(c_uint8)), cast(cr, POINTER(c_uint8))),
        strides=(6, 3, 3),
        chroma_step=1,
        width=4,
        height=2,
        rotation=90,
        flags=CameraPlanarFlags.FULL_RANGE | CameraPlanarFlags.BT709,
    )
    dup = copy.deepcopy(frame)
    y[0] = 99

    assert list(dup.planes[0][0:10]) == [1, 2, 3, 4, 0, 0, 5, 6, 7, 8]
    assert list(dup.planes[1][0:2]) == [100, 101]
    assert list(dup.planes[2][0:2]) == [200, 201]
    assert list(dup.strides) == [6, 3, 3]
    assert dup.chroma_step == 1
    assert (dup.width, dup.height, dup.rotation) == (4, 2, 90)
    assert dup.flags == 3


@pytest.mark.parametrize("cb_first", [True, False], ids=["NV12", "NV21"])
def test_retro_camera_planar_frame_copy_keeps_interleaved_chroma_interleaved(
    cb_first: bool,
) -> None:
    # 4x2 luma, then 2x1 chroma samples that share one buffer: U V U V or V U V U
    y = (c_uint8 * 8)(1, 2, 3, 4, 5, 6, 7, 8)
    uv = (c_uint8 * 4)(100, 200, 101, 201)
    first = cast(uv, POINTER(c_uint8))
    second = cast(addressof(uv) + 1, POINTER(c_uint8))
    cb, cr = (first, second) if cb_first else (second, first)
    frame = retro_camera_planar_frame(
        planes=(cast(y, POINTER(c_uint8)), cb, cr),
        strides=(4, 4, 4),
        chroma_step=2,
        width=4,
        height=2,
    )
    dup = copy.deepcopy(frame)
    uv[0] = 0

    cb_samples = list(dup.planes[1][0:3:2])
    cr_samples = list(dup.planes[2][0:3:2])
    if cb_first:
        assert cb_samples == [100, 101]
        assert cr_samples == [200, 201]
    else:
        assert cb_samples == [200, 201]
        assert cr_samples == [100, 101]
    assert abs(addressof(dup.planes[2].contents) - addressof(dup.planes[1].contents)) == 1


def test_retro_camera_planar_frame_copy_outlives_the_source() -> None:
    y = (c_uint8 * 4)(1, 2, 3, 4)
    cb = (c_uint8 * 1)(10)
    cr = (c_uint8 * 1)(20)
    frame = retro_camera_planar_frame(
        planes=(cast(y, POINTER(c_uint8)), cast(cb, POINTER(c_uint8)), cast(cr, POINTER(c_uint8))),
        strides=(2, 1, 1),
        chroma_step=1,
        width=2,
        height=2,
    )
    dup = copy.deepcopy(frame)
    del frame, y, cb, cr
    gc.collect()

    assert list(dup.planes[0][0:4]) == [1, 2, 3, 4]
    assert dup.planes[1][0] == 10
    assert dup.planes[2][0] == 20


def test_camera_capability_flags_combine() -> None:
    both = CameraCapabilityFlags.RAW_FRAMEBUFFER | CameraCapabilityFlags.OPENGL_TEXTURE
    assert CameraCapabilityFlags.RAW_FRAMEBUFFER in both
    assert CameraCapabilityFlags.OPENGL_TEXTURE in both
    assert int(both) == 3
