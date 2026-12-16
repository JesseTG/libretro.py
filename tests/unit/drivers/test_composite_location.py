"""Unit tests for :class:`.CompositeEnvironmentDriver`'s ``GET_LOCATION_INTERFACE``."""

from __future__ import annotations

from ctypes import addressof, c_void_p, cast, memset, pointer, sizeof

from libretro.api import (
    EnvironmentCall,
    retro_location_callback,
    retro_location_lifetime_status_t,
)
from libretro.drivers import (
    ArrayAudioDriver,
    ArrayVideoDriver,
    CompositeEnvironmentDriver,
    IterableInputDriver,
    Position,
)


class StubLocation:
    """A :class:`.LocationDriver` that only holds what it's given."""

    def __init__(self) -> None:
        self.initialized: retro_location_lifetime_status_t | None = None
        self.deinitialized: retro_location_lifetime_status_t | None = None

    def start(self) -> bool:
        return True

    def stop(self) -> None:
        pass

    def get_position(self) -> Position | None:
        return None

    def set_interval(self, interval: int, distance: int) -> None:
        pass


class FakeCore:
    """Records which of a core's location callbacks run."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.initialized = retro_location_lifetime_status_t(self._on_initialized)
        self.deinitialized = retro_location_lifetime_status_t(self._on_deinitialized)

    def _on_initialized(self) -> None:
        self.calls.append("initialized")

    def _on_deinitialized(self) -> None:
        self.calls.append("deinitialized")


def test_callbacks_outlive_the_core_s_copy_of_its_request() -> None:
    location = StubLocation()
    core = FakeCore()
    # env owns the function pointers, so it must outlive every call below
    env = CompositeEnvironmentDriver(
        audio=ArrayAudioDriver(),
        input=IterableInputDriver(),
        video=ArrayVideoDriver(),
        location=location,
    )
    request = retro_location_callback(
        initialized=core.initialized, deinitialized=core.deinitialized
    )
    assert env.environment(
        EnvironmentCall.GET_LOCATION_INTERFACE, cast(pointer(request), c_void_p)
    )

    # The frontend's functions still go to the core's struct, not to a copy of it
    assert request.start and request.start()

    # The core reuses the memory it passed, e.g. because it was on the stack
    memset(addressof(request), 0, sizeof(request))

    assert location.initialized and location.deinitialized
    location.initialized()
    location.deinitialized()
    assert core.calls == ["initialized", "deinitialized"]
