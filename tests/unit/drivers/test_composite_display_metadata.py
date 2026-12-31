"""
Unit tests for :class:`.CompositeEnvironmentDriver`'s
``GET_HDR_METADATA`` and ``GET_DISPLAY_METADATA``.

The header rules are the ones that RetroArch's ``hdr_metadata_test.c`` checks.
"""

from __future__ import annotations

from ctypes import Array, c_uint, c_uint8, c_void_p, cast, memset, sizeof
from typing import override

import pytest

from libretro.api import (
    EnvironmentCall,
    retro_display_geometry,
    retro_display_metadata,
    retro_hdr_metadata,
)
from libretro.drivers import ArrayVideoDriver, default_display_metadata

from .video_stand_ins import PlainVideoDriver, composite, env_call

FILL = 0x5A
"""What the core's buffer holds wherever it didn't write a header."""

EXTRA = 32
"""How many bytes the buffer has past the struct."""

CALLS = [
    pytest.param(EnvironmentCall.GET_HDR_METADATA, retro_hdr_metadata, id="hdr"),
    pytest.param(EnvironmentCall.GET_DISPLAY_METADATA, retro_display_metadata, id="display"),
]

type Struct = type[retro_hdr_metadata] | type[retro_display_metadata]


class _HandMadeDriver(PlainVideoDriver):
    """Implements the protocol without the mixin, and leaves every header at 0."""

    def __init__(self) -> None:
        super().__init__()
        self.display = retro_display_metadata(hdr=retro_hdr_metadata(max_nits=400))

    @property
    def hdr_metadata(self) -> retro_hdr_metadata | None:
        return self.display.hdr

    @property
    def display_metadata(self) -> retro_display_metadata | None:
        return self.display

    @override
    def reinit(self) -> None:
        pass


def _video() -> ArrayVideoDriver:
    display = default_display_metadata()
    display.geo = retro_display_geometry(2560, 1440, 597, 336)
    return ArrayVideoDriver(display_metadata=display)


def _buffer(struct: Struct, version: int, size: int) -> Array[c_uint8]:
    """Return a core's buffer for a struct, with room to spare and the given header."""
    buffer = (c_uint8 * (sizeof(struct) + EXTRA))()
    memset(buffer, FILL, sizeof(buffer))
    header = (c_uint * 2).from_buffer(buffer)
    header[0], header[1] = version, size
    return buffer


def test_both_calls_give_the_drivers_metadata() -> None:
    env = composite(_video())
    hdr = retro_hdr_metadata(version=1, size=sizeof(retro_hdr_metadata))
    display = retro_display_metadata(version=1, size=sizeof(retro_display_metadata))

    assert env_call(env, EnvironmentCall.GET_HDR_METADATA, hdr)
    assert env_call(env, EnvironmentCall.GET_DISPLAY_METADATA, display)

    assert (hdr.paper_white_nits, hdr.max_nits) == (200, 1000)
    assert (display.geo.native_width, display.geo.native_height) == (2560, 1440)
    assert (display.geo.width_mm, display.geo.height_mm) == (597, 336)
    assert bytes(display.hdr) == bytes(hdr)


@pytest.mark.parametrize(("call", "struct"), CALLS)
def test_a_core_may_send_a_larger_struct(call: EnvironmentCall, struct: Struct) -> None:
    buffer = _buffer(struct, 1, sizeof(struct) + EXTRA)

    assert composite(_video()).environment(call, cast(buffer, c_void_p))

    answer = struct.from_buffer(buffer)
    assert (answer.version, answer.size) == (1, sizeof(struct))
    assert bytes(buffer)[sizeof(struct) :] == bytes([FILL]) * EXTRA


@pytest.mark.parametrize(
    ("version", "bytes_short"),
    [(0, 0), (2, 0), (1, 1), (1, 1000)],
    ids=["version-0", "version-2", "one-byte-short", "no-size"],
)
@pytest.mark.parametrize(("call", "struct"), CALLS)
def test_a_bad_header_is_refused(
    call: EnvironmentCall, struct: Struct, version: int, bytes_short: int
) -> None:
    buffer = _buffer(struct, version, max(sizeof(struct) - bytes_short, 0))
    before = bytes(buffer)

    assert not composite(_video()).environment(call, cast(buffer, c_void_p))
    assert bytes(buffer) == before


@pytest.mark.parametrize(
    "call", [EnvironmentCall.GET_HDR_METADATA, EnvironmentCall.GET_DISPLAY_METADATA]
)
def test_null_is_rejected(call: EnvironmentCall) -> None:
    with pytest.raises(ValueError):
        composite(_video()).environment(call, c_void_p(None))


@pytest.mark.parametrize(
    "video",
    [
        pytest.param(PlainVideoDriver(), id="no-protocol"),
        pytest.param(ArrayVideoDriver(display_metadata=None), id="no-display"),
    ],
)
@pytest.mark.parametrize(("call", "struct"), CALLS)
def test_refused_without_metadata(
    call: EnvironmentCall, struct: Struct, video: PlainVideoDriver | ArrayVideoDriver
) -> None:
    buffer = _buffer(struct, 1, sizeof(struct))
    before = bytes(buffer)

    assert not composite(video).environment(call, cast(buffer, c_void_p))
    assert bytes(buffer) == before


def test_the_headers_are_set_for_any_driver() -> None:
    video = _HandMadeDriver()
    env = composite(video)
    hdr = retro_hdr_metadata(version=1, size=sizeof(retro_hdr_metadata))
    display = retro_display_metadata(version=1, size=sizeof(retro_display_metadata))

    assert env_call(env, EnvironmentCall.GET_HDR_METADATA, hdr)
    assert env_call(env, EnvironmentCall.GET_DISPLAY_METADATA, display)

    assert (hdr.version, hdr.size, hdr.max_nits) == (1, sizeof(retro_hdr_metadata), 400)
    assert (display.version, display.size) == (1, sizeof(retro_display_metadata))
    assert (display.hdr.version, display.hdr.size) == (1, sizeof(retro_hdr_metadata))
    assert video.display.version == video.display.hdr.version == 0  # The driver's is untouched
