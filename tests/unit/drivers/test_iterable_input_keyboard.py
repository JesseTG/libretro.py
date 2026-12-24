"""
Unit tests for the keyboard events that
:class:`libretro.drivers.input.iterable.IterableInputDriver` sends on each poll.
"""

from __future__ import annotations

from collections.abc import Sequence

import pytest

from libretro.api.input import (
    InputDeviceFlag,
    JoypadState,
    Key,
    KeyboardState,
    KeyModifier,
    MouseState,
    retro_keyboard_callback,
    retro_keyboard_event_t,
)
from libretro.drivers.input.iterable import InputPollResult, IterableInputDriver, PortState

type Event = tuple[bool, int, int, int]
type Step = InputPollResult | Sequence[InputPollResult]

NONE = KeyModifier.NONE
SHIFT = KeyModifier.SHIFT
CTRL = KeyModifier.CTRL
ALT = KeyModifier.ALT
META = KeyModifier.META
CAPSLOCK = KeyModifier.CAPSLOCK


def down(key: Key, character: str = "\0", modifiers: KeyModifier = NONE) -> Event:
    return True, key, ord(character), modifiers


def up(key: Key, modifiers: KeyModifier = NONE) -> Event:
    return False, key, 0, modifiers


def record(driver: IterableInputDriver) -> list[Event]:
    """Return a list that gets each event that the driver sends from now on."""
    events: list[Event] = []

    def on_event(down: bool, keycode: int, character: int, modifiers: int) -> None:
        events.append((down, keycode, character, modifiers))

    driver.keyboard_callback = retro_keyboard_callback(callback=retro_keyboard_event_t(on_event))
    return events


def play(*script: Step, max_users: int | None = 8) -> list[list[Event]]:
    """Return the events that each step of the script sends."""
    driver = IterableInputDriver(script, max_users=max_users)
    events = record(driver)
    steps: list[list[Event]] = []
    for _ in script:
        driver.poll()
        steps.append(events.copy())
        events.clear()

    return steps


def test_only_changes_send_events() -> None:
    a = KeyboardState(a=True)

    assert play(a, a, KeyboardState(), KeyboardState()) == [
        [down(Key.A, "a")],
        [],
        [up(Key.A)],
        [],
    ]


def test_yielded_key_is_held() -> None:
    assert play(Key.A, Key.A, Key.B) == [
        [down(Key.A, "a")],
        [],
        [up(Key.A), down(Key.B, "b")],
    ]


@pytest.mark.parametrize(
    "step", [None, True, 1, [], MouseState(), JoypadState(a=True), PortState(mouse=MouseState())]
)
def test_step_without_keyboard_releases_every_key(step: Step) -> None:
    assert play(KeyboardState(a=True, b=True), step)[1] == [up(Key.A), up(Key.B)]


def test_end_of_script_releases_every_key() -> None:
    driver = IterableInputDriver([Key.A])
    events = record(driver)
    driver.poll()
    driver.poll()
    driver.poll()

    assert events == [down(Key.A, "a"), up(Key.A)]


def test_port_state_holds_keys_beside_other_devices() -> None:
    a = KeyboardState(a=True)

    assert play(
        PortState(keyboard=a, mouse=MouseState(x=1)),
        PortState(keyboard=a, mouse=MouseState(x=2)),
    ) == [[down(Key.A, "a")], []]


def test_any_port_holds_keys() -> None:
    a = KeyboardState(a=True)

    assert play([a, Key.B], [None, a, PortState(keyboard=KeyboardState(b=True))], [Key.B]) == [
        [down(Key.A, "a"), down(Key.B, "b")],
        [],
        [up(Key.A)],
    ]


@pytest.mark.parametrize(
    ("max_users", "events"),
    [
        (0, []),
        (1, [down(Key.A, "a")]),
        (None, [down(Key.A, "a"), down(Key.B, "b")]),
    ],
)
def test_ports_past_max_users_hold_no_keys(max_users: int | None, events: list[Event]) -> None:
    assert play([Key.A, Key.B], max_users=max_users) == [events]


def test_disabling_the_keyboard_releases_every_key() -> None:
    driver = IterableInputDriver([Key.A, Key.A, Key.A])
    events = record(driver)
    driver.poll()
    driver.device_capabilities = InputDeviceFlag.ALL & ~InputDeviceFlag.KEYBOARD
    driver.poll()

    assert events == [down(Key.A, "a"), up(Key.A)]


