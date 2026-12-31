"""Unit tests for :class:`~libretro.drivers.OffsetCalendarDriver`."""

from __future__ import annotations

import datetime as dt
import io
import struct
import time
import zoneinfo
from typing import Any, cast, override

import pytest

from libretro.api import retro_calendar_time, retro_calendar_zone
from libretro.drivers import CalendarDriverV1, OffsetCalendarDriver

NOW = 1_800_000_000  # 2027-01-15T08:00:00Z
Y2K = 946_684_800  # 2000-01-01T00:00:00Z


class FakeClock:
    """Stands in for :func:`time.time_ns`."""

    def __init__(self) -> None:
        self.now = NOW * 1_000_000_000 + 123_456_700

    def __call__(self) -> int:
        return self.now


class SummerTime(dt.tzinfo):
    """UTC+1 during daylight saving time."""

    @override
    def utcoffset(self, when: dt.datetime | None) -> dt.timedelta:
        return dt.timedelta(hours=2)

    @override
    def dst(self, when: dt.datetime | None) -> dt.timedelta:
        return dt.timedelta(hours=1)

    @override
    def tzname(self, when: dt.datetime | None) -> str:
        return "TEST"


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> FakeClock:
    clock = FakeClock()
    monkeypatch.setattr(time, "time_ns", clock)
    return clock


def _time(when: retro_calendar_time | None) -> tuple[int, int, int]:
    assert when is not None
    return when.sec, when.nsec, when.utc_offset


def _zone(zone: retro_calendar_zone | None) -> tuple[int, bytes]:
    assert zone is not None
    return zone.standard_offset, zone.name


def test_is_a_version_1_calendar_driver() -> None:
    driver = OffsetCalendarDriver()
    assert isinstance(driver, CalendarDriverV1)
    assert driver.version == 1


def test_default_clock_is_the_system_clock(clock: FakeClock) -> None:
    driver = OffsetCalendarDriver()
    utc_offset = time.localtime(NOW).tm_gmtoff
    assert _time(driver.start_time) == (NOW, 123_456_700, utc_offset)
    assert _zone(driver.zone) == (-time.timezone, b"")

    clock.now += 1_500_000_000
    assert _time(driver.current_time) == (NOW + 1, 623_456_700, utc_offset)
    assert _time(driver.start_time) == (NOW, 123_456_700, utc_offset)


@pytest.mark.parametrize(
    "start",
    [
        "2000-01-01T00:00:00+09:00",
        dt.datetime(2000, 1, 1, tzinfo=dt.timezone(dt.timedelta(hours=9))),
    ],
    ids=["str", "datetime"],
)
def test_clock_starts_at_an_aware_time(clock: FakeClock, start: str | dt.datetime) -> None:
    driver = OffsetCalendarDriver(start)
    utc_offset = 9 * 3600
    assert _time(driver.start_time) == (Y2K - utc_offset, 0, utc_offset)
    assert _zone(driver.zone) == (utc_offset, b"")

    clock.now += 2_000_000_000
    assert _time(driver.current_time) == (Y2K - utc_offset + 2, 0, utc_offset)


@pytest.mark.usefixtures("clock")
def test_naive_starting_time_has_no_zone() -> None:
    driver = OffsetCalendarDriver("2000-01-01T12:00:00")
    assert _time(driver.start_time) == (Y2K + 12 * 3600, 0, 0)
    assert driver.zone is None


def test_starting_time_before_1970(clock: FakeClock) -> None:
    driver = OffsetCalendarDriver("1969-12-31T23:59:59.5Z")
    assert _time(driver.start_time) == (-1, 500_000_000, 0)

    clock.now += 1_000_000_000
    assert _time(driver.current_time) == (0, 500_000_000, 0)


@pytest.mark.usefixtures("clock")
def test_zone_offset_excludes_daylight_saving_time() -> None:
    driver = OffsetCalendarDriver(dt.datetime(2000, 7, 1, tzinfo=SummerTime()))
    assert _time(driver.start_time)[2] == 7200
    assert _zone(driver.zone) == (3600, b"")


@pytest.mark.usefixtures("clock")
def test_zone_name_comes_from_a_retro_calendar_zone() -> None:
    zone = retro_calendar_zone(3600, b"Europe/Berlin")
    driver = OffsetCalendarDriver(dt.datetime(2000, 1, 1, tzinfo=zone))
    assert _zone(driver.zone) == (3600, b"Europe/Berlin")


@pytest.mark.usefixtures("clock")
def test_zone_name_comes_from_a_zoneinfo_key() -> None:
    # A TZif file for a fixed UTC+1, so the test needs no time zone database
    data = (
        b"TZif"
        + bytes(16)
        + struct.pack(">6l", 0, 0, 0, 0, 1, 4)
        + struct.pack(">lBB", 3600, 0, 0)
        + b"CET\0"
    )
    zone = zoneinfo.ZoneInfo.from_file(io.BytesIO(data), key="Europe/Berlin")
    driver = OffsetCalendarDriver(dt.datetime(2000, 1, 1, tzinfo=zone))
    assert _time(driver.start_time)[2] == 3600
    assert _zone(driver.zone) == (3600, b"Europe/Berlin")


def test_held_clock_has_no_current_time(clock: FakeClock) -> None:
    driver = OffsetCalendarDriver("2000-01-01T00:00:00Z", held=True)
    assert driver.held
    assert driver.current_time is None
    assert _time(driver.start_time) == (Y2K, 0, 0)
    assert _zone(driver.zone) == (0, b"")

    clock.now += 1_000_000_000
    driver.held = False
    assert _time(driver.current_time) == (Y2K + 1, 0, 0)


@pytest.mark.parametrize("start", [Y2K, dt.date(2000, 1, 1), b"2000-01-01"])
def test_rejects_a_starting_time_of_the_wrong_type(start: Any) -> None:
    with pytest.raises(TypeError):
        OffsetCalendarDriver(start)


def test_rejects_a_string_that_is_not_a_time() -> None:
    with pytest.raises(ValueError):
        OffsetCalendarDriver("yesterday")


def test_rejects_a_held_that_is_not_a_bool() -> None:
    driver = OffsetCalendarDriver()
    with pytest.raises(TypeError):
        driver.held = cast(Any, 1)

    with pytest.raises(TypeError):
        OffsetCalendarDriver(held=cast(Any, 1))
