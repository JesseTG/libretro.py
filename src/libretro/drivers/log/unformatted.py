"""
A log driver that forwards core messages to Python's :mod:`logging` module.

.. seealso::

    :mod:`libretro.api.log`
        Defines the log callback structure this driver implements.
"""

import logging
import sys
from collections.abc import Sequence
from logging import Logger, LogRecord
from typing import TextIO, override

from libretro.api.log import LogLevel

from .driver import LogDriver


class _StderrHandler(logging.StreamHandler[TextIO]):
    """Writes to whatever :data:`sys.stderr` is at the time, since this outlives redirections."""

    @override
    def emit(self, record: LogRecord) -> None:
        self.stream = sys.stderr
        super().emit(record)


_stderr_handler = _StderrHandler()


class UnformattedLogDriver(LogDriver):
    """
    A :class:`.LogDriver` that forwards core log messages
    to a Python :class:`~logging.Logger`.

    All received messages are also stored in :attr:`records`
    for later inspection.

    .. seealso::

        :class:`.FormattedLogDriver`
            Also applies each message's ``printf``-style arguments, but needs compiled code.
    """

    _logger: Logger

    def __init__(self, logger: Logger | None = None):
        """
        :param logger: An existing :class:`~logging.Logger` to forward messages to.
            If :obj:`None`, uses the logger named ``"libretro"``,
            which writes to :data:`sys.stderr` at :data:`~logging.DEBUG` level.
        """
        self._records: list[LogRecord] = []
        if logger:
            self._logger = logger
        else:
            self._logger = logging.getLogger("libretro")
            self._logger.setLevel(logging.DEBUG)
            self._logger.addHandler(_stderr_handler)  # Does nothing if it's already there

    @property
    def records(self) -> Sequence[LogRecord]:
        """
        Records of every message this driver received, in order,
        including those below the logger's level.
        """
        return self._records

    @override
    def log(self, level: LogLevel, fmt: bytes) -> None:
        message = fmt.decode(errors="replace").rstrip()
        path, line, function, _ = self._logger.findCaller()
        record = self._logger.makeRecord(
            self._logger.name, level.logging_level, path, line, message, (), None, function
        )
        # Not done with a filter on the logger, which other drivers may share
        self._records.append(record)
        if self._logger.isEnabledFor(record.levelno):
            self._logger.handle(record)


__all__ = ["UnformattedLogDriver"]
