"""
Types for reading calendar time and the time zone from the frontend.

.. seealso::

    :class:`.CalendarDriverV1`
        The :class:`~typing.Protocol` that uses these types to provide a clock to a :class:`.Core`.

    :mod:`libretro.drivers.calendar`
        libretro.py's included :class:`.CalendarDriverV1` implementations.
"""

import datetime as dt
from ctypes import Structure, c_bool, c_char, c_int32, c_int64, c_uint
from dataclasses import dataclass
from typing import override

from libretro.api._utils import NullPointerToNoneMixin
from libretro.ctypes import TypedFunctionPointer, TypedPointer

RETRO_CALENDAR_TIME_INTERFACE_VERSION = 1
"""The newest version of :class:`retro_calendar_time_interface`."""


@dataclass(init=False, slots=True)
class retro_calendar_zone(Structure, dt.tzinfo):
    """
    The time zone of the clock, usable as a :class:`datetime.tzinfo`.

    Corresponds to :c:type:`retro_calendar_zone` in ``libretro.h``.

    Its offset is the standard one,
    as the struct can't tell when daylight saving time applies:

    >>> import datetime as dt
    >>> from libretro.api import retro_calendar_zone
    >>> zone = retro_calendar_zone(3600, b"Europe/Berlin")
    >>> dt.datetime(2026, 7, 1, 12, tzinfo=zone).isoformat()
    '2026-07-01T12:00:00+01:00'
    >>> zone.tzname(None)
    'Europe/Berlin'

    Use :attr:`.retro_calendar_time.datetime` for the right wall-clock time.
    """

    standard_offset: int
    """
    Seconds east of UTC in standard time, DST excluded.

    DST is in effect at a given time
    when that time's :attr:`~.retro_calendar_time.utc_offset` differs from this.
    """

    name: bytes
    """IANA time zone name such as ``b"Europe/London"``, or empty if unknown."""

    _fields_ = (
        ("standard_offset", c_int32),
        ("name", c_char * 64),
    )

    @override
    def utcoffset(self, when: dt.datetime | None) -> dt.timedelta:
        """
        Return :attr:`standard_offset` as a :class:`~datetime.timedelta`.

        :param when: Ignored; the offset is the same for every time.
        :return: The offset east of UTC.
        """
        return dt.timedelta(seconds=self.standard_offset)

    @override
    def dst(self, when: dt.datetime | None) -> None:
        """
        Return :obj:`None`, as the struct can't tell when daylight saving time applies.

        :param when: Ignored.
        :return: :obj:`None`.
        """
        return None

    @override
    def tzname(self, when: dt.datetime | None) -> str:
        """
        Return :attr:`name`, or ``UTC±HH:MM`` if it is empty.

        :param when: Ignored.
        :return: The zone's name.
        """
        if self.name:
            return self.name.decode()

        return dt.timezone(self.utcoffset(when)).tzname(when)

    @override
    def fromutc(self, when: dt.datetime) -> dt.datetime:
        """
        Convert a UTC time to this zone's wall clock.

        Overridden because the inherited method fails when :meth:`dst` returns :obj:`None`.

        :param when: A UTC time whose ``tzinfo`` is this zone.
        :return: The same instant on this zone's wall clock.
        """
        return when + self.utcoffset(when)

    @override
    def __reduce__(self):
        """
        Support :mod:`pickle`, as :class:`datetime.tzinfo` requires.

        >>> import pickle
        >>> from libretro.api import retro_calendar_zone
        >>> pickle.loads(pickle.dumps(retro_calendar_zone(-18000))).standard_offset
        -18000
        """
        return retro_calendar_zone, (self.standard_offset, self.name)

    def __deepcopy__(self, _):
        """
        Return a deep copy of this zone.

        Intended for use with :func:`copy.deepcopy`.
        """
        return retro_calendar_zone(self.standard_offset, self.name)


@dataclass(init=False, slots=True)
class retro_calendar_time(Structure):
    """
    A point in calendar time.

    Corresponds to :c:type:`retro_calendar_time` in ``libretro.h``.
    """

    sec: int
    """UTC seconds since 1970-01-01 00:00:00, without leap seconds."""

    nsec: int
    """
    Nanoseconds past :attr:`sec`, from 0 to 999999999.

    A host that has whole seconds only sets 0.
    """

    utc_offset: int
    """
    Seconds east of UTC for the emulated local clock, DST included.

    Local time is :attr:`sec` + :attr:`utc_offset` read as UTC.
    It does not change while content is loaded.
    """

    _fields_ = (
        ("sec", c_int64),
        ("nsec", c_int32),
        ("utc_offset", c_int32),
    )

    @property
    def datetime(self) -> dt.datetime:
        """
        The time on the emulated local clock, as an aware :class:`~datetime.datetime`.

        Its ``tzinfo`` is a :class:`retro_calendar_zone` made from :attr:`utc_offset`,
        so the wall clock is right during daylight saving time.
        That zone has no name, as a time doesn't carry one.
        :attr:`nsec` is cut to microseconds:

        >>> from libretro.api import retro_calendar_time
        >>> when = retro_calendar_time(sec=0, nsec=1999, utc_offset=3600).datetime
        >>> when.isoformat()
        '1970-01-01T01:00:00.000001+01:00'
        >>> when.tzinfo
        retro_calendar_zone(standard_offset=3600, name=b'')

        :raises OverflowError: If the time is outside the years 1 to 9999.
        :raises ValueError: If :attr:`utc_offset` is not strictly within ±24 hours.
        """
        epoch = dt.datetime(1970, 1, 1, tzinfo=retro_calendar_zone(self.utc_offset))
        local = epoch + dt.timedelta(
            seconds=self.sec + self.utc_offset, microseconds=self.nsec // 1000
        )
        local.utcoffset()  # Reject a bad utc_offset here rather than on first use.
        return local

    def __deepcopy__(self, _):
        """
        Return a deep copy of this time.

        Intended for use with :func:`copy.deepcopy`.
        """
        return retro_calendar_time(self.sec, self.nsec, self.utc_offset)


