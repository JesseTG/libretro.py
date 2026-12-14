"""Unit tests for :mod:`libretro.api.video.vr`."""

from __future__ import annotations

import copy
from ctypes import c_float, sizeof

import pytest

from libretro.api.video import (
    VrEye,
    VrFrameFlags,
    VrReferenceSpace,
    retro_vr_eye_state,
    retro_vr_frame_state,
)


def test_vr_reference_space_values() -> None:
    assert VrReferenceSpace.LOCAL.value == 0
    assert VrReferenceSpace.STAGE.value == 1


def test_vr_eye_values() -> None:
    assert VrEye.LEFT.value == 0
    assert VrEye.RIGHT.value == 1


@pytest.mark.parametrize(
    ("flag", "value"),
    [(VrFrameFlags.RECENTERED, 1), (VrFrameFlags.TARGET_RESIZED, 2)],
)
def test_vr_frame_flags_values(flag: VrFrameFlags, value: int) -> None:
    assert flag.value == value


def test_struct_sizes() -> None:
    assert sizeof(retro_vr_eye_state) == 44
    assert sizeof(retro_vr_frame_state) == 92


def test_retro_vr_eye_state_defaults() -> None:
    eye = retro_vr_eye_state()
    assert list(eye.position) == [0, 0, 0]
    assert list(eye.orientation) == [0, 0, 0, 0]
    assert list(eye.fov_tan) == [0, 0, 0, 0]


def test_retro_vr_eye_state_kwarg_init() -> None:
    eye = retro_vr_eye_state(
        position=(0.5, 1.0, -2.0),
        orientation=(0.0, 0.0, 0.0, 1.0),
        fov_tan=(-1.0, 1.0, 1.0, -1.0),
    )
    assert list(eye.position) == [0.5, 1.0, -2.0]
    assert list(eye.orientation) == [0.0, 0.0, 0.0, 1.0]
    assert list(eye.fov_tan) == [-1.0, 1.0, 1.0, -1.0]


def test_retro_vr_eye_state_deepcopy_is_independent() -> None:
    eye = retro_vr_eye_state(position=(1.0, 2.0, 3.0))
    dup = copy.deepcopy(eye)
    dup.position[0] = c_float(9.0)
    assert eye.position[0] == 1.0
    assert list(dup.position) == [9.0, 2.0, 3.0]


def test_retro_vr_frame_state_defaults() -> None:
    state = retro_vr_frame_state()
    assert len(state.eyes) == 2
    assert state.flags == 0
    assert list(state.eyes[VrEye.RIGHT].position) == [0, 0, 0]


def test_retro_vr_frame_state_kwarg_init() -> None:
    left = retro_vr_eye_state(position=(-0.5, 0.0, 0.0))
    right = retro_vr_eye_state(position=(0.5, 0.0, 0.0))
    state = retro_vr_frame_state(eyes=(left, right), flags=VrFrameFlags.RECENTERED)

    assert state.eyes[VrEye.LEFT].position[0] == -0.5
    assert state.eyes[VrEye.RIGHT].position[0] == 0.5
    assert state.flags == VrFrameFlags.RECENTERED


def test_retro_vr_frame_state_deepcopy_is_independent() -> None:
    state = retro_vr_frame_state(
        eyes=(retro_vr_eye_state(position=(1.0, 0.0, 0.0)), retro_vr_eye_state()),
        flags=VrFrameFlags.RECENTERED | VrFrameFlags.TARGET_RESIZED,
    )
    dup = copy.deepcopy(state)
    dup.eyes[0].position[0] = c_float(5.0)

    assert state.eyes[0].position[0] == 1.0
    assert dup.eyes[0].position[0] == 5.0
    assert dup.flags == 3
