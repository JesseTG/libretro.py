"""Integration tests for the log drivers against cores that log ``printf``-style messages."""

from __future__ import annotations

from typing import override

import pytest

from libretro.api import LogLevel
from libretro.drivers import FormattedLogDriver
from libretro.error import CallbackExceptionGroup
from libretro.session import Session

from .conftest import SampleCoreLoader

LOG_TEST_MESSAGES = [
    (LogLevel.DEBUG, b"no arguments\n"),
    (LogLevel.INFO, b"one string\n"),
    (LogLevel.WARNING, b"100% of 100%"),
    (LogLevel.ERROR, b"c    42|42   |00042 0x2a"),
    (LogLevel.INFO, b"-9223372036854775808 18446744073709551615 -1"),
    (LogLevel.INFO, b"1 2 3 4 5 6 7 8 9 10 11 12"),
    (LogLevel.INFO, b"0.5 1.5 2.5 3.5 4.5 5.5 6.5 7.5 8.5 9.5"),
    (LogLevel.INFO, b"1 0.25 two 2.25 3 4.25 five 6.25"),
    (LogLevel.INFO, b"7".rjust(5000, b"0")),
]


class RecordingLogDriver(FormattedLogDriver):
    def __init__(self) -> None:
        super().__init__()
        self.messages: list[tuple[LogLevel, bytes]] = []

    @override
    def log(self, level: LogLevel, fmt: bytes) -> None:
        self.messages.append((level, fmt))


def test_formatted_log_driver_applies_arguments(load_core: SampleCoreLoader) -> None:
    core = load_core("custom", "log_test")
    log = RecordingLogDriver()
    with Session(core, None, log=log):
        pass

    assert log.messages == LOG_TEST_MESSAGES


def test_formatted_log_driver_forwards_to_logger(
    load_core: SampleCoreLoader, caplog: pytest.LogCaptureFixture
) -> None:
    core = load_core("tests", "test_advanced")
    with caplog.at_level("DEBUG", "libretro"), Session(core, None, log=FormattedLogDriver):
        pass

    # The core logs the same text twice, once without arguments and once with
    assert caplog.messages == ["0123 test", "0123 test"]


def test_simultaneous_sessions_log_separately(load_core: SampleCoreLoader) -> None:
    outer_core, inner_core = load_core("tests", "test_advanced"), load_core("custom", "log_test")
    outer, inner = RecordingLogDriver(), RecordingLogDriver()
    with Session(outer_core, None, log=outer), Session(inner_core, None, log=inner):
        pass

    assert outer.messages == [(LogLevel.DEBUG, b"0123 test")] * 2
    assert inner.messages == LOG_TEST_MESSAGES


def test_exceptions_in_formatted_log_driver_reach_session(load_core: SampleCoreLoader) -> None:
    class BrokenLogDriver(FormattedLogDriver):
        @override
        def log(self, level: LogLevel, fmt: bytes) -> None:
            raise ValueError(fmt)

    session = Session(load_core("tests", "test_advanced"), None, log=BrokenLogDriver())
    with pytest.raises(CallbackExceptionGroup) as exc_info, session:
        pass

    assert [e.args for e in exc_info.value.exceptions] == [(b"0123 test",)] * 2
