"""Unit tests for :mod:`libretro.api.calendar`."""

from __future__ import annotations

import copy
import datetime as dt
import pickle
from ctypes import byref, cast, sizeof

import pytest

from libretro.api import (
    RETRO_CALENDAR_TIME_INTERFACE_VERSION,
    retro_calendar_get_current_time_t,
    retro_calendar_time,
    retro_calendar_time_interface,
    retro_calendar_zone,
)
from libretro.ctypes import TypedPointer


def _zone_of(when: dt.datetime) -> retro_calendar_zone:
    zone = when.tzinfo
    assert isinstance(zone, retro_calendar_zone)
    return zone


def test_interface_version() -> None:
    assert RETRO_CALENDAR_TIME_INTERFACE_VERSION == 1


def test_struct_sizes() -> None:
    assert sizeof(retro_calendar_time) == 16
    assert sizeof(retro_calendar_zone) == 68


def test_retro_calendar_time_defaults() -> None:
    time = retro_calendar_time()
    assert time.sec == 0
    assert time.nsec == 0
    assert time.utc_offset == 0


def test_retro_calendar_time_kwarg_init() -> None:
    time = retro_calendar_time(sec=-5, nsec=999, utc_offset=-3600)
    assert time.sec == -5
    assert time.nsec == 999
    assert time.utc_offset == -3600


def test_retro_calendar_time_deepcopy() -> None:
    time = retro_calendar_time(sec=1_700_000_000, nsec=5, utc_offset=7200)
    dup = copy.deepcopy(time)
    assert dup is not time
    assert (dup.sec, dup.nsec, dup.utc_offset) == (1_700_000_000, 5, 7200)


def test_datetime_of_the_epoch_is_the_epoch() -> None:
    assert retro_calendar_time().datetime == dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc)


@pytest.mark.parametrize(
    ("sec", "nsec", "utc_offset", "wall_clock"),
    [
        (0, 0, 0, dt.datetime(1970, 1, 1)),
        (86399, 0, 0, dt.datetime(1970, 1, 1, 23, 59, 59)),
        (-1, 0, 0, dt.datetime(1969, 12, 31, 23, 59, 59)),
        (1_000_000_000, 500_000_000, 0, dt.datetime(2001, 9, 9, 1, 46, 40, 500_000)),
        (0, 0, 3600, dt.datetime(1970, 1, 1, 1)),
        (0, 0, -18000, dt.datetime(1969, 12, 31, 19)),
        (0, 1999, 0, dt.datetime(1970, 1, 1, 0, 0, 0, 1)),
        (0, 999_999_999, 0, dt.datetime(1970, 1, 1, 0, 0, 0, 999_999)),
    ],
)
def test_datetime_wall_clock(
    sec: int, nsec: int, utc_offset: int, wall_clock: dt.datetime
) -> None:
    when = retro_calendar_time(sec, nsec, utc_offset).datetime
    assert when.replace(tzinfo=None) == wall_clock


def test_datetime_is_aware_with_a_nameless_zone() -> None:
    when = retro_calendar_time(sec=0, utc_offset=3600).datetime
    zone = _zone_of(when)
    assert zone.standard_offset == 3600
    assert zone.name == b""
    assert when.utcoffset() == dt.timedelta(hours=1)


@pytest.mark.parametrize("utc_offset", [0, 3600, -18000, 19800, 86399, -86399])
def test_datetime_converts_back_to_sec(utc_offset: int) -> None:
    time = retro_calendar_time(sec=1_700_000_000, nsec=0, utc_offset=utc_offset)
    assert time.datetime.timestamp() == 1_700_000_000
    assert time.datetime.astimezone(dt.timezone.utc) == dt.datetime(
        2023, 11, 14, 22, 13, 20, tzinfo=dt.timezone.utc
    )


@pytest.mark.parametrize("sec", [253_402_300_800, -62_135_596_801, 2**62, -(2**62)])
def test_datetime_outside_years_1_to_9999_overflows(sec: int) -> None:
    with pytest.raises(OverflowError):
        _ = retro_calendar_time(sec=sec).datetime


