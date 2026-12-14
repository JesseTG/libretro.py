"""Unit tests for :mod:`libretro.api.video.views`."""

from __future__ import annotations

import copy
import typing
from collections.abc import Sequence
from ctypes import cast, sizeof

import pytest

from libretro.api.video import (
    RETRO_VIDEO_VIEWS_MAX,
    VideoViewEye,
    VideoViewsFlags,
    VideoViewsStatus,
    VrReferenceSpace,
    retro_video_view,
    retro_video_views,
)
from libretro.ctypes import TypedPointer


def _views() -> list[retro_video_view]:
    return [
        retro_video_view(0, 0, 256, 192, 0),
        retro_video_view(0, 192, 256, 192, 1),
        retro_video_view(256, 0, 128, 96, 1, VideoViewEye.LEFT, 1.5),
    ]


def test_views_max() -> None:
    assert RETRO_VIDEO_VIEWS_MAX == 8


@pytest.mark.parametrize(
    ("flag", "value"),
    [
        (VideoViewsStatus.PRESENTS, 1),
        (VideoViewsStatus.STEREO, 2),
        (VideoViewsStatus.HMD, 4),
        (VideoViewsFlags.TRACKED, 1),
    ],
)
def test_flag_values(flag: VideoViewsStatus | VideoViewsFlags, value: int) -> None:
    assert flag.value == value


@pytest.mark.parametrize(
    ("eye", "value"),
    [(VideoViewEye.NONE, 0), (VideoViewEye.LEFT, 1), (VideoViewEye.RIGHT, 2)],
)
def test_video_view_eye_values(eye: VideoViewEye, value: int) -> None:
    assert eye.value == value


def test_struct_sizes() -> None:
    assert sizeof(retro_video_view) == 28


def test_retro_video_view_defaults() -> None:
    view = retro_video_view()
    assert (view.x, view.y, view.width, view.height) == (0, 0, 0, 0)
    assert view.screen == 0
    assert view.eye == VideoViewEye.NONE
    assert view.aspect_ratio == 0


def test_retro_video_view_kwarg_init() -> None:
    view = retro_video_view(x=1, y=2, width=3, height=4, screen=5, eye=VideoViewEye.RIGHT)
    assert (view.x, view.y, view.width, view.height, view.screen) == (1, 2, 3, 4, 5)
    assert view.eye == VideoViewEye.RIGHT


def test_retro_video_view_deepcopy() -> None:
    view = retro_video_view(1, 2, 3, 4, 5, VideoViewEye.LEFT, 2.5)
    dup = copy.deepcopy(view)
    assert dup is not view
    assert dup == view


def test_retro_video_views_defaults() -> None:
    views = retro_video_views()
    assert views.views is None
    assert views.num_views == 0
    assert views.flags == 0
    assert views.reference_space == VrReferenceSpace.LOCAL
    assert views.recommended_view_width == 0
    assert views.recommended_view_height == 0
    assert len(views) == 0
    assert list(views) == []


def test_retro_video_views_init_from_a_list() -> None:
    views = retro_video_views(_views(), flags=VideoViewsFlags.TRACKED)
    assert len(views) == 3
    assert views.num_views == 3
    assert views.flags == VideoViewsFlags.TRACKED
    assert [view.y for view in views] == [0, 192, 0]


def test_retro_video_views_init_from_an_array() -> None:
    array = (retro_video_view * 2)(*_views()[:2])
    views = retro_video_views(array)
    assert len(views) == 2
    assert views[1].screen == 1


def test_retro_video_views_init_from_a_pointer_needs_the_count() -> None:
    array = (retro_video_view * 2)(*_views()[:2])
    pointer = cast(array, TypedPointer[retro_video_view])

    assert len(retro_video_views(pointer)) == 0
    assert len(retro_video_views(pointer, 2)) == 2


def test_retro_video_views_init_keeps_extra_fields() -> None:
    views = retro_video_views(
        _views(),
        flags=VideoViewsFlags.TRACKED,
        reference_space=VrReferenceSpace.STAGE,
        recommended_view_width=1832,
        recommended_view_height=1920,
    )
    assert views.reference_space == VrReferenceSpace.STAGE
    assert views.recommended_view_width == 1832
    assert views.recommended_view_height == 1920


def test_retro_video_views_is_a_sequence() -> None:
    assert isinstance(retro_video_views(), Sequence)


def test_retro_video_views_indexing() -> None:
    views = retro_video_views(_views())
    assert views[0].width == 256
    assert views[2].aspect_ratio == 1.5
    assert views[-1].x == 256
    assert views[-3].y == 0


def test_retro_video_views_slicing() -> None:
    views = retro_video_views(_views())
    assert [view.screen for view in views[1:]] == [1, 1]
    assert [view.x for view in views[::-1]] == [256, 0, 0]
    assert views[5:] == []


@pytest.mark.parametrize("index", [3, -4, 100])
def test_retro_video_views_index_out_of_range(index: int) -> None:
    views = retro_video_views(_views())
    with pytest.raises(IndexError):
        _ = views[index]


def test_retro_video_views_index_wrong_type() -> None:
    views = retro_video_views(_views())
    wrong = typing.cast("int", "0")  # Lies to the type checker, to reach the runtime check
    with pytest.raises(TypeError):
        _ = views[wrong]


def test_retro_video_views_indexing_without_views_raises() -> None:
    views = retro_video_views(None, 2)
    with pytest.raises(RuntimeError):
        _ = views[0]


def test_retro_video_views_iteration() -> None:
    views = retro_video_views(_views())
    assert [view.screen for view in views] == [0, 1, 1]
    assert [view.screen for view in reversed(views)] == [1, 1, 0]


def test_retro_video_views_contains() -> None:
    views = retro_video_views(_views())
    assert retro_video_view(0, 192, 256, 192, 1) in views
    assert retro_video_view(1, 1, 1, 1, 1) not in views


def test_retro_video_views_count_and_index() -> None:
    views = retro_video_views(_views() + [retro_video_view(0, 0, 256, 192, 0)])
    assert views.count(retro_video_view(0, 0, 256, 192, 0)) == 2
    assert views.index(retro_video_view(0, 0, 256, 192, 0)) == 0
    assert views.index(retro_video_view(0, 0, 256, 192, 0), 1) == 3
    assert views.index(retro_video_view(0, 192, 256, 192, 1), -3) == 1


def test_retro_video_views_index_not_found() -> None:
    views = retro_video_views(_views())
    with pytest.raises(ValueError):
        views.index(retro_video_view(9, 9, 9, 9, 9))
    with pytest.raises(ValueError):
        views.index(retro_video_view(0, 0, 256, 192, 0), 1)


def test_retro_video_views_deepcopy_copies_the_views() -> None:
    views = retro_video_views(
        _views(),
        flags=VideoViewsFlags.TRACKED,
        reference_space=VrReferenceSpace.STAGE,
        recommended_view_width=100,
        recommended_view_height=200,
    )
    dup = copy.deepcopy(views)

    assert dup is not views
    assert len(dup) == 3
    assert dup.flags == VideoViewsFlags.TRACKED
    assert dup.reference_space == VrReferenceSpace.STAGE
    assert dup.recommended_view_width == 100
    assert dup.recommended_view_height == 200
    assert list(dup) == list(views)

    dup[0].width = 1
    assert views[0].width == 256


def test_retro_video_views_deepcopy_of_an_empty_map() -> None:
    dup = copy.deepcopy(retro_video_views())
    assert dup.views is None
    assert len(dup) == 0
