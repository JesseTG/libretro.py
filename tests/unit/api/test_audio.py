"""Unit tests for :mod:`libretro.api.audio`."""

from __future__ import annotations

import copy
from ctypes import addressof

import pytest

from libretro.api import (
    AudioLayout,
    AudioSpeaker,
    retro_audio_buffer_status_callback,
    retro_audio_callback,
    retro_audio_sample_multi_callback,
)


def test_retro_audio_callback_default_fields_are_none() -> None:
    cb = retro_audio_callback()
    assert cb.callback is None
    assert cb.set_state is None


def test_retro_audio_callback_deepcopy() -> None:
    cb = retro_audio_callback()
    dup = copy.deepcopy(cb)
    assert dup is not cb
    assert addressof(cb) != addressof(dup)
    assert dup.callback is None
    assert dup.set_state is None


def test_retro_audio_buffer_status_callback_default() -> None:
    cb = retro_audio_buffer_status_callback()
    assert cb.callback is None


def test_retro_audio_buffer_status_callback_noop_when_unset() -> None:
    cb = retro_audio_buffer_status_callback()
    # __call__ with no callback set should be a no-op (no exception)
    cb(True, 50, False)


def test_retro_audio_buffer_status_callback_deepcopy() -> None:
    cb = retro_audio_buffer_status_callback()
    dup = copy.deepcopy(cb)
    assert dup is not cb
    assert addressof(cb) != addressof(dup)
    assert not dup.callback


def test_retro_audio_sample_multi_callback_default_fields_are_none() -> None:
    cb = retro_audio_sample_multi_callback()
    assert cb.batch_int16 is None
    assert cb.batch_float is None


def test_retro_audio_sample_multi_callback_deepcopy() -> None:
    cb = retro_audio_sample_multi_callback()
    dup = copy.deepcopy(cb)
    assert dup is not cb
    assert addressof(cb) != addressof(dup)
    assert dup.batch_int16 is None
    assert dup.batch_float is None


@pytest.mark.parametrize(
    ("speaker", "bit"),
    [
        (AudioSpeaker.FRONT_LEFT, 0),
        (AudioSpeaker.FRONT_RIGHT, 1),
        (AudioSpeaker.FRONT_CENTER, 2),
        (AudioSpeaker.LOW_FREQUENCY, 3),
        (AudioSpeaker.BACK_LEFT, 4),
        (AudioSpeaker.BACK_RIGHT, 5),
        (AudioSpeaker.FRONT_LEFT_OF_CENTER, 6),
        (AudioSpeaker.FRONT_RIGHT_OF_CENTER, 7),
        (AudioSpeaker.BACK_CENTER, 8),
        (AudioSpeaker.SIDE_LEFT, 9),
        (AudioSpeaker.SIDE_RIGHT, 10),
    ],
)
def test_audio_speaker_is_one_bit(speaker: AudioSpeaker, bit: int) -> None:
    assert speaker.value == 1 << bit


@pytest.mark.parametrize(
    ("layout", "channels", "speakers"),
    [
        (AudioLayout.MONO, 1, AudioSpeaker.FRONT_CENTER),
        (AudioLayout.STEREO, 2, AudioSpeaker.FRONT_LEFT | AudioSpeaker.FRONT_RIGHT),
        (
            AudioLayout.TWO_POINT_ONE,
            3,
            AudioSpeaker.FRONT_LEFT | AudioSpeaker.FRONT_RIGHT | AudioSpeaker.LOW_FREQUENCY,
        ),
        (
            AudioLayout.QUAD,
            4,
            AudioSpeaker.FRONT_LEFT
            | AudioSpeaker.FRONT_RIGHT
            | AudioSpeaker.BACK_LEFT
            | AudioSpeaker.BACK_RIGHT,
        ),
        (
            AudioLayout.FIVE_POINT_ONE,
            6,
            AudioSpeaker.FRONT_LEFT
            | AudioSpeaker.FRONT_RIGHT
            | AudioSpeaker.FRONT_CENTER
            | AudioSpeaker.LOW_FREQUENCY
            | AudioSpeaker.BACK_LEFT
            | AudioSpeaker.BACK_RIGHT,
        ),
        (
            AudioLayout.FIVE_POINT_ONE_SIDE,
            6,
            AudioSpeaker.FRONT_LEFT
            | AudioSpeaker.FRONT_RIGHT
            | AudioSpeaker.FRONT_CENTER
            | AudioSpeaker.LOW_FREQUENCY
            | AudioSpeaker.SIDE_LEFT
            | AudioSpeaker.SIDE_RIGHT,
        ),
        (
            AudioLayout.SEVEN_POINT_ONE,
            8,
            AudioSpeaker.FRONT_LEFT
            | AudioSpeaker.FRONT_RIGHT
            | AudioSpeaker.FRONT_CENTER
            | AudioSpeaker.LOW_FREQUENCY
            | AudioSpeaker.BACK_LEFT
            | AudioSpeaker.BACK_RIGHT
            | AudioSpeaker.SIDE_LEFT
            | AudioSpeaker.SIDE_RIGHT,
        ),
    ],
)
def test_audio_layout_channels_and_speakers(
    layout: AudioLayout, channels: int, speakers: AudioSpeaker
) -> None:
    assert layout.channels == channels
    assert layout.speakers == speakers
    assert layout.value == speakers.value
