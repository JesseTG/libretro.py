"""
Unit tests for :class:`.CompositeEnvironmentDriver`'s ``GET_LOG_INTERFACE``.

``tests/integration/test_log_driver.py`` covers the formatting itself,
since only compiled code calls variadic functions the way that cores do.
"""

from __future__ import annotations

import gc
import threading
import time
import weakref
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from ctypes import c_void_p, cast, pointer
from typing import Any, override

import pytest

from libretro._library import find_shared_library
from libretro.api import EnvironmentCall, LogLevel, retro_log_callback
from libretro.drivers import (
    ArrayAudioDriver,
    ArrayVideoDriver,
    CompositeEnvironmentDriver,
    IterableInputDriver,
    LogDriver,
)


class RecordingLogDriver(LogDriver):
    def __init__(self) -> None:
        self.messages: list[bytes] = []

    @override
    def log(self, level: LogLevel, fmt: bytes) -> None:
        self.messages.append(fmt)


@pytest.fixture
def driver() -> RecordingLogDriver:
    if not find_shared_library("libretro", "_libretropy"):
        pytest.skip("libretro.py was installed without compiled code")

    return RecordingLogDriver()


@pytest.fixture
def no_automatic_gc() -> Iterator[None]:
    gc.disable()
    yield
    gc.enable()


def make_env(log: LogDriver) -> CompositeEnvironmentDriver:
    return CompositeEnvironmentDriver(
        audio=ArrayAudioDriver(),
        input=IterableInputDriver(),
        video=ArrayVideoDriver(),
        log=log,
    )


def get_callback(env: CompositeEnvironmentDriver) -> Any:
    """Return ``env``'s log callback, typed to allow variadic arguments."""
    interface = retro_log_callback()
    assert env.environment(EnvironmentCall.GET_LOG_INTERFACE, cast(pointer(interface), c_void_p))
    return interface.log


def test_callback_applies_arguments(driver: RecordingLogDriver) -> None:
    env = make_env(driver)
    get_callback(env)(LogLevel.INFO, b"%s has %d lives", b"Player 1", 3)
    assert driver.messages == [b"Player 1 has 3 lives"]


def test_null_format_string_reaches_driver(driver: RecordingLogDriver) -> None:
    env = make_env(driver)
    get_callback(env)(LogLevel.INFO, None)
    assert driver.messages == [None]


def test_environment_drivers_can_share_a_log_driver(driver: RecordingLogDriver) -> None:
    first, second = make_env(driver), make_env(driver)
    get_callback(first)(LogLevel.INFO, b"%d", 1)
    get_callback(second)(LogLevel.INFO, b"%d", 2)
    assert driver.messages == [b"1", b"2"]


def test_threads_can_log_at_once(driver: RecordingLogDriver) -> None:
    env = make_env(driver)
    log = get_callback(env)
    with ThreadPoolExecutor(8) as pool:
        for i in range(1000):
            pool.submit(log, LogLevel.INFO, b"%d %0*d", i, 2000, i)

    expected = [b"%d %02000d" % (i, i) for i in range(1000)]
    assert sorted(driver.messages) == sorted(expected)


def test_callback_does_nothing_without_its_environment_driver(driver: RecordingLogDriver) -> None:
    env = make_env(driver)
    log = get_callback(env)
    env_ref = weakref.ref(env)

    del env
    gc.collect()
    assert env_ref() is None, "The callback shouldn't keep the environment driver alive"

    log(LogLevel.INFO, b"%d", 1)
    assert not driver.messages


@pytest.mark.usefixtures("no_automatic_gc")
def test_dead_environment_drivers_give_up_their_callbacks(driver: RecordingLogDriver) -> None:
    for i in range(200):
        env = make_env(driver)
        get_callback(env)(LogLevel.INFO, b"%d", i)

    assert driver.messages == [b"%d" % i for i in range(200)]


@pytest.mark.usefixtures("no_automatic_gc")
def test_waits_for_a_garbage_collection_on_another_thread(driver: RecordingLogDriver) -> None:
    class Cycle:
        def __init__(self) -> None:
            self.itself = self

    def stall(_: object) -> None:
        collecting.set()
        time.sleep(0.5)

    collecting = threading.Event()
    cycle_ref = weakref.ref(Cycle(), stall)
    collector = threading.Thread(target=gc.collect)
    collector.start()
    assert collecting.wait(10)

    # Until that thread is done, gc.collect() returns without collecting anything
    for _ in range(200):
        get_callback(make_env(driver))

    collector.join()
    assert cycle_ref() is None


def test_too_many_environment_drivers(driver: RecordingLogDriver) -> None:
    envs: list[CompositeEnvironmentDriver] = []
    with pytest.raises(RuntimeError, match="at once"):
        for _ in range(200):
            env = make_env(driver)
            get_callback(env)
            envs.append(env)

    # The ones that did get a callback still work
    get_callback(envs[0])(LogLevel.INFO, b"%d", 1)
    get_callback(envs[-1])(LogLevel.INFO, b"%d", 2)
    assert driver.messages == [b"1", b"2"]


def test_driver_receives_format_strings_without_compiled_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def find_nothing(_package: str, _stem: str) -> None:
        return None

    monkeypatch.setattr("libretro.drivers.environment._log._pool", None)
    monkeypatch.setattr("libretro.drivers.environment._log.find_shared_library", find_nothing)
    driver = RecordingLogDriver()
    env = make_env(driver)
    get_callback(env)(LogLevel.INFO, b"%s has %d lives", b"Player 1", 3)
    assert driver.messages == [b"%s has %d lives"]
