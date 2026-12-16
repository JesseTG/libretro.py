"""Unit tests for :class:`.CompositeEnvironmentDriver`'s ``GET_PERF_INTERFACE``."""

from __future__ import annotations

from ctypes import c_void_p, cast, pointer
from typing import override

from libretro.api import CpuFeatures, EnvironmentCall, retro_perf_callback, retro_perf_counter
from libretro.ctypes import TypedPointer
from libretro.drivers import (
    ArrayAudioDriver,
    ArrayVideoDriver,
    CompositeEnvironmentDriver,
    IterableInputDriver,
    PerfDriver,
)


class RecordingPerf(PerfDriver):
    """Returns fixed values and records what happens to counters."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    @override
    def get_time_usec(self) -> int:
        return 1_000_000

    @override
    def get_cpu_features(self) -> CpuFeatures:
        return CpuFeatures.SSE2 | CpuFeatures.AVX

    @override
    def get_perf_counter(self) -> int:
        return 42

    @override
    def perf_register(self, counter: retro_perf_counter) -> None:
        counter.registered = True
        self.calls.append("register")

    @override
    def perf_start(self, counter: retro_perf_counter) -> None:
        self.calls.append("start")

    @override
    def perf_stop(self, counter: retro_perf_counter) -> None:
        self.calls.append("stop")

    @override
    def perf_log(self) -> None:
        self.calls.append("log")


def test_core_can_call_every_perf_function() -> None:
    perf = RecordingPerf()
    # env owns the function pointers, so it must outlive every call below
    env = CompositeEnvironmentDriver(
        audio=ArrayAudioDriver(),
        input=IterableInputDriver(),
        video=ArrayVideoDriver(),
        perf=perf,
    )
    interface = retro_perf_callback()
    assert env.environment(EnvironmentCall.GET_PERF_INTERFACE, cast(pointer(interface), c_void_p))

    assert interface.get_time_usec and interface.get_cpu_features and interface.get_perf_counter
    assert interface.get_time_usec() == 1_000_000
    assert interface.get_cpu_features() == CpuFeatures.SSE2 | CpuFeatures.AVX
    assert interface.get_perf_counter() == 42

    counter = retro_perf_counter(b"frame")
    core_counter = cast(pointer(counter), TypedPointer[retro_perf_counter])
    assert interface.perf_register and interface.perf_start
    assert interface.perf_stop and interface.perf_log
    interface.perf_register(core_counter)
    interface.perf_start(core_counter)
    interface.perf_stop(core_counter)
    interface.perf_log()

    assert counter.registered  # the driver got the core's own counter, not a copy
    assert perf.calls == ["register", "start", "stop", "log"]
