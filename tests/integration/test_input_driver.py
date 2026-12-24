"""
Integration tests for the input driver against the ``keyboard_test`` sample core.

The core lists the keyboard events it gets, and reads input before it polls;
see ``cores/custom/keyboard_test/keyboard_test.c`` for the details.
"""

from __future__ import annotations

import itertools
import struct
from typing import TYPE_CHECKING, override

import pytest

from libretro.api import (
    RETRO_MEMORY_SYSTEM_RAM,
    InputDevice,
    Key,
    KeyboardState,
    KeyModifier,
    Port,
)
from libretro.drivers import InputStateSource, IterableInputDriver, IterableSensorDriver
from libretro.error import CallbackException
from libretro.session import Session

from .conftest import SampleCoreLoader

if TYPE_CHECKING:
    from collections.abc import Iterator

    from libretro.core import Core


class RecordingInputDriver(IterableInputDriver):
    def __init__(self, inputs: InputStateSource) -> None:
        super().__init__(inputs)
        self.states: list[int] = []

    @override
    def state(self, port: Port, device: InputDevice, index: int, id: int) -> int:
        state = super().state(port, device, index, id)
        self.states.append(state)
        return state


@pytest.fixture
def core(load_core: SampleCoreLoader) -> Core:
    core = load_core("custom", "keyboard_test")
    if not core.get_memory_size(RETRO_MEMORY_SYSTEM_RAM):
        pytest.fail("keyboard_test is out of date. Reinstall libretro.py to rebuild it.")

    return core


def _events(core: Core) -> list[tuple[int, int, int, int]]:
    """Return the down, keycode, character and modifiers of each event that the core got."""
    ram = core.get_memory(RETRO_MEMORY_SYSTEM_RAM)
    assert ram is not None
    return [event for event in struct.iter_unpack("4I", ram) if any(event)]


def test_core_hears_of_each_key_that_changes(core: Core) -> None:
    script = [KeyboardState(lshift=True, a=True), None, Key.B]
    with Session(core, None, input=IterableInputDriver(script)) as session:
        session.run()
        shift = KeyModifier.SHIFT
        first = [(1, Key.LSHIFT, 0, shift), (1, Key.A, ord("A"), shift)]
        assert _events(core) == first

        session.run()
        second = [(0, Key.A, 0, shift), (0, Key.LSHIFT, 0, 0)]
        assert _events(core) == first + second

        session.run()
        assert _events(core) == [*first, *second, (1, Key.B, ord("b"), 0)]


def test_every_read_in_a_frame_sees_the_same_input(core: Core) -> None:
    driver = RecordingInputDriver([Key.A, None, Key.A])
    with Session(core, None, input=driver) as session:
        for _ in range(3):
            session.run()

    # The core reads the key when it changes, before polling, and after polling
    assert driver.states == [1, 1, 1, 0, 0, 0, 1, 1, 1]


# sensor_test never reads input, unlike keyboard_test
@pytest.mark.parametrize("name", ["keyboard_test", "sensor_test"])
def test_session_polls_drivers_once_per_frame(load_core: SampleCoreLoader, name: str) -> None:
    inputs, readings = itertools.count(), itertools.count()
    with Session(
        load_core("custom", name),
        None,
        input=IterableInputDriver(inputs),
        sensor=IterableSensorDriver(readings),
    ) as session:
        for _ in range(3):
            session.run()

    assert next(inputs) == 3
    assert next(readings) == 3


def test_session_ignores_polls_by_core(core: Core) -> None:
    inputs = itertools.count()
    with Session(core, None, input=IterableInputDriver(inputs)) as session:
        session.input_poll()

    assert next(inputs) == 0


@pytest.mark.parametrize("name", ["keyboard_test", "sensor_test"])
def test_script_errors_surface_in_their_frame(load_core: SampleCoreLoader, name: str) -> None:
    def script() -> Iterator[None]:
        yield None
        raise ValueError("Broken script")

    with Session(load_core("custom", name), None, input=IterableInputDriver(script)) as session:
        session.run()
        with pytest.raises(CallbackException):
            session.run()


def test_running_core_directly_keeps_last_input(core: Core) -> None:
    inputs = itertools.count()
    with Session(core, None, input=IterableInputDriver(inputs)) as session:
        session.run()
        session.core.run()

    assert next(inputs) == 1
