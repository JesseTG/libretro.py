"""
A log driver that applies the ``printf``-style arguments of core messages.

.. seealso::

    :mod:`libretro.api.log`
        Defines the log callback structure this driver implements.
"""

import gc
import sys
from collections.abc import Callable
from contextlib import suppress
from ctypes import CDLL, c_size_t
from logging import Logger
from queue import Empty, SimpleQueue
from threading import Lock
from typing import override
from weakref import WeakMethod

from libretro._library import find_shared_library, shared_library_name
from libretro.api.log import retro_log_printf_t

from .unformatted import UnformattedLogDriver


class _CallbackPool:
    """Lends out the C functions in ``formatted.c``, each to one environment driver at a time."""

    def __init__(self):
        path = find_shared_library("libretro.drivers.log", "_formatted")
        if path is None:
            raise ImportError(
                f"FormattedLogDriver needs compiled code "
                f"that isn't bundled with this libretro.py installation "
                f"(looked for {shared_library_name('_formatted')} alongside libretro/drivers/log/). "
                f"Install a platform-specific libretro.py wheel for {sys.platform}, "
                f"or use UnformattedLogDriver."
            )

        library = CDLL(str(path))
        count = c_size_t.in_dll(library, "libretro_py_log_slot_count").value
        slots = retro_log_printf_t * count
        self._callbacks = slots.in_dll(library, "libretro_py_log_callbacks")
        self._sinks = slots.in_dll(library, "libretro_py_log_sinks")
        self._free: SimpleQueue[int] = SimpleQueue()  # Safe for _reclaim to use mid-collection
        for slot in range(count):
            self._free.put(slot)

    def borrow(self, log: Callable[[int, bytes], None]) -> retro_log_printf_t:
        slot = self._take_slot()

        # Weak, because a strong reference from here would keep the environment driver forever
        method = WeakMethod(log, lambda _: self._reclaim(slot))

        def sink(level: int, message: bytes) -> None:
            if target := method():
                target(level, message)

        self._sinks[slot] = retro_log_printf_t(sink)
        return self._callbacks[slot]

    def _take_slot(self) -> int:
        with suppress(Empty):
            return self._free.get_nowait()

        # Environment drivers are in reference cycles,
        # so dead ones keep their slots until they're collected.
        # gc.collect() does nothing if another thread is already collecting, so keep trying.
        for _ in range(10):
            gc.collect()
            with suppress(Empty):
                return self._free.get(timeout=0.1)

        raise RuntimeError(f"All {len(self._sinks)} of FormattedLogDriver's callbacks are in use")

    def _reclaim(self, slot: int) -> None:
        self._sinks[slot] = retro_log_printf_t()
        self._free.put(slot)


_pool: _CallbackPool | None = None
_pool_lock = Lock()


def _get_pool() -> _CallbackPool:
    global _pool
    with _pool_lock:
        if _pool is None:
            _pool = _CallbackPool()

        return _pool


class FormattedLogDriver(UnformattedLogDriver):
    """
    A :class:`.LogDriver` that applies the ``printf``-style arguments of core log messages
    before forwarding them to a Python :class:`~logging.Logger`.

    Gives the core a variadic function written in C,
    which passes each finished message to :meth:`log`.

    .. warning::
        As in C, a ``%`` in a format string starts a conversion.
        A core with finished messages to log must pass them as arguments to ``"%s"``,
        not as format strings.
    """

    @override
    def __init__(self, logger: Logger | None = None):
        """
        :param logger: An existing :class:`~logging.Logger` to forward messages to.
            If :obj:`None`, uses the same default as :class:`.UnformattedLogDriver`.
        :raises ImportError: If this libretro.py installation has no compiled code,
            e.g. because it came from the ``py3-none-any`` wheel.
        """
        _get_pool()  # Raise now, not once the core asks for the log interface
        super().__init__(logger)

    def make_callback(self, log: Callable[[int, bytes], None]) -> retro_log_printf_t:
        """
        Return a variadic C function for a core to log messages with.

        Called by :class:`.CompositeEnvironmentDriver`
        when the core requests the log interface.

        :param log: The bound method to call with each message's level and finished text.
            Once its object is gone, the returned function does nothing.
        :return: A function pointer for :attr:`.retro_log_callback.log`.
        :raises RuntimeError: If 64 environment drivers are already using such functions.

        .. seealso::

            :data:`~libretro.api.log.retro_log_printf_t`
                The C function pointer type of the returned function.
        """
        return _get_pool().borrow(log)


__all__ = ["FormattedLogDriver"]