def test_keys_count_as_held_without_a_callback() -> None:
    driver = IterableInputDriver([KeyboardState(capslock=True, a=True), Key.B])
    driver.poll()
    events = record(driver)
    driver.poll()

    assert events == [
        up(Key.A, CAPSLOCK),
        up(Key.CAPSLOCK, CAPSLOCK),
        down(Key.B, "B", CAPSLOCK),
    ]


def test_keys_change_as_if_typed() -> None:
    assert play(
        KeyboardState(a=True, b=True, oem_102=True, lshift=True, lctrl=True),
        KeyboardState(b=True, c=True, one=True, ralt=True),
    ) == [
        [
            down(Key.LSHIFT, modifiers=SHIFT),
            down(Key.LCTRL, modifiers=SHIFT | CTRL),
            down(Key.A, modifiers=SHIFT | CTRL),
            down(Key.B, modifiers=SHIFT | CTRL),
            down(Key.OEM_102, modifiers=SHIFT | CTRL),
        ],
        [
            up(Key.A, SHIFT | CTRL),
            up(Key.OEM_102, SHIFT | CTRL),
            up(Key.LSHIFT, CTRL),
            up(Key.LCTRL),
            down(Key.RALT, modifiers=ALT),
            down(Key.One, modifiers=ALT),
            down(Key.C, modifiers=ALT),
        ],
    ]


def test_modifier_lasts_until_both_of_its_keys_are_up() -> None:
    both = KeyboardState(lshift=True, rshift=True)

    assert play(both, Key.LSHIFT, None)[1:] == [
        [up(Key.RSHIFT, SHIFT)],
        [up(Key.LSHIFT)],
    ]


@pytest.mark.parametrize(
    ("key", "modifier"),
    [
        (Key.NUMLOCK, KeyModifier.NUMLOCK),
        (Key.CAPSLOCK, KeyModifier.CAPSLOCK),
        (Key.SCROLLOCK, KeyModifier.SCROLLOCK),
    ],
)
def test_lock_keys_flip_on_each_press(key: Key, modifier: KeyModifier) -> None:
    assert play(key, key, None, key, None) == [
        [down(key, modifiers=modifier)],
        [],
        [up(key, modifier)],
        [down(key)],
        [up(key)],
    ]


@pytest.mark.parametrize(
    ("character", "keys"),
    [
        ("a", KeyboardState(a=True)),
        ("A", KeyboardState(a=True, rshift=True)),
        ("A", KeyboardState(a=True, capslock=True)),
        ("a", KeyboardState(a=True, capslock=True, lshift=True)),
        ("1", KeyboardState(one=True, capslock=True)),
        ("!", KeyboardState(one=True, capslock=True, lshift=True)),
        ('"', KeyboardState(quote=True, lshift=True)),
        (" ", KeyboardState(space=True, lshift=True)),
        ("\r", KeyboardState(return_key=True)),
        ("\b", KeyboardState(backspace=True)),
        ("\x7f", KeyboardState(delete=True)),
        ("7", KeyboardState(kp7=True, numlock=True)),
        (".", KeyboardState(kp_period=True, numlock=True)),
        ("\0", KeyboardState(kp7=True)),
        ("\0", KeyboardState(kp_period=True)),
        ("/", KeyboardState(kp_divide=True)),
        ("=", KeyboardState(kp_equals=True)),
        ("\r", KeyboardState(kp_enter=True)),
        ("\0", KeyboardState(a=True, lctrl=True)),
        ("\0", KeyboardState(a=True, ralt=True)),
        ("\0", KeyboardState(a=True, lmeta=True)),
        ("\0", KeyboardState(a=True, rsuper=True)),
        ("\0", KeyboardState(clear=True)),
        ("\0", KeyboardState(pause=True)),
        ("\0", KeyboardState(up=True)),
        ("\0", KeyboardState(f1=True)),
    ],
)
def test_key_types_character(character: str, keys: KeyboardState) -> None:
    [events] = play(keys)

    # Any modifiers went down before the key
    assert chr(events[-1][2]) == character
    assert not any(typed for _, _, typed, _ in events[:-1])