@pytest.mark.parametrize("utc_offset", [86400, -86400, 100_000])
def test_datetime_rejects_an_offset_of_a_day_or_more(utc_offset: int) -> None:
    with pytest.raises(ValueError):
        _ = retro_calendar_time(utc_offset=utc_offset).datetime


def test_retro_calendar_zone_defaults() -> None:
    zone = retro_calendar_zone()
    assert zone.standard_offset == 0
    assert zone.name == b""


def test_retro_calendar_zone_is_a_tzinfo() -> None:
    assert isinstance(retro_calendar_zone(), dt.tzinfo)


def test_retro_calendar_zone_utcoffset() -> None:
    assert retro_calendar_zone(5400).utcoffset(None) == dt.timedelta(hours=1, minutes=30)


def test_retro_calendar_zone_dst_is_unknown() -> None:
    assert retro_calendar_zone(3600, b"Europe/Berlin").dst(None) is None


def test_retro_calendar_zone_tzname_is_the_name() -> None:
    assert retro_calendar_zone(3600, b"Europe/Berlin").tzname(None) == "Europe/Berlin"


@pytest.mark.parametrize(
    ("offset", "name"),
    [(0, "UTC"), (3600, "UTC+01:00"), (-18000, "UTC-05:00"), (19800, "UTC+05:30")],
)
def test_retro_calendar_zone_tzname_falls_back_to_the_offset(offset: int, name: str) -> None:
    assert retro_calendar_zone(offset).tzname(None) == name


def test_retro_calendar_zone_labels_a_datetime() -> None:
    zone = retro_calendar_zone(3600, b"Europe/Berlin")
    when = dt.datetime(2026, 7, 1, 12, tzinfo=zone)
    assert when.isoformat() == "2026-07-01T12:00:00+01:00"
    assert when.strftime("%Z %z") == "Europe/Berlin +0100"
    assert when.dst() is None


def test_retro_calendar_zone_converts_from_utc() -> None:
    zone = retro_calendar_zone(-18000, b"America/New_York")
    local = dt.datetime(2026, 1, 1, 12, tzinfo=dt.timezone.utc).astimezone(zone)
    assert local.isoformat() == "2026-01-01T07:00:00-05:00"
    assert local.tzinfo is zone


def test_retro_calendar_zone_pickle_round_trip() -> None:
    zone = retro_calendar_zone(-18000, b"America/New_York")
    dup = pickle.loads(pickle.dumps(zone))
    assert isinstance(dup, retro_calendar_zone)
    assert dup.standard_offset == -18000
    assert dup.name == b"America/New_York"


def test_retro_calendar_zone_deepcopy() -> None:
    zone = retro_calendar_zone(3600, b"Europe/Berlin")
    dup = copy.deepcopy(zone)
    assert dup is not zone
    assert dup.standard_offset == 3600
    assert dup.name == b"Europe/Berlin"


def test_retro_calendar_time_interface_defaults() -> None:
    iface = retro_calendar_time_interface()
    assert iface.interface_version == 0
    assert iface.get_start_time is None
    assert iface.get_current_time is None
    assert iface.get_zone is None


def test_retro_calendar_time_interface_deepcopy() -> None:
    iface = retro_calendar_time_interface(RETRO_CALENDAR_TIME_INTERFACE_VERSION)
    dup = copy.deepcopy(iface)
    assert dup is not iface
    assert dup.interface_version == RETRO_CALENDAR_TIME_INTERFACE_VERSION
    assert dup.get_zone is None


def test_retro_calendar_time_interface_calls_back_into_python() -> None:
    @retro_calendar_get_current_time_t
    def get_current_time(time: TypedPointer[retro_calendar_time]) -> bool:
        time.contents.sec = 86400
        time.contents.utc_offset = 3600
        return True

    iface = retro_calendar_time_interface(
        RETRO_CALENDAR_TIME_INTERFACE_VERSION, get_current_time=get_current_time
    )
    assert iface.get_current_time is not None

    time = retro_calendar_time()
    assert iface.get_current_time(cast(byref(time), TypedPointer[retro_calendar_time]))
    assert time.datetime.replace(tzinfo=None) == dt.datetime(1970, 1, 2, 1)
