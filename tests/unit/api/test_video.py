"""Unit tests for :mod:`libretro.api.video` (frame, context, render, negotiate)."""

from __future__ import annotations

import copy
from ctypes import addressof, c_uint8, sizeof, string_at

import pytest

from libretro.api.video import (
    RETRO_HW_SHARED_CONTEXT_INTERFACE_VERSION,
    ContextNegotiationInterfaceType,
    DisplayCapabilitySource,
    DisplayEotf,
    HardwareContext,
    HardwareRenderInterfaceType,
    HdrExpandGamut,
    HdrOutputMode,
    HdrSourceFormat,
    HdrTonemapOperator,
    MemoryAccess,
    MemoryType,
    PixelFormat,
    Rotation,
    retro_display_color_caps,
    retro_display_geometry,
    retro_display_metadata,
    retro_framebuffer,
    retro_hdr_metadata,
    retro_hw_render_callback,
    retro_hw_render_context_negotiation_interface,
    retro_hw_render_interface,
    retro_hw_shared_context,
    retro_hw_shared_context_interface,
)


def test_retro_framebuffer_default() -> None:
    fb = retro_framebuffer()
    assert not fb.data
    assert fb.width == 0
    assert fb.height == 0
    assert fb.pitch == 0


def test_retro_framebuffer_kwarg_init() -> None:
    fb = retro_framebuffer(width=320, height=240, pitch=1280, format=PixelFormat.XRGB8888)
    assert fb.width == 320
    assert fb.height == 240
    assert fb.pitch == 1280
    assert fb.format == PixelFormat.XRGB8888


def test_retro_framebuffer_deepcopy_with_no_data() -> None:
    fb = retro_framebuffer(width=64, height=64, pitch=256, format=PixelFormat.XRGB8888)
    dup = copy.deepcopy(fb)
    assert dup is not fb
    assert dup.width == fb.width
    assert dup.height == fb.height
    assert dup.pitch == fb.pitch


def test_retro_framebuffer_deepcopy_copies_the_pixels() -> None:
    pixels = (c_uint8 * 8)(*range(8))
    fb = retro_framebuffer(data=addressof(pixels), width=1, height=2, pitch=4)

    dup = copy.deepcopy(fb)
    pixels[0] = 99

    assert dup.data is not None
    assert string_at(dup.data, 8) == bytes(range(8))


@pytest.mark.parametrize(
    ("fmt", "bpp"),
    [
        (PixelFormat.RGB1555, 2),
        (PixelFormat.XRGB8888, 4),
        (PixelFormat.RGB565, 2),
        (PixelFormat.SCRGB_RGBA16F, 8),
    ],
)
def test_pixel_format_bytes_per_pixel(fmt: PixelFormat, bpp: int) -> None:
    assert fmt.bytes_per_pixel == bpp


@pytest.mark.parametrize(
    ("fmt", "typecode"),
    [
        (PixelFormat.RGB1555, "H"),
        (PixelFormat.XRGB8888, "L"),
        (PixelFormat.RGB565, "H"),
        (PixelFormat.SCRGB_RGBA16F, "Q"),
    ],
)
def test_pixel_format_typecode(fmt: PixelFormat, typecode: str) -> None:
    assert fmt.pixel_typecode == typecode


def test_pixel_format_scrgb_value() -> None:
    assert PixelFormat.SCRGB_RGBA16F.value == 5


def test_memory_access_flags_combine() -> None:
    rw = MemoryAccess.READ | MemoryAccess.WRITE
    assert MemoryAccess.READ in rw
    assert MemoryAccess.WRITE in rw


def test_memory_type_cached_flag() -> None:
    assert MemoryType.CACHED.value == 1
    assert MemoryType.NONE.value == 0


def test_retro_hw_render_callback_default_is_no_context() -> None:
    cb = retro_hw_render_callback()
    assert cb.context_type == HardwareContext.NONE
    assert cb.depth is False
    assert cb.stencil is False
    assert cb.version_major == 0
    assert cb.version_minor == 0


def test_retro_hw_render_callback_kwarg_init() -> None:
    cb = retro_hw_render_callback(
        context_type=HardwareContext.OPENGL_CORE,
        depth=True,
        stencil=True,
        version_major=4,
        version_minor=3,
        debug_context=True,
    )
    assert cb.context_type == HardwareContext.OPENGL_CORE
    assert cb.depth is True
    assert cb.stencil is True
    assert cb.version_major == 4
    assert cb.version_minor == 3
    assert cb.debug_context is True


