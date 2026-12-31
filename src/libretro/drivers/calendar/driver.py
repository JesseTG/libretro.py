"""
Protocol definition for the calendar driver interface.

.. seealso::

    :mod:`libretro.api.calendar`
        Provides the calendar structures that :class:`.CalendarDriverV1` implementations report.
"""

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from libretro.api.calendar import retro_calendar_time, retro_calendar_zone


@runtime_checkable
class CalendarDriverV1(Protocol):
    """
    Protocol for drivers that report calendar time and the time zone to the core.

    Cores read them through the functions
    that ``RETRO_ENVIRONMENT_GET_CALENDAR_TIME_INTERFACE`` provides.
    A later version of the interface gets its own protocol,
    which extends this one.

    .. seealso::

        :class:`~libretro.api.calendar.retro_calendar_time_interface`
            The functions that this driver's properties implement.
    """

    @property
    @abstractmethod
    def version(self) -> int:
        """
        The newest version of the calendar time interface that this driver implements.

        ``1`` for a driver that implements only this protocol.
        """
        ...

    @property
    @abstractmethod
    def start_time(self) -> retro_calendar_time | None:
        """
        The time at which the content was loaded,
        or :obj:`None` if no calendar time is available.

        It must not change while the content stays loaded.

        .. seealso::

            :data:`~libretro.api.calendar.retro_calendar_get_start_time_t`
        """
        ...

    @property
    @abstractmethod
    def current_time(self) -> retro_calendar_time | None:
        """
        The current time on the same clock as :attr:`start_time`,
        or :obj:`None` if no calendar time is available.

        .. seealso::

            :data:`~libretro.api.calendar.retro_calendar_get_current_time_t`
        """
        ...

    @property
    @abstractmethod
    def zone(self) -> retro_calendar_zone | None:
        """
        The time zone of the clock,
        or :obj:`None` if it is unknown.

        It must not change while the content stays loaded.

        .. seealso::

            :data:`~libretro.api.calendar.retro_calendar_get_zone_t`
        """
        ...


__all__ = [
    "CalendarDriverV1",
]
