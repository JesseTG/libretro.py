"""Unit tests for :mod:`libretro.api.environment`."""

from __future__ import annotations

import pytest

from libretro.api import EnvironmentCall
from libretro.api.environment import RETRO_ENVIRONMENT_EXPERIMENTAL


@pytest.mark.parametrize(
    ("call", "value"),
    [
        (EnvironmentCall.SET_SERIALIZATION_QUIRKS, 44),
        (EnvironmentCall.SET_SERIALIZATION_QUIRKS_2, 87),
        (EnvironmentCall.SET_NETPACKET_INTERFACE, 78),
    ],
)
def test_environment_call_ids_match_header(call: EnvironmentCall, value: int) -> None:
    assert call.value == value


@pytest.mark.parametrize(
    ("call", "number"),
    [
        (EnvironmentCall.GET_AUDIO_SAMPLE_BATCH_MULTI, 94),
        (EnvironmentCall.SET_VIDEO_VIEWS, 95),
        (EnvironmentCall.GET_VIDEO_VIEWS_STATUS, 96),
        (EnvironmentCall.GET_VR_FRAME_STATE, 97),
        (EnvironmentCall.GET_VR_HEAD_POSE, 98),
        (EnvironmentCall.GET_VIDEO_DECODE_INTERFACE, 99),
        (EnvironmentCall.GET_VR_CONTROLLER_POSES, 100),
        (EnvironmentCall.GET_HDR_METADATA, 101),
        (EnvironmentCall.GET_DISPLAY_METADATA, 102),
        (EnvironmentCall.GET_HW_RENDER_UPSCALER_INTERFACE, 103),
        (EnvironmentCall.GET_HW_SHARED_CONTEXT_INTERFACE, 104),
        (EnvironmentCall.SET_SAVESTATE_LIFETIME, 105),
        (EnvironmentCall.GET_EXECUTION_PHASE, 106),
        (EnvironmentCall.GET_CALENDAR_TIME_INTERFACE, 107),
        (EnvironmentCall.GET_VIDEO_SCREEN_BUFFER, 108),
        (EnvironmentCall.GET_LINK_INTERFACE, 109),
    ],
)
def test_new_environment_calls_are_experimental(call: EnvironmentCall, number: int) -> None:
    assert call.value == number | RETRO_ENVIRONMENT_EXPERIMENTAL


@pytest.mark.parametrize(
    "name",
    [
        "SET_SERIALIZATION_QUIRKS_V1",
        "GET_SCREEN_10BPC_CAPABLE",
        "GET_HDR_PAPER_WHITE_NITS",
        "GET_HDR_EXPAND_GAMUT",
        "GET_HDR_OUTPUT_MODE",
        "GET_HDR_MAX_NITS",
    ],
)
def test_removed_environment_calls_are_gone(name: str) -> None:
    assert name not in EnvironmentCall.__members__


@pytest.mark.parametrize("number", [76, 88, 89, 90, 91, 92])
def test_unassigned_environment_call_ids_are_unknown(number: int) -> None:
    assert number not in EnvironmentCall
    assert (number | RETRO_ENVIRONMENT_EXPERIMENTAL) not in EnvironmentCall
