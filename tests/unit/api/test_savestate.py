"""Unit tests for :mod:`libretro.api.savestate`."""

from __future__ import annotations

import copy

import pytest

from libretro.api import (
    RETRO_SAVESTATE_LIFETIME_VERSION,
    ExecutionPhase,
    SavestateContext,
    retro_savestate_lifetime,
    retro_savestate_release_t,
)
from libretro.ctypes import c_void_ptr


@pytest.mark.parametrize(
    ("context", "value"),
    [
        (SavestateContext.NORMAL, 0),
        (SavestateContext.RUNAHEAD_SAME_INSTANCE, 1),
        (SavestateContext.RUNAHEAD_SAME_BINARY, 2),
        (SavestateContext.ROLLBACK_NETPLAY, 3),
        (SavestateContext.SAME_INSTANCE_MANAGED, 4),
    ],
)
def test_savestate_context_values(context: SavestateContext, value: int) -> None:
    assert context.value == value


@pytest.mark.parametrize(
    ("phase", "value"),
    [
        (ExecutionPhase.RETAINED, 0),
        (ExecutionPhase.REPLAY, 1),
        (ExecutionPhase.SPECULATIVE, 2),
    ],
)
def test_execution_phase_values(phase: ExecutionPhase, value: int) -> None:
    assert phase.value == value


def test_lifetime_version() -> None:
    assert RETRO_SAVESTATE_LIFETIME_VERSION == 1


def test_retro_savestate_lifetime_defaults() -> None:
    lifetime = retro_savestate_lifetime()
    assert lifetime.version == 0
    assert lifetime.release is None


def test_retro_savestate_lifetime_deepcopy() -> None:
    lifetime = retro_savestate_lifetime(RETRO_SAVESTATE_LIFETIME_VERSION)
    dup = copy.deepcopy(lifetime)
    assert dup is not lifetime
    assert dup.version == RETRO_SAVESTATE_LIFETIME_VERSION
    assert dup.release is None


def test_retro_savestate_lifetime_calls_back_into_python() -> None:
    released: list[int] = []

    @retro_savestate_release_t
    def release(_data: object, size: int) -> None:
        released.append(size)

    lifetime = retro_savestate_lifetime(RETRO_SAVESTATE_LIFETIME_VERSION, release)
    assert lifetime.release is not None

    lifetime.release(c_void_ptr(), 4096)
    assert released == [4096]
