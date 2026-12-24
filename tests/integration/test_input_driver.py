"""
Integration tests for the input driver against the ``keyboard_test`` sample core.

The core lists the keyboard events it gets;
see ``cores/custom/keyboard_test/keyboard_test.c`` for the details.
"""

from __future__ import annotations

import struct
from typing import TYPE_CHECKING

import pytest

from libretro.api import RETRO_MEMORY_SYSTEM_RAM, Key, KeyboardState, KeyModifier
from libretro.drivers import IterableInputDriver
from libretro.session import Session

from .conftest import SampleCoreLoader

if TYPE_CHECKING:
    from libretro.core import Core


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