def test_retro_hw_render_callback_deepcopy() -> None:
    cb = retro_hw_render_callback(context_type=HardwareContext.OPENGL, version_major=2)
    dup = copy.deepcopy(cb)
    assert dup is not cb
    assert dup.context_type == cb.context_type
    assert dup.version_major == cb.version_major


def test_retro_hw_render_interface_default() -> None:
    iface = retro_hw_render_interface()
    assert iface.interface_version == 0


def test_retro_hw_render_context_negotiation_interface_default() -> None:
    iface = retro_hw_render_context_negotiation_interface()
    assert iface.interface_version == 0


@pytest.mark.parametrize(
    ("rot", "value"),
    [
        (Rotation.NONE, 0),
        (Rotation.NINETY, 1),
        (Rotation.ONE_EIGHTY, 2),
        (Rotation.TWO_SEVENTY, 3),
    ],
)
def test_rotation_enum_values(rot: Rotation, value: int) -> None:
    assert rot.value == value


def test_hardware_context_enum_includes_known_apis() -> None:
    assert HardwareContext.NONE.value == 0
    assert HardwareContext.OPENGL.value == 1
    assert HardwareContext.OPENGLES2.value == 2
    assert HardwareContext.OPENGL_CORE.value == 3
    assert HardwareContext.VULKAN.value == 6
    assert HardwareContext.RSX.value == 11
    assert HardwareContext.DEKO3D.value == 12


def test_hardware_render_interface_type_enum() -> None:
    assert HardwareRenderInterfaceType.VULKAN.value == 0
    assert HardwareRenderInterfaceType.RSX.value == 6
    assert HardwareRenderInterfaceType.DEKO3D.value == 7


def test_context_negotiation_interface_type_enum() -> None:
    assert ContextNegotiationInterfaceType.VULKAN.value == 0
    assert ContextNegotiationInterfaceType.D3D12.value == 1
    assert ContextNegotiationInterfaceType.D3D11.value == 2


def test_hw_shared_context_interface_version() -> None:
    assert RETRO_HW_SHARED_CONTEXT_INTERFACE_VERSION == 1


def test_retro_hw_shared_context_handle() -> None:
    assert retro_hw_shared_context().id == 0
    assert retro_hw_shared_context(id=0xDEADBEEF).id == 0xDEADBEEF


def test_retro_hw_shared_context_interface_defaults() -> None:
    iface = retro_hw_shared_context_interface()
    assert iface.interface_version == 0
    assert iface.create is None
    assert iface.make_current is None
    assert iface.destroy is None


def test_retro_hw_shared_context_interface_deepcopy() -> None:
    iface = retro_hw_shared_context_interface(RETRO_HW_SHARED_CONTEXT_INTERFACE_VERSION)
    dup = copy.deepcopy(iface)
    assert dup is not iface
    assert dup.interface_version == RETRO_HW_SHARED_CONTEXT_INTERFACE_VERSION
    assert dup.create is None


@pytest.mark.parametrize(
    ("member", "value"),
    [
        (HdrSourceFormat.HDR10_2101010, 1),
        (HdrSourceFormat.SCRGB_RGBA16F, 2),
        (HdrTonemapOperator.RATIONAL, 0),
        (DisplayEotf.SDR, 1),
        (DisplayEotf.PQ, 2),
        (DisplayEotf.HLG, 4),
        (DisplayCapabilitySource.UNKNOWN, 0),
        (DisplayCapabilitySource.USER, 1),
        (DisplayCapabilitySource.EDID, 2),
        (DisplayCapabilitySource.PLATFORM, 3),
    ],
)
def test_hdr_and_display_enum_values(
    member: HdrSourceFormat | HdrTonemapOperator | DisplayEotf | DisplayCapabilitySource,
    value: int,
) -> None:
    assert member.value == value


def test_hdr_and_display_struct_sizes() -> None:
    assert sizeof(retro_hdr_metadata) == 88
    assert sizeof(retro_display_geometry) == 24
    assert sizeof(retro_display_color_caps) == 40
    assert sizeof(retro_display_metadata) == 160


