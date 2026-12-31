"""
Integration tests for the display metadata calls against the ``display_metadata_test`` sample core.

The core makes both calls when the game loads and on each frame;
see ``cores/custom/display_metadata_test/display_metadata_test.c`` for the details.
"""

from __future__ import annotations

from ctypes import Structure, c_uint32, sizeof
from dataclasses import dataclass
from typing import TYPE_CHECKING

import pytest

from libretro.api import (
    RETRO_MEMORY_SYSTEM_RAM,
    HardwareContext,
    HdrOutputMode,
    retro_display_geometry,
    retro_display_metadata,
    retro_hdr_metadata,
)
from libretro.drivers import ArrayVideoDriver, MultiVideoDriver, default_display_metadata
from libretro.session import Session

from .conftest import SampleCoreLoader

if TYPE_CHECKING:
    from libretro.core import Core


@dataclass(init=False)
class DisplayMetadataTestState(Structure):
    """``struct display_metadata_test_state`` in ``display_metadata_test.c``."""

    got_hdr: int
    got_display: int
    hdr: retro_hdr_metadata
    display: retro_display_metadata

    _fields_ = (
        ("got_hdr", c_uint32),
        ("got_display", c_uint32),
        ("hdr", retro_hdr_metadata),
        ("display", retro_display_metadata),
    )


@pytest.fixture
def core(load_core: SampleCoreLoader) -> Core:
    return load_core("custom", "display_metadata_test")


def _state(core: Core) -> DisplayMetadataTestState:
    ram = core.get_memory(RETRO_MEMORY_SYSTEM_RAM)
    assert ram is not None
    return DisplayMetadataTestState.from_buffer_copy(ram)


def _size(width: int, height: int) -> retro_display_metadata:
    display = default_display_metadata()
    display.geo = retro_display_geometry(native_width=width, native_height=height)
    return display


def test_default_session_reports_retroarchs_defaults(core: Core) -> None:
    with Session(core, None) as session:
        session.run()
        state = _state(core)

    assert state.got_hdr and state.got_display
    assert (state.hdr.version, state.hdr.size) == (1, sizeof(retro_hdr_metadata))
    assert (state.display.version, state.display.size) == (1, sizeof(retro_display_metadata))
    assert bytes(state.display.hdr) == bytes(state.hdr)
    assert state.hdr.output_mode == HdrOutputMode.OFF
    assert state.hdr.source_formats == 0
    assert (state.hdr.paper_white_nits, state.hdr.max_nits) == (200, 1000)
    assert state.display.geo.native_width == 0


def test_the_drivers_display_reaches_the_core(core: Core) -> None:
    video = ArrayVideoDriver(display_metadata=_size(1920, 1080))
    with Session(core, None, video=video):
        state = _state(core)

    assert state.got_display
    assert (state.display.geo.native_width, state.display.geo.native_height) == (1920, 1080)


def test_a_display_set_between_frames_reaches_the_core(core: Core) -> None:
    video = ArrayVideoDriver(display_metadata=_size(1920, 1080))
    multi = MultiVideoDriver({HardwareContext.NONE: lambda: video})
    with Session(core, None, video=multi) as session:
        loaded = _state(core)
        video.display_metadata = _size(3840, 2160)
        session.run()
        ran = _state(core)

    assert loaded.display.geo.native_width == 1920
    assert ran.display.geo.native_width == 3840


def test_a_driver_may_refuse_both_calls(core: Core) -> None:
    video = ArrayVideoDriver(display_metadata=None)
    with Session(core, None, video=video) as session:
        session.run()
        state = _state(core)

    assert not state.got_hdr
    assert not state.got_display
    assert state.hdr.paper_white_nits == 0  # The core's zeroes, untouched
    assert state.display.hdr.paper_white_nits == 0