retro_calendar_get_start_time_t = TypedFunctionPointer[c_bool, [TypedPointer[retro_calendar_time]]]
"""
Get the time at which the content was loaded.

Registered by the :term:`frontend` and called by the :term:`core`.
The value doesn't change while the content stays loaded.
The core advances it by emulated time,
keeps it running across :c:func:`retro_reset` as a battery-backed clock would,
and keeps the result in its savestates,
so netplay peers and input replays, which start from a savestate, see the same clock.
After loading a savestate, the core uses the state's clock and doesn't read this again.

:param time: Filled in on success.
:return: :obj:`False` if no calendar time is available.

Corresponds to :c:type:`retro_calendar_get_start_time_t` in ``libretro.h``.
"""

retro_calendar_get_current_time_t = TypedFunctionPointer[
    c_bool, [TypedPointer[retro_calendar_time]]
]
"""
Get the current time on the same clock as :data:`retro_calendar_get_start_time_t`.

Registered by the :term:`frontend` and called by the :term:`core`.
Fails while the frontend holds the clock fixed,
such as during netplay or while recording or playing an input replay.
The core then advances the start time by emulated time.
If this fails at load, the core doesn't add the time that passed between sessions.

Read it at load, at reset, when writing save data,
or between frames to correct drift from pausing and fast-forwarding.
Reading it on every access to an emulated clock register breaks run-ahead.
Run-ahead, preemptive frames, and rewind re-run frames without holding this clock,
so a re-run frame can read a later time than the original;
emulation must not depend on differences within a frame.

:param time: Filled in on success.
:return: :obj:`False` if the clock is held fixed or no calendar time is available.

Corresponds to :c:type:`retro_calendar_get_current_time_t` in ``libretro.h``.
"""

retro_calendar_get_zone_t = TypedFunctionPointer[c_bool, [TypedPointer[retro_calendar_zone]]]
"""
Get the time zone of the clock.

Registered by the :term:`frontend` and called by the :term:`core`.
Like the start time, it doesn't change while the content stays loaded.
Cores that emulate a time zone setting use it and keep what they use in their savestates;
cores that only need local time use :attr:`~.retro_calendar_time.utc_offset`.

:param zone: Filled in on success.
:return: :obj:`False` if the zone is unknown;
    :obj:`True` with an empty name when only the standard offset is known.

Corresponds to :c:type:`retro_calendar_get_zone_t` in ``libretro.h``.
"""


@dataclass(init=False, slots=True)
class retro_calendar_time_interface(Structure, NullPointerToNoneMixin):
    """
    Functions that read calendar time and the time zone.

    Corresponds to :c:type:`retro_calendar_time_interface` in ``libretro.h``.

    This clock follows the calendar, unlike the performance interface's monotonic timers,
    and need not match the host's: a frontend may offset it or hold it fixed.
    A core may ask for the interface from :c:func:`retro_init` on.
    The functions stay valid until :c:func:`retro_deinit`, never block,
    and may be called from any thread
    between :c:func:`retro_load_game` and :c:func:`retro_unload_game`.

    .. seealso:: :attr:`.EnvironmentCall.GET_CALENDAR_TIME_INTERFACE`
    """

    interface_version: int
    """
    The highest version the core supports, then the version the frontend provides.

    The frontend's is never higher than the core's, and zero is invalid.
    """

    get_start_time: retro_calendar_get_start_time_t | None
    """Gets the time at which the content was loaded."""

    get_current_time: retro_calendar_get_current_time_t | None
    """Gets the current time."""

    get_zone: retro_calendar_get_zone_t | None
    """Gets the time zone."""

    _fields_ = (
        ("interface_version", c_uint),
        ("get_start_time", retro_calendar_get_start_time_t),
        ("get_current_time", retro_calendar_get_current_time_t),
        ("get_zone", retro_calendar_get_zone_t),
    )

    def __deepcopy__(self, _):
        """
        Return a shallow copy.

        >>> import copy
        >>> from libretro.api import retro_calendar_time_interface
        >>> copy.deepcopy(retro_calendar_time_interface(1)).get_zone is None
        True
        """
        return retro_calendar_time_interface(
            self.interface_version,
            self.get_start_time,
            self.get_current_time,
            self.get_zone,
        )


__all__ = [
    "RETRO_CALENDAR_TIME_INTERFACE_VERSION",
    "retro_calendar_time",
    "retro_calendar_zone",
    "retro_calendar_get_start_time_t",
    "retro_calendar_get_current_time_t",
    "retro_calendar_get_zone_t",
    "retro_calendar_time_interface",
]
