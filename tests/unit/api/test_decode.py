"""Unit tests for :mod:`libretro.api.decode`."""

from __future__ import annotations

import copy
import gc
from ctypes import POINTER, Array, addressof, c_uint8, cast

import pytest

from libretro.api import (
    RETRO_VIDEO_DECODE_INTERFACE_VERSION,
    VideoDecodeFlags,
    VideoDecodeGpuApi,
    VideoDecodeResult,
    retro_video_decode_frame,
    retro_video_decode_gpu_frame,
    retro_video_decode_interface,
)


def _frame_with_planes() -> tuple[retro_video_decode_frame, list[Array[c_uint8]]]:
    """Make a 3x2 luma plane padded to a stride of 4, then 2x1 chroma planes with no padding."""
    y = (c_uint8 * 7)(1, 2, 3, 4, 5, 6, 7)
    cb = (c_uint8 * 2)(10, 11)
    cr = (c_uint8 * 2)(20, 21)
    frame = retro_video_decode_frame(
        planes=(
            cast(y, POINTER(c_uint8)),
            cast(cb, POINTER(c_uint8)),
            cast(cr, POINTER(c_uint8)),
        ),
        strides=(4, 2, 2),
        width=3,
        height=2,
    )
    return frame, [y, cb, cr]  # The caller keeps the planes alive


def test_interface_version() -> None:
    assert RETRO_VIDEO_DECODE_INTERFACE_VERSION == 4


def test_video_decode_flags_values() -> None:
    assert VideoDecodeFlags.DEFER_PLANES.value == 1


def test_video_decode_gpu_api_values() -> None:
    assert VideoDecodeGpuApi.VULKAN.value == 1
    assert VideoDecodeGpuApi.D3D11.value == 2


@pytest.mark.parametrize(
    ("result", "value"),
    [
        (VideoDecodeResult.ERROR, -1),
        (VideoDecodeResult.NO_FRAME, 0),
        (VideoDecodeResult.FRAME_READY, 1),
        (VideoDecodeResult.BUSY, 2),
    ],
)
def test_video_decode_result_values(result: VideoDecodeResult, value: int) -> None:
    assert result.value == value


def test_retro_video_decode_frame_defaults() -> None:
    frame = retro_video_decode_frame()
    assert frame.width == 0
    assert frame.height == 0
    assert frame.hardware is False
    assert list(frame.strides) == [0, 0, 0]
    assert not any(frame.planes)


def test_retro_video_decode_frame_kwarg_init() -> None:
    frame = retro_video_decode_frame(strides=(8, 4, 4), width=6, height=4, hardware=True)
    assert list(frame.strides) == [8, 4, 4]
    assert frame.width == 6
    assert frame.height == 4
    assert frame.hardware is True


def test_retro_video_decode_frame_deepcopy_copies_the_planes() -> None:
    frame, _planes = _frame_with_planes()
    dup = copy.deepcopy(frame)

    assert dup is not frame
    assert dup.width == 3
    assert dup.height == 2
    assert list(dup.strides) == [4, 2, 2]
    assert list(dup.planes[0][0:7]) == [1, 2, 3, 4, 5, 6, 7]
    assert list(dup.planes[1][0:2]) == [10, 11]
    assert list(dup.planes[2][0:2]) == [20, 21]
    for original, copied in zip(frame.planes, dup.planes, strict=True):
        assert addressof(original.contents) != addressof(copied.contents)


def test_retro_video_decode_frame_deepcopy_is_independent_of_the_source() -> None:
    frame, planes = _frame_with_planes()
    dup = copy.deepcopy(frame)
    planes[0][0] = 99
    assert dup.planes[0][0] == 1


def test_retro_video_decode_frame_copy_outlives_the_source() -> None:
    frame, planes = _frame_with_planes()
    dup = copy.deepcopy(frame)
    del frame, planes
    gc.collect()
    assert list(dup.planes[0][0:7]) == [1, 2, 3, 4, 5, 6, 7]
    assert list(dup.planes[1][0:2]) == [10, 11]
    assert list(dup.planes[2][0:2]) == [20, 21]


def test_retro_video_decode_frame_deepcopy_keeps_deferred_planes_null() -> None:
    frame = retro_video_decode_frame(strides=(2, 1, 1), width=2, height=2)
    dup = copy.deepcopy(frame)
    assert not any(dup.planes)
    assert list(dup.strides) == [2, 1, 1]


def test_retro_video_decode_gpu_frame_defaults() -> None:
    frame = retro_video_decode_gpu_frame()
    assert frame.image == 0
    assert list(frame.plane_views) == [0, 0]
    assert frame.width == 0
    assert frame.height == 0
    assert frame.api == 0
    assert not frame.abandon
    assert not frame.owner


def test_retro_video_decode_gpu_frame_deepcopy() -> None:
    frame = retro_video_decode_gpu_frame(
        image=0x1234,
        plane_views=(5, 6),
        done=7,
        done_value=8,
        width=1920,
        height=1080,
        crop_x=2,
        crop_y=4,
        api=VideoDecodeGpuApi.VULKAN,
    )
    dup = copy.deepcopy(frame)

    assert dup is not frame
    assert dup.image == 0x1234
    assert list(dup.plane_views) == [5, 6]
    assert dup.done == 7
    assert dup.done_value == 8
    assert dup.width == 1920
    assert dup.height == 1080
    assert dup.crop_x == 2
    assert dup.crop_y == 4
    assert dup.api == VideoDecodeGpuApi.VULKAN


def test_retro_video_decode_interface_defaults() -> None:
    iface = retro_video_decode_interface()
    assert iface.interface_version == 0
    assert iface.open is None
    assert iface.decode is None
    assert iface.drain is None
    assert iface.close is None
    assert iface.decode_ex is None
    assert iface.drain_ex is None
    assert iface.get_frame is None
    assert iface.get_gpu_frame is None
    assert iface.set_tag is None
    assert iface.get_tag is None


def test_retro_video_decode_interface_deepcopy() -> None:
    iface = retro_video_decode_interface(RETRO_VIDEO_DECODE_INTERFACE_VERSION)
    dup = copy.deepcopy(iface)
    assert dup is not iface
    assert dup.interface_version == RETRO_VIDEO_DECODE_INTERFACE_VERSION
    assert dup.open is None
