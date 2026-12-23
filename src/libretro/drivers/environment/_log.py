"""Makes the functions that cores log messages with."""

from __future__ import annotations

import gc
from collections.abc import Callable
from contextlib import suppress
from ctypes import CDLL, c_size_t
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Lock
from weakref import WeakMethod

from libretro._library import find_shared_library
from libretro.api.log import retro_log_printf_t


class _CallbackPool:
    """Lends out the C functions in ``_log.c``, each to one environment driver at a time."""

    def __init__(self, path: Path):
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

        raise RuntimeError(
            f"At most {len(self._sinks)} environment drivers can use the log interface at once (this is a limit of ctypes)"
        )

    def _reclaim(self, slot: int) -> None:
        self._sinks[slot] = retro_log_printf_t()
        self._free.put(slot)


_pool: _CallbackPool | None = None
_pool_lock = Lock()  # A second pool would lend out the same functions


def _get_pool() -> _CallbackPool | None:
    global _pool
    with _pool_lock:
        if _pool is None and (path := find_shared_library("libretro", "_libretropy")):
            _pool = _CallbackPool(path)

        return _pool


def make_log_callback(log: Callable[[int, bytes], None]) -> retro_log_printf_t:
    """
    Return a function for a core to log messages with.

    It applies each message's ``printf``-style arguments,
    unless libretro.py was installed without compiled code.

    :param log: The bound method to call with each message's level and text.
    :return: A function pointer for :attr:`.retro_log_callback.log`.
    :raises RuntimeError: If too many living environment drivers already have one.
    """
    pool = _get_pool()
    return pool.borrow(log) if pool else retro_log_printf_t(log)