def test_retro_hdr_metadata_defaults() -> None:
    metadata = retro_hdr_metadata()
    assert metadata.version == 0
    assert metadata.size == 0
    assert metadata.output_mode == HdrOutputMode.OFF
    assert metadata.source_formats == 0
    assert metadata.paper_white_nits == 0
    assert metadata.max_nits == 0
    assert metadata.min_nits == 0
    assert metadata.expand_gamut == HdrExpandGamut.ACCURATE
    assert metadata.max_cll == 0
    assert metadata.max_fall == 0
    assert metadata.passthrough is False
    assert metadata.tonemap_operator == HdrTonemapOperator.RATIONAL
    assert list(metadata.reserved) == [0] * 8


def test_retro_hdr_metadata_kwarg_init() -> None:
    metadata = retro_hdr_metadata(
        version=1,
        size=sizeof(retro_hdr_metadata),
        output_mode=HdrOutputMode.HDR10,
        source_formats=HdrSourceFormat.HDR10_2101010 | HdrSourceFormat.SCRGB_RGBA16F,
        paper_white_nits=203.0,
        max_nits=1000.0,
        min_nits=0.5,
        expand_gamut=HdrExpandGamut.WIDE,
        max_cll=1000.0,
        max_fall=400.0,
        color_primaries=9,
        transfer_function=16,
        passthrough=True,
    )
    assert metadata.version == 1
    assert metadata.size == 88
    assert metadata.output_mode == HdrOutputMode.HDR10
    assert metadata.source_formats == 3
    assert metadata.paper_white_nits == 203.0
    assert metadata.max_nits == 1000.0
    assert metadata.min_nits == 0.5
    assert metadata.expand_gamut == HdrExpandGamut.WIDE
    assert metadata.max_cll == 1000.0
    assert metadata.max_fall == 400.0
    assert metadata.color_primaries == 9
    assert metadata.transfer_function == 16
    assert metadata.passthrough is True


def test_retro_hdr_metadata_deepcopy_is_independent() -> None:
    metadata = retro_hdr_metadata(version=1, max_nits=1000.0)
    dup = copy.deepcopy(metadata)
    dup.max_nits = 500.0
    assert metadata.max_nits == 1000.0
    assert dup.version == 1


def test_retro_display_geometry_kwarg_init() -> None:
    geometry = retro_display_geometry(
        native_width=3840,
        native_height=2160,
        width_mm=600,
        height_mm=340,
        refresh_min_mHz=48_000,
        refresh_max_mHz=144_000,
    )
    assert (geometry.native_width, geometry.native_height) == (3840, 2160)
    assert (geometry.width_mm, geometry.height_mm) == (600, 340)
    assert (geometry.refresh_min_mHz, geometry.refresh_max_mHz) == (48_000, 144_000)


def test_retro_display_color_caps_kwarg_init() -> None:
    caps = retro_display_color_caps(
        peak_nits=1000.0,
        min_nits=0.25,
        max_frame_avg_nits=600.0,
        primaries_xy=(34000, 16000, 13250, 34500, 7500, 3000, 15635, 16450),
        supported_eotf_mask=DisplayEotf.SDR | DisplayEotf.PQ,
        edid_gamma_x100=220,
        capability_source=DisplayCapabilitySource.EDID,
    )
    assert caps.peak_nits == 1000.0
    assert caps.min_nits == 0.25
    assert caps.max_frame_avg_nits == 600.0
    assert list(caps.primaries_xy) == [34000, 16000, 13250, 34500, 7500, 3000, 15635, 16450]
    assert caps.supported_eotf_mask == 3
    assert caps.edid_gamma_x100 == 220
    assert caps.capability_source == DisplayCapabilitySource.EDID


def test_retro_display_metadata_nests_its_parts() -> None:
    metadata = retro_display_metadata(
        version=1,
        size=sizeof(retro_display_metadata),
        geo=retro_display_geometry(native_width=1920, native_height=1080),
        hdr=retro_hdr_metadata(max_nits=600.0),
        caps=retro_display_color_caps(peak_nits=600.0),
    )
    assert metadata.size == 160
    assert metadata.geo.native_width == 1920
    assert metadata.hdr.max_nits == 600.0
    assert metadata.caps.peak_nits == 600.0


def test_retro_display_metadata_deepcopy_is_independent() -> None:
    metadata = retro_display_metadata(geo=retro_display_geometry(native_width=1920))
    dup = copy.deepcopy(metadata)
    dup.geo.native_width = 3840
    assert metadata.geo.native_width == 1920
    assert dup.geo.native_width == 3840
