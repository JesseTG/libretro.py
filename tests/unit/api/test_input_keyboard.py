"""Unit tests for :mod:`libretro.api.input.keyboard`."""

from __future__ import annotations

import copy
from dataclasses import fields

import pytest

from libretro.api import Key, KeyboardState, KeyModifier, retro_keyboard_callback


def test_retro_keyboard_callback_default() -> None:
    cb = retro_keyboard_callback()
    assert not cb.callback


def test_retro_keyboard_callback_deepcopy() -> None:
    cb = retro_keyboard_callback()
    dup = copy.deepcopy(cb)
    assert dup is not cb
    assert not dup.callback


def test_retro_keyboard_callback_call_noop_when_unset() -> None:
    cb = retro_keyboard_callback()
    # __call__ is a no-op when callback is None, regardless of character form
    cb(True, Key.A, "a", KeyModifier.NONE)
    cb(True, Key.SPACE, ord(" "), KeyModifier.SHIFT)
    cb(True, Key.SPACE, b" ", KeyModifier.NONE)


def test_retro_keyboard_callback_rejects_invalid_character() -> None:
    cb = retro_keyboard_callback()
    with pytest.raises(ValueError):
        cb(True, Key.A, "ab", KeyModifier.NONE)


@pytest.mark.parametrize("key", Key)
def test_keyboard_state_starts_with_every_key_up(key: Key) -> None:
    assert KeyboardState()[key] is False
    assert KeyboardState()[int(key)] is False


def test_keyboard_state_has_one_field_per_key() -> None:
    held = [
        [key for key in Key if KeyboardState(**{field.name: True})[key]]
        for field in fields(KeyboardState)
    ]

    assert sorted(held) == [[key] for key in sorted(Key) if key != Key.UNKNOWN]
