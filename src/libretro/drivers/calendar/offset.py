"""
A calendar driver whose clock is the system's, moved by a fixed offset.

.. seealso::

    :mod:`libretro.api.calendar`
        Defines the calendar structures this driver reports.
"""

import datetime as dt
import time
from typing import override

from libretro.api.calendar import retro_calendar_time, retro_calendar_zone

from .driver import CalendarDriverV1

_EPOCH = dt.datetime(1970, 1, 1, tzinfo=dt.UTC)
_NS_PER_SEC = 1_000_000_000


class OffsetCalendarDriver(CalendarDriverV1):
    """
    A :class:`.CalendarDriverV1` whose clock is the system clock plus a fixed offset.

    The offset is set when the driver is created,
    so the clock reads the starting time then and advances with the system clock.
    The start time, its UTC offset, and the zone never change.

    Without a starting time, the clock and the zone are the system's,
    though the zone has no name.

    An aware starting time gives the clock its UTC offset and zone:

    >>> from libretro.drivers import OffsetCalendarDriver
    >>> driver = OffsetCalendarDriver("2000-01-01T00:00:00+09:00")
    >>> driver.start_time
    retro_calendar_time(sec=946652400, nsec=0, utc_offset=32400)
    >>> driver.zone
    retro_calendar_zone(standard_offset=32400, name=b'')

    A naive one is read as written, and the clock has no zone:

    >>> driver = OffsetCalendarDriver("2000-01-01T00:00:00")
    >>> driver.start_time
    retro_calendar_time(sec=946684800, nsec=0, utc_offset=0)
    >>> driver.zone is None
    True
    """

    def __init__(self, start_time: dt.datetime | str | None = None, held: bool = False):
        """
        :param start_time: The clock's time when the driver is created.
            A :class:`str` must be in a format that :meth:`datetime.datetime.fromisoformat` accepts.
            The zone's name comes from the ``tzinfo``
            if it is a :class:`~zoneinfo.ZoneInfo` or :class:`.retro_calendar_zone`.
            Defaults to the system's time.
        :param held: The initial value of :attr:`held`.
        :raises TypeError: If ``start_time`` or ``held`` has the wrong type.
        :raises ValueError: If ``start_time`` is a :class:`str` that isn't a date and time.
        """
        self.held = held
        now = time.time_ns()

        match start_time:
            case None:
                start = now
                utc_offset = time.localtime(now // _NS_PER_SEC).tm_gmtoff
                # The current offset may include DST, so it isn't the standard one
                zone = retro_calendar_zone(-time.timezone)
            case str():
                start, utc_offset, zone = _split_start_time(dt.datetime.fromisoformat(start_time))
            case dt.datetime():
                start, utc_offset, zone = _split_start_time(start_time)
            case _:
                raise TypeError(
                    f"Expected a datetime, str, or None; got {type(start_time).__name__}"
                )

        self._offset = start - now
        self._utc_offset = utc_offset
        self._start_time = _calendar_time(start, utc_offset)
        self._zone = zone

    @property
    @override
    def version(self) -> int:
        return 1

    @property
    @override
    def start_time(self) -> retro_calendar_time:
        return self._start_time

    @property
    @override
    def current_time(self) -> retro_calendar_time | None:
        if self._held:
            return None

        return _calendar_time(time.time_ns() + self._offset, self._utc_offset)

    @property
    @override
    def zone(self) -> retro_calendar_zone | None:
        return self._zone

    @property
    def held(self) -> bool:
        """
        Whether the clock is held fixed,
        as a frontend holds it during netplay or an input replay.

        While :obj:`True`, :attr:`current_time` is :obj:`None`.
        :attr:`start_time` and :attr:`zone` stay readable.

        :raises TypeError: If set to something other than a :class:`bool`.
        """
        return self._held

    @held.setter
    def held(self, value: bool) -> None:
        if not isinstance(value, bool):
            raise TypeError(f"Expected a bool, got: {type(value).__name__}")

        self._held = value


def _split_start_time(start: dt.datetime) -> tuple[int, int, retro_calendar_zone | None]:
    """Return the start in nanoseconds since the epoch, its UTC offset, and its zone."""
    offset = start.utcoffset()
    if offset is None:
        utc_offset = 0
        zone = None
        start = start.replace(tzinfo=dt.UTC)
    else:
        utc_offset = offset // dt.timedelta(seconds=1)
        standard = offset - (start.dst() or dt.timedelta())
        zone = retro_calendar_zone(standard // dt.timedelta(seconds=1), _zone_name(start.tzinfo))

    nanoseconds = (start - _EPOCH) // dt.timedelta(microseconds=1) * 1000
    return nanoseconds, utc_offset, zone


def _zone_name(tzinfo: dt.tzinfo | None) -> bytes:
    if isinstance(tzinfo, retro_calendar_zone):
        return tzinfo.name

    # ZoneInfo.key, read without importing zoneinfo, which would slow down `import libretro`
    key = getattr(tzinfo, "key", None)
    return key.encode() if isinstance(key, str) else b""


def _calendar_time(nanoseconds: int, utc_offset: int) -> retro_calendar_time:
    sec, nsec = divmod(nanoseconds, _NS_PER_SEC)
    return retro_calendar_time(sec, nsec, utc_offset)


__all__ = ("OffsetCalendarDriver",)
