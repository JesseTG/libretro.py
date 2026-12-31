"""
Integration tests for the calendar driver against the ``calendar_test`` sample core.

The core calls the interface's functions when the game loads and on each frame;
see ``cores/custom/calendar_test/calendar_test.c`` for the details.
"""

from __future__ import annotations

import datetime as dt
import time
from ctypes import Structure, c_uint32
from dataclasses import dataclass
from typing import TYPE_CHECKING, assert_type

import pytest

from libretro.api import RETRO_MEMORY_SYSTEM_RAM, retro_calendar_time, retro_calendar_zone
from libretro.drivers import OffsetCalendarDriver
from libretro.session import Session

from .conftest import SampleCoreLoader

if TYPE_CHECKING:
    from libretro.core import Core

Y2K = 946_684_800  # 2000-01-01T00:00:00Z


@dataclass(init=False)
class CalendarTestState(Structure):
    """``struct calendar_test_state`` in ``calendar_test.c``."""

    got_interface: int
    interface_version: int
    got_start_time: int
    got_current_time: int
    got_zone: int
    start_time: retro_calendar_time
    current_time: retro_calendar_time
    zone: retro_calendar_zone

    _fields_ = (
        ("got_interface", c_uint32),
        ("interface_version", c_uint32),
        ("got_start_time", c_uint32),
        ("got_current_time", c_uint32),
        ("got_zone", c_uint32),
        ("start_time", retro_calendar_time),
        ("current_time", retro_calendar_time),
        ("zone", retro_calendar_zone),
    )


@pytest.fixture
def core(load_core: SampleCoreLoader) -> Core:
    return load_core("custom", "calendar_test")


def _state(core: Core) -> CalendarTestState:
    ram = core.get_memory(RETRO_MEMORY_SYSTEM_RAM)
    assert ram is not None
    return CalendarTestState.from_buffer_copy(ram)


def _fields(when: retro_calendar_time) -> tuple[int, int, int]:
    return when.sec, when.nsec, when.utc_offset


def _nanoseconds(when: retro_calendar_time) -> int:
    return when.sec * 1_000_000_000 + when.nsec


def test_core_reads_the_calendar(core: Core) -> None:
    calendar = OffsetCalendarDriver("2000-01-01T00:00:00+09:00")
    with Session(core, None, calendar=calendar) as session:
        assert session.calendar is calendar
        loaded = _state(core)
        time.sleep(0.05)  # Python 3.12's clock on Windows moves in 16 ms steps
        session.run()
        ran = _state(core)

    assert loaded.got_interface
    assert loaded.interface_version == 1
    assert loaded.got_start_time and loaded.got_current_time and loaded.got_zone

    start = (Y2K - 9 * 3600, 0, 9 * 3600)
    assert _fields(loaded.start_time) == start
    assert _fields(ran.start_time) == start
    assert _nanoseconds(ran.current_time) > _nanoseconds(loaded.current_time)
    assert loaded.current_time.sec >= start[0]
    assert ran.current_time.utc_offset == 9 * 3600
    assert (ran.zone.standard_offset, ran.zone.name) == (9 * 3600, b"")


def test_default_calendar_is_the_system_clock(core: Core) -> None:
    before = time.time_ns()
    with Session(core, None) as session:
        assert_type(session.calendar, OffsetCalendarDriver)
        session.run()
        state = _state(core)
    after = time.time_ns()

    assert state.got_start_time and state.got_current_time and state.got_zone
    start, current = _nanoseconds(state.start_time), _nanoseconds(state.current_time)
    assert before <= start <= current <= after
    assert state.current_time.utc_offset == time.localtime().tm_gmtoff
    assert state.zone.standard_offset == -time.timezone


@pytest.mark.parametrize(
    "start",
    [
        "2000-01-01T00:00:00-05:00",
        dt.datetime(2000, 1, 1, tzinfo=dt.timezone(dt.timedelta(hours=-5))),
    ],
    ids=["str", "datetime"],
)
def test_session_accepts_a_starting_time(core: Core, start: str | dt.datetime) -> None:
    with Session(core, None, calendar=start) as session:
        assert_type(session.calendar, OffsetCalendarDriver)
        state = _state(core)

    assert _fields(state.start_time) == (Y2K + 5 * 3600, 0, -5 * 3600)


def test_no_calendar_driver(core: Core) -> None:
    with Session(core, None, calendar=None) as session:
        assert session.calendar is None
        session.run()
        state = _state(core)

    assert not state.got_interface
    assert not state.got_start_time


def test_held_clock_has_no_current_time(core: Core) -> None:
    calendar = OffsetCalendarDriver("2000-01-01T00:00:00Z", held=True)
    with Session(core, None, calendar=calendar) as session:
        held = _state(core)
        calendar.held = False
        session.run()
        released = _state(core)

    assert held.got_start_time and held.got_zone
    assert not held.got_current_time
    assert released.got_current_time
    assert released.current_time.sec >= Y2K


def test_naive_starting_time_has_no_zone(core: Core) -> None:
    with Session(core, None, calendar="2000-01-01T00:00:00"):
        state = _state(core)

    assert not state.got_zone
    assert _fields(state.start_time) == (Y2K, 0, 0)
