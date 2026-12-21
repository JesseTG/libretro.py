"""Unit tests for :mod:`libretro.api.video.upscaler`."""

from __future__ import annotations

import copy
from ctypes import sizeof

import pytest

from libretro.api.video import (
    RETRO_HW_RENDER_UPSCALER_INTERFACE_VERSION,
    HardwareUpscalerFlags,
    retro_hw_render_upscaler_interface,
    retro_hw_upscaler_image,
    retro_hw_upscaler_inputs,
    retro_hw_upscaler_request,
)


def test_interface_version() -> None:
    assert RETRO_HW_RENDER_UPSCALER_INTERFACE_VERSION == 1


@pytest.mark.parametrize(
    ("flag", "value"),
    [
        (HardwareUpscalerFlags.MV_JITTERED, 1),
        (HardwareUpscalerFlags.DEPTH_INVERTED, 2),
        (HardwareUpscalerFlags.HDR, 4),
        (HardwareUpscalerFlags.RESET, 8),
        (HardwareUpscalerFlags.MV_OUTPUT_RES, 16),
    ],
)
def test_hardware_upscaler_flags_values(flag: HardwareUpscalerFlags, value: int) -> None:
    assert flag.value == value


def test_struct_sizes() -> None:
    assert sizeof(retro_hw_upscaler_image) == 32
    assert sizeof(retro_hw_upscaler_inputs) == 168
    assert sizeof(retro_hw_upscaler_request) == 40


def test_retro_hw_upscaler_image_defaults() -> None:
    image = retro_hw_upscaler_image()
    assert image.image == 0
    assert image.view == 0
    assert image.format == 0
    assert image.state == 0
    assert image.width == 0
    assert image.height == 0


def test_retro_hw_upscaler_image_deepcopy() -> None:
    image = retro_hw_upscaler_image(
        image=0xAAAA, view=0xBBBB, format=37, state=3, width=1280, height=720
    )
    dup = copy.deepcopy(image)
    assert dup is not image
    assert (dup.image, dup.view, dup.format, dup.state) == (0xAAAA, 0xBBBB, 37, 3)
    assert (dup.width, dup.height) == (1280, 720)


def test_retro_hw_upscaler_inputs_defaults() -> None:
    inputs = retro_hw_upscaler_inputs()
    assert inputs.flags == 0
    assert inputs.motion_vectors.image == 0
    assert inputs.depth.width == 0
    assert inputs.jitter_x == 0
    assert inputs.frame_time_ms == 0


def test_retro_hw_upscaler_inputs_kwarg_init() -> None:
    inputs = retro_hw_upscaler_inputs(
        flags=HardwareUpscalerFlags.HDR | HardwareUpscalerFlags.RESET,
        depth=retro_hw_upscaler_image(image=7, width=640, height=360),
        jitter_x=0.5,
        jitter_y=-0.25,
        mv_scale_x=2.0,
        mv_scale_y=-2.0,
        pre_exposure=1.5,
        exposure_scale=0.75,
        frame_time_ms=16.5,
    )
    # Every float here is exactly representable, so they survive the round trip to float32
    assert inputs.flags == 12
    assert inputs.depth.image == 7
    assert inputs.depth.width == 640
    assert inputs.jitter_x == 0.5
    assert inputs.jitter_y == -0.25
    assert inputs.mv_scale_x == 2.0
    assert inputs.mv_scale_y == -2.0
    assert inputs.pre_exposure == 1.5
    assert inputs.exposure_scale == 0.75
    assert inputs.frame_time_ms == 16.5


def test_retro_hw_upscaler_inputs_deepcopy_is_independent() -> None:
    inputs = retro_hw_upscaler_inputs(depth=retro_hw_upscaler_image(width=640))
    dup = copy.deepcopy(inputs)
    dup.depth.width = 1280
    assert inputs.depth.width == 640
    assert dup.depth.width == 1280


def test_retro_hw_upscaler_request_kwarg_init() -> None:
    request = retro_hw_upscaler_request(
        output_width=3840,
        output_height=2160,
        render_width=1920,
        render_height=1080,
        min_render_width=1280,
        min_render_height=720,
        max_render_width=3840,
        max_render_height=2160,
        flags=HardwareUpscalerFlags.MV_JITTERED,
        mip_bias=-1.5,
    )
    assert (request.output_width, request.output_height) == (3840, 2160)
    assert (request.render_width, request.render_height) == (1920, 1080)
    assert (request.min_render_width, request.min_render_height) == (1280, 720)
    assert (request.max_render_width, request.max_render_height) == (3840, 2160)
    assert request.flags == HardwareUpscalerFlags.MV_JITTERED
    assert request.mip_bias == -1.5


def test_retro_hw_upscaler_request_deepcopy() -> None:
    request = retro_hw_upscaler_request(output_width=100, mip_bias=0.5)
    dup = copy.deepcopy(request)
    assert dup is not request
    assert dup.output_width == 100
    assert dup.mip_bias == 0.5


def test_retro_hw_render_upscaler_interface_defaults() -> None:
    iface = retro_hw_render_upscaler_interface()
    assert iface.interface_version == 0
    assert not iface.handle
    assert iface.get_request is None
    assert iface.set_inputs is None


def test_retro_hw_render_upscaler_interface_deepcopy() -> None:
    iface = retro_hw_render_upscaler_interface(RETRO_HW_RENDER_UPSCALER_INTERFACE_VERSION)
    dup = copy.deepcopy(iface)
    assert dup is not iface
    assert dup.interface_version == RETRO_HW_RENDER_UPSCALER_INTERFACE_VERSION
    assert dup.get_request is None
