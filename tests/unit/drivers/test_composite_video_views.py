"""
Unit tests for :class:`.CompositeEnvironmentDriver`'s
``SET_VIDEO_VIEWS`` and ``GET_VIDEO_VIEWS_STATUS``.
"""

from __future__ import annotations

from ctypes import c_uint, c_void_p, cast, pointer

import pytest

from libretro.api import (
    EnvironmentCall,
    VideoViewsFlags,
    VideoViewsStatus,
    retro_video_screen,
    retro_video_view,
    retro_video_views,
)
from libretro.drivers import (
    ArrayAudioDriver,
    ArrayVideoDriver,
    CompositeEnvironmentDriver,
    IterableInputDriver,
    VideoDriver,
)

from .video_stand_ins import PlainVideoDriver

SENTINEL = 0xA5A5A5A5
"""What the core put in the outputs before the call."""

PRESENTS = VideoViewsStatus.PRESENTS


def _env(video: VideoDriver) -> CompositeEnvironmentDriver:
    return CompositeEnvironmentDriver(
        audio=ArrayAudioDriver(),
        input=IterableInputDriver(),
        video=video,
    )


def _video(status: VideoViewsStatus | None = PRESENTS) -> ArrayVideoDriver:
    video = ArrayVideoDriver()
    video.view_status = status
    return video


def _status(env: CompositeEnvironmentDriver) -> tuple[bool, int]:
    status = c_uint(SENTINEL)
    answered = env.environment(
        EnvironmentCall.GET_VIDEO_VIEWS_STATUS, cast(pointer(status), c_void_p)
    )
    return answered, status.value


def _send(env: CompositeEnvironmentDriver, views: retro_video_views) -> bool:
    return env.environment(EnvironmentCall.SET_VIDEO_VIEWS, cast(pointer(views), c_void_p))


def _map(*, width: int = 256, flags: int = VideoViewsFlags.SCREENS) -> retro_video_views:
    """Return a map of two screens, whose outputs hold :data:`SENTINEL`."""
    return retro_video_views(
        [retro_video_view(0, 0, width, 192, 0), retro_video_view(0, 192, width, 192, 1)],
        flags=flags,
        recommended_view_width=SENTINEL,
        recommended_view_height=SENTINEL,
        screens=[retro_video_screen(b"Top"), retro_video_screen(b"Bottom")],
        screens_left_out=(c_uint * 1)(SENTINEL),
    )


def _outputs(views: retro_video_views) -> tuple[int, int, int]:
    assert views.screens_left_out is not None
    return (
        views.recommended_view_width,
        views.recommended_view_height,
        views.screens_left_out[0],
    )


def test_driver_without_a_status_refuses_both_calls() -> None:
    video = _video(None)
    env = _env(video)
    views = _map()

    assert _status(env) == (False, SENTINEL)
    assert not _send(env, views)
    assert video.views is None
    assert _outputs(views) == (SENTINEL, SENTINEL, SENTINEL)


def test_driver_without_views_refuses_both_calls() -> None:
    env = _env(PlainVideoDriver())
    views = _map()

    assert _status(env) == (False, SENTINEL)
    assert not _send(env, views)
    assert _outputs(views) == (SENTINEL, SENTINEL, SENTINEL)


@pytest.mark.parametrize(
    "status",
    [
        VideoViewsStatus(0),
        PRESENTS,
        PRESENTS | VideoViewsStatus.STEREO | VideoViewsStatus.HMD,
        PRESENTS | VideoViewsStatus.SCREENS | VideoViewsStatus.IMAGES,
    ],
)
def test_core_gets_the_status(status: VideoViewsStatus) -> None:
    assert _status(_env(_video(status))) == (True, status)


def test_core_gets_the_latest_status() -> None:
    video = _video()
    env = _env(video)
    assert _status(env) == (True, PRESENTS)

    video.view_status = PRESENTS | VideoViewsStatus.STEREO
    assert _status(env) == (True, PRESENTS | VideoViewsStatus.STEREO)

    video.view_status = None
    assert _status(env) == (False, SENTINEL)


@pytest.mark.parametrize(
    "call", [EnvironmentCall.SET_VIDEO_VIEWS, EnvironmentCall.GET_VIDEO_VIEWS_STATUS]
)
def test_null_is_rejected(call: EnvironmentCall) -> None:
    with pytest.raises(ValueError):
        _env(_video()).environment(call, c_void_p(None))


def test_accepted_map_is_stored_and_answered() -> None:
    video = _video()
    env = _env(video)
    views = _map()

    assert _send(env, views)
    assert _outputs(views) == (0, 0, 0)

    stored = video.views
    assert stored is not None
    assert stored.views is not None
    assert [view.height for view in stored.views[: stored.num_views]] == [192, 192]


def test_refused_map_is_answered_false() -> None:
    video = _video()
    env = _env(video)
    assert _send(env, _map())

    views = _map(width=0)
    assert not _send(env, views)
    assert _outputs(views) == (SENTINEL, SENTINEL, SENTINEL)

    stored = video.views
    assert stored is not None
    assert stored.views is not None
    assert stored.views[0].width == 256


def test_left_out_screens_are_not_written_without_the_flag() -> None:
    # A core built against an older libretro.h has no field for them
    views = _map(flags=0)
    assert _send(_env(_video()), views)
    assert _outputs(views) == (0, 0, SENTINEL)


def test_left_out_screens_may_be_null() -> None:
    views = _map()
    views.screens_left_out = None
    assert _send(_env(_video()), views)
    assert (views.recommended_view_width, views.recommended_view_height) == (0, 0)


def test_empty_map_is_answered() -> None:
    video = _video()
    env = _env(video)
    assert _send(env, _map())

    views = retro_video_views(
        flags=VideoViewsFlags.SCREENS,
        recommended_view_width=SENTINEL,
        screens_left_out=(c_uint * 1)(SENTINEL),
    )
    assert _send(env, views)
    assert _outputs(views) == (0, 0, 0)

    stored = video.views
    assert stored is not None
    assert stored.num_views == 0


class HandMadeViewsDriver(PlainVideoDriver):
    """Implements :class:`.VideoViewsDriver` with plain attributes instead of the mixin."""

    def __init__(self) -> None:
        super().__init__()
        self.view_status: VideoViewsStatus | None = PRESENTS
        self.views: retro_video_views | None = None


def test_driver_doesnt_need_the_mixin() -> None:
    video = HandMadeViewsDriver()
    env = _env(video)
    views = _map(width=0)  # Unchecked without the mixin

    assert _status(env) == (True, PRESENTS)
    assert _send(env, views)
    assert video.views is not None
    assert _outputs(views) == (0, 0, 0)
