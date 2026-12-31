"""Unit tests for :class:`.CompositeEnvironmentDriver`'s ``GET_CALENDAR_TIME_INTERFACE``."""

from __future__ import annotations

from ctypes import byref, c_void_p, cast, pointer
from typing import Any, override

import pytest

from libretro.api import (
    EnvironmentCall,
    retro_calendar_time,
    retro_calendar_time_interface,
    retro_calendar_zone,
)
from libretro.ctypes import TypedPointer
from libretro.drivers import (
    ArrayAudioDriver,
    ArrayVideoDriver,
    CalendarDriverV1,
    CompositeEnvironmentDriver,
    IterableInputDriver,
    OffsetCalendarDriver,
)


class EmptyCalendar(CalendarDriverV1):
    """A calendar that claims a given version and has no time or zone."""

    def __init__(self, version: int) -> None:
        self._version = version

    @property
    @override
    def version(self) -> int:
        return self._version

    @property
    @override
    def start_time(self) -> retro_calendar_time | None:
        return None

    @property
    @override
    def current_time(self) -> retro_calendar_time | None:
        return None

    @property
    @override
    def zone(self) -> retro_calendar_zone | None:
        return None


def _env(calendar: CalendarDriverV1 | None) -> CompositeEnvironmentDriver:
    return CompositeEnvironmentDriver(
        audio=ArrayAudioDriver(),
        input=IterableInputDriver(),
        video=ArrayVideoDriver(),
        calendar=calendar,
    )


def _get_interface(
    env: CompositeEnvironmentDriver, interface: retro_calendar_time_interface
) -> bool:
    return env.environment(
        EnvironmentCall.GET_CALENDAR_TIME_INTERFACE, cast(pointer(interface), c_void_p)
    )


def _time_pointer(time: retro_calendar_time) -> TypedPointer[retro_calendar_time]:
    return cast(byref(time), TypedPointer[retro_calendar_time])


def _zone_pointer(zone: retro_calendar_zone) -> TypedPointer[retro_calendar_zone]:
    return cast(byref(zone), TypedPointer[retro_calendar_zone])


def test_without_a_driver_there_is_no_interface() -> None:
    env = _env(None)
    interface = retro_calendar_time_interface(1)

    assert env.calendar is None
    assert not _get_interface(env, interface)
    assert interface.get_start_time is None


@pytest.mark.parametrize("requested", [1, 2, 7])
def test_offset_driver_provides_version_1(requested: int) -> None:
    calendar = OffsetCalendarDriver()
    env = _env(calendar)
    interface = retro_calendar_time_interface(requested)

    assert env.calendar is calendar
    assert _get_interface(env, interface)
    assert interface.interface_version == 1
    assert interface.get_start_time is not None
    assert interface.get_current_time is not None
    assert interface.get_zone is not None


@pytest.mark.parametrize(("requested", "provided"), [(1, 1), (2, 2), (7, 2)])
def test_version_is_never_above_the_cores(requested: int, provided: int) -> None:
    env = _env(EmptyCalendar(2))
    interface = retro_calendar_time_interface(requested)

    assert _get_interface(env, interface)
    assert interface.interface_version == provided


def test_driver_below_version_1_is_unavailable() -> None:
    interface = retro_calendar_time_interface(1)

    assert not _get_interface(_env(EmptyCalendar(0)), interface)
    assert interface.get_start_time is None


def test_null_is_rejected() -> None:
    env = _env(OffsetCalendarDriver())

    with pytest.raises(ValueError):
        env.environment(EnvironmentCall.GET_CALENDAR_TIME_INTERFACE, c_void_p(None))


def test_version_0_is_rejected() -> None:
    env = _env(OffsetCalendarDriver())

    with pytest.raises(ValueError):
        _get_interface(env, retro_calendar_time_interface(0))


def test_functions_fill_in_the_cores_structs() -> None:
    # env owns the function pointers, so it must outlive every call below
    env = _env(OffsetCalendarDriver("2000-01-01T00:00:00+09:00"))
    interface = retro_calendar_time_interface(1)
    assert _get_interface(env, interface)
    assert interface.get_start_time is not None
    assert interface.get_current_time is not None
    assert interface.get_zone is not None

    start = retro_calendar_time()
    assert interface.get_start_time(_time_pointer(start))
    assert (start.sec, start.nsec, start.utc_offset) == (946_652_400, 0, 32_400)

    current = retro_calendar_time()
    assert interface.get_current_time(_time_pointer(current))
    assert current.sec >= start.sec
    assert current.utc_offset == 32_400

    zone = retro_calendar_zone()
    assert interface.get_zone(_zone_pointer(zone))
    assert (zone.standard_offset, zone.name) == (32_400, b"")


def test_missing_values_fail_and_leave_the_structs_alone() -> None:
    env = _env(EmptyCalendar(1))
    interface = retro_calendar_time_interface(1)
    assert _get_interface(env, interface)
    assert interface.get_start_time is not None
    assert interface.get_current_time is not None
    assert interface.get_zone is not None

    time = retro_calendar_time(1, 2, 3)
    assert not interface.get_start_time(_time_pointer(time))
    assert not interface.get_current_time(_time_pointer(time))
    assert (time.sec, time.nsec, time.utc_offset) == (1, 2, 3)

    zone = retro_calendar_zone(4, b"Zone")
    assert not interface.get_zone(_zone_pointer(zone))
    assert (zone.standard_offset, zone.name) == (4, b"Zone")


def test_function_pointers_are_the_same_on_each_call() -> None:
    env = _env(OffsetCalendarDriver())
    first = retro_calendar_time_interface(1)
    second = retro_calendar_time_interface(1)

    assert _get_interface(env, first)
    assert _get_interface(env, second)
    assert first.get_zone is not None
    assert second.get_zone is not None
    assert cast(first.get_zone, c_void_p).value == cast(second.get_zone, c_void_p).value


@pytest.mark.parametrize("calendar", [OffsetCalendarDriver, "2000-01-01"], ids=["class", "str"])
def test_rejects_what_is_not_a_driver(calendar: Any) -> None:
    with pytest.raises(TypeError):
        _env(calendar)
