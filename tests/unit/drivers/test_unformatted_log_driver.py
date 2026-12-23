"""Unit tests for how :class:`.UnformattedLogDriver` uses loggers and keeps records."""

from __future__ import annotations

import gc
import io
import logging
import weakref
from contextlib import redirect_stderr

import pytest

from libretro.api import LogLevel
from libretro.drivers import UnformattedLogDriver


def test_default_drivers_print_each_message_once() -> None:
    with redirect_stderr(io.StringIO()) as stderr:
        drivers = [UnformattedLogDriver() for _ in range(3)]
        drivers[-1].log(LogLevel.INFO, b"hello\n")

    assert stderr.getvalue() == "hello\n"


def test_drivers_record_only_their_own_messages() -> None:
    first, second = UnformattedLogDriver(), UnformattedLogDriver()
    first.log(LogLevel.INFO, b"first")
    second.log(LogLevel.INFO, b"second")

    assert [r.getMessage() for r in first.records] == ["first"]
    assert [r.getMessage() for r in second.records] == ["second"]


def test_default_driver_can_be_freed() -> None:
    driver = weakref.ref(UnformattedLogDriver())
    gc.collect()
    assert driver() is None


def test_records_include_messages_below_the_loggers_level(
    caplog: pytest.LogCaptureFixture,
) -> None:
    logger = logging.getLogger(__name__)
    logger.setLevel(logging.WARNING)
    driver = UnformattedLogDriver(logger)
    driver.log(LogLevel.DEBUG, b"quiet")
    driver.log(LogLevel.ERROR, b"loud")

    assert [(r.levelno, r.getMessage()) for r in driver.records] == [
        (logging.DEBUG, "quiet"),
        (logging.ERROR, "loud"),
    ]
    assert caplog.messages == ["loud"]
