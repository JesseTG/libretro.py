"""Shared protocol types used by multiple driver families."""

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from libretro.api.av import retro_system_av_info


@runtime_checkable
class AvDriver(Protocol):
    """
    A driver that needs the core's geometry and timing.

    .. seealso::

        :mod:`libretro.api.av`
            The matching :mod:`ctypes` types.
    """

    @property
    @abstractmethod
    def system_av_info(self) -> retro_system_av_info | None:
        """
        A copy of the core's geometry and timing,
        or :obj:`None` if they haven't been set yet.

        :class:`.Session` sets this after the core loads content.
        Setting it copies the value and reinitializes the driver if necessary.

        :raises TypeError: If set to anything other than a :class:`.retro_system_av_info`.

        .. seealso::

            :attr:`.EnvironmentCall.SET_SYSTEM_AV_INFO`
                The environment call that sets this property while the core runs.
        """
        ...

    @system_av_info.setter
    @abstractmethod
    def system_av_info(self, av_info: retro_system_av_info) -> None:
        """See :attr:`system_av_info`."""
        ...


@runtime_checkable
class Pollable(Protocol):
    """A type that can be polled for an update once per frame."""

    @abstractmethod
    def poll(self) -> None:
        """Poll the driver for an update."""
        ...


__all__ = ("AvDriver", "Pollable")
