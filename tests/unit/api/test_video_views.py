"""Unit tests for :mod:`libretro.api.video.views`."""

from __future__ import annotations

import copy
import gc
from ctypes import c_uint, cast, pointer, sizeof
from enum import IntEnum, IntFlag

import pytest

from libretro.api._utils import address
from libretro.api.video import (
    RETRO_VIDEO_SCREENS_MAX,
    RETRO_VIDEO_VIEWS_MAX,
    PixelFormat,
    VideoScreenAnchor,
    VideoScreenBlend,
    VideoScreenFlags,
    VideoScreenFormat,
    VideoScreenShow,
    VideoScreenState,
    VideoViewEye,
    VideoViewsFlags,
    VideoViewsStatus,
    VrReferenceSpace,
    retro_video_screen,
    retro_video_screen_buffer,
    retro_video_screen_image,
    retro_video_view,
    retro_video_views,
)
from libretro.ctypes import TypedPointer, c_void_ptr

INVALID_ADDRESS = 1
"""Not :obj:`None`, but reading it crashes."""


def _views() -> list[retro_video_view]:
    return [
        retro_video_view(0, 0, 256, 192, 0),
        retro_video_view(0, 192, 256, 192, 1),
        retro_video_view(256, 0, 128, 96, 1, VideoViewEye.LEFT, 1.5),
    ]


def _listed_views(views: retro_video_views) -> list[retro_video_view]:
    assert views.views is not None
    return views.views[: views.num_views]


def _image() -> retro_video_screen_image:
    return retro_video_screen_image(
        data=c_void_ptr(INVALID_ADDRESS),
        width=48,
        height=32,
        pitch=192,
        format=VideoScreenFormat.ARGB8888,
        aspect_ratio=1.5,
        serial=7,
    )


def _screens() -> list[retro_video_screen]:
    return [
        retro_video_screen(b"Top", VideoScreenFlags.EMPHASIS),
        retro_video_screen(b"Bottom", state=VideoScreenState.BLANK),
        retro_video_screen(b"Map", show=VideoScreenShow.LAYER, image=pointer(_image())),
    ]


def _listed_screens(views: retro_video_views) -> list[retro_video_screen]:
    assert views.screens is not None
    return views.screens[: views.num_screens]


def test_limits() -> None:
    assert RETRO_VIDEO_VIEWS_MAX == 8
    assert RETRO_VIDEO_SCREENS_MAX == 8


@pytest.mark.parametrize(
    ("flag", "value"),
    [
        (VideoViewsStatus.PRESENTS, 1),
        (VideoViewsStatus.STEREO, 2),
        (VideoViewsStatus.HMD, 4),
        (VideoViewsStatus.SCREENS, 8),
        (VideoViewsStatus.IMAGES, 16),
        (VideoViewsStatus.BLEND_ALPHA, 32),
        (VideoViewsStatus.BLEND_ADD, 64),
        (VideoViewsStatus.BLEND_MULTIPLY, 128),
        (VideoViewsStatus.BLEND_NONE, 256),
        (VideoViewsFlags.TRACKED, 1),
        (VideoViewsFlags.SCREENS, 2),
        (VideoScreenFlags.NO_INPUT, 1),
        (VideoScreenFlags.EMPHASIS, 2),
        (VideoScreenFlags.PRIVATE, 4),
        (VideoScreenFlags.SHARP, 8),
        (VideoScreenFlags.INTEGER, 16),
        (VideoScreenFlags.GROUP_VERTICAL, 32),
        (VideoScreenFlags.UPRIGHT, 64),
        (VideoScreenFlags.LAYER_OFF, 128),
        (VideoScreenFlags.NO_SHADER, 256),
    ],
)
def test_flag_values(flag: IntFlag, value: int) -> None:
    assert flag.value == value


@pytest.mark.parametrize(
    ("member", "value"),
    [
        (VideoViewEye.NONE, 0),
        (VideoViewEye.LEFT, 1),
        (VideoViewEye.RIGHT, 2),
        (VideoScreenShow.SHOWN, 0),
        (VideoScreenShow.HIDDEN, 1),
        (VideoScreenShow.OVER, 2),
        (VideoScreenShow.LAYER, 3),
        (VideoScreenState.ACTIVE, 0),
        (VideoScreenState.BLANK, 1),
        (VideoScreenState.ABSENT, 2),
        (VideoScreenAnchor.DEFAULT, 0),
        (VideoScreenAnchor.TOP_LEFT, 1),
        (VideoScreenAnchor.TOP, 2),
        (VideoScreenAnchor.TOP_RIGHT, 3),
        (VideoScreenAnchor.LEFT, 4),
        (VideoScreenAnchor.RIGHT, 5),
        (VideoScreenAnchor.BOTTOM_LEFT, 6),
        (VideoScreenAnchor.BOTTOM, 7),
        (VideoScreenAnchor.BOTTOM_RIGHT, 8),
        (VideoScreenBlend.ALPHA, 0),
        (VideoScreenBlend.ADD, 1),
        (VideoScreenBlend.MULTIPLY, 2),
        (VideoScreenBlend.NONE, 3),
        (VideoScreenFormat.ARGB8888, 0x100),
    ],
)
def test_enum_values(member: IntEnum, value: int) -> None:
    assert member.value == value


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


def test_retro_video_screen_image_defaults() -> None:
    image = retro_video_screen_image()
    assert image.data is None
    assert (image.width, image.height, image.pitch) == (0, 0, 0)
    assert image.format == PixelFormat.RGB1555
    assert image.aspect_ratio == 0
    assert image.serial == 0


def test_retro_video_screen_image_deepcopy_shares_the_pixels() -> None:
    image = _image()
    dup = copy.deepcopy(image)

    assert dup is not image
    assert address(dup.data) == INVALID_ADDRESS
    assert (dup.width, dup.height, dup.pitch) == (48, 32, 192)
    assert dup.format == VideoScreenFormat.ARGB8888
    assert dup.aspect_ratio == 1.5
    assert dup.serial == 7


def test_retro_video_screen_defaults() -> None:
    screen = retro_video_screen()
    assert screen.name is None
    assert screen.flags == 0
    assert screen.state == VideoScreenState.ACTIVE
    assert screen.show == VideoScreenShow.SHOWN
    assert screen.base == 0
    assert screen.size == 0
    assert screen.anchor == VideoScreenAnchor.DEFAULT
    assert screen.opacity == 0
    assert screen.order == 0
    assert screen.owners == 0
    assert screen.swap_with == 0
    assert screen.group == 0
    assert screen.image is None
    assert screen.blend == VideoScreenBlend.ALPHA
    assert screen.z == 0
    assert (screen.x, screen.y, screen.width, screen.height) == (0, 0, 0, 0)


def test_retro_video_screen_deepcopy_copies_the_image_but_not_the_pixels() -> None:
    # Every float here is exactly representable, so they survive the round trip to float32
    screen = retro_video_screen(
        name=b"Map",
        flags=VideoScreenFlags.SHARP | VideoScreenFlags.LAYER_OFF,
        state=VideoScreenState.BLANK,
        show=VideoScreenShow.LAYER,
        base=1,
        size=0.5,
        anchor=VideoScreenAnchor.BOTTOM_RIGHT,
        opacity=0.75,
        order=2,
        owners=3,
        swap_with=4,
        group=5,
        image=pointer(_image()),
        blend=VideoScreenBlend.MULTIPLY,
        z=6,
        x=0.125,
        y=0.25,
        width=0.375,
        height=0.625,
    )
    dup = copy.deepcopy(screen)

    assert dup is not screen
    assert dup.name == b"Map"
    assert dup.flags == VideoScreenFlags.SHARP | VideoScreenFlags.LAYER_OFF
    assert dup.state == VideoScreenState.BLANK
    assert dup.show == VideoScreenShow.LAYER
    assert dup.base == 1
    assert dup.size == 0.5
    assert dup.anchor == VideoScreenAnchor.BOTTOM_RIGHT
    assert dup.opacity == 0.75
    assert (dup.order, dup.owners, dup.swap_with, dup.group) == (2, 3, 4, 5)
    assert dup.blend == VideoScreenBlend.MULTIPLY
    assert dup.z == 6
    assert (dup.x, dup.y, dup.width, dup.height) == (0.125, 0.25, 0.375, 0.625)

    assert screen.image is not None
    assert dup.image is not None
    assert address(dup.image) != address(screen.image)
    assert dup.image[0].serial == 7
    assert address(dup.image[0].data) == INVALID_ADDRESS


def test_retro_video_screen_buffer_defaults() -> None:
    buffer = retro_video_screen_buffer()
    assert buffer.screen == 0
    assert (buffer.width, buffer.height) == (0, 0)
    assert buffer.format == PixelFormat.RGB1555
    assert buffer.data is None
    assert buffer.pitch == 0


def test_retro_video_screen_buffer_deepcopy_shares_the_buffer() -> None:
    buffer = retro_video_screen_buffer(
        screen=1,
        width=48,
        height=32,
        format=PixelFormat.XRGB8888,
        data=c_void_ptr(INVALID_ADDRESS),
        pitch=192,
    )
    dup = copy.deepcopy(buffer)

    assert dup is not buffer
    assert dup.screen == 1
    assert (dup.width, dup.height, dup.pitch) == (48, 32, 192)
    assert dup.format == PixelFormat.XRGB8888
    assert address(dup.data) == INVALID_ADDRESS


def test_retro_video_views_defaults() -> None:
    views = retro_video_views()
    assert views.views is None
    assert views.num_views == 0
    assert views.flags == 0
    assert views.reference_space == VrReferenceSpace.LOCAL
    assert views.recommended_view_width == 0
    assert views.recommended_view_height == 0
    assert views.num_screens == 0
    assert views.screens is None
    assert views.screens_left_out is None


def test_retro_video_views_init_from_lists() -> None:
    views = retro_video_views(_views(), flags=VideoViewsFlags.SCREENS, screens=_screens())
    gc.collect()  # The map must keep the lists alive by itself

    assert views.flags == VideoViewsFlags.SCREENS
    assert views.num_views == 3
    assert [view.y for view in _listed_views(views)] == [0, 192, 0]
    assert views.num_screens == 3
    assert [screen.name for screen in _listed_screens(views)] == [b"Top", b"Bottom", b"Map"]


def test_retro_video_views_init_from_arrays() -> None:
    view_array = (retro_video_view * 2)(*_views()[:2])
    screen_array = (retro_video_screen * 2)(*_screens()[:2])
    views = retro_video_views(view_array, screens=screen_array)

    assert views.num_views == 2
    assert _listed_views(views)[1].screen == 1
    assert views.num_screens == 2
    assert _listed_screens(views)[1].name == b"Bottom"


def test_retro_video_views_init_from_pointers_needs_the_counts() -> None:
    view_array = (retro_video_view * 2)(*_views()[:2])
    screen_array = (retro_video_screen * 2)(*_screens()[:2])
    view_pointer = cast(view_array, TypedPointer[retro_video_view])
    screen_pointer = cast(screen_array, TypedPointer[retro_video_screen])

    uncounted = retro_video_views(view_pointer, screens=screen_pointer)
    assert (uncounted.num_views, uncounted.num_screens) == (0, 0)

    counted = retro_video_views(view_pointer, 2, num_screens=2, screens=screen_pointer)
    assert (counted.num_views, counted.num_screens) == (2, 2)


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
    assert dup.num_views == 3
    assert dup.flags == VideoViewsFlags.TRACKED
    assert dup.reference_space == VrReferenceSpace.STAGE
    assert dup.recommended_view_width == 100
    assert dup.recommended_view_height == 200
    assert _listed_views(dup) == _views()

    _listed_views(dup)[0].width = 1
    assert _listed_views(views)[0].width == 256


def test_retro_video_views_deepcopy_copies_the_screens() -> None:
    left_out = (c_uint * 1)(4)
    views = retro_video_views(
        _views(),
        flags=VideoViewsFlags.SCREENS,
        screens=_screens(),
        screens_left_out=left_out,
    )
    dup = copy.deepcopy(views)

    assert dup.num_screens == 3
    assert [screen.name for screen in _listed_screens(dup)] == [b"Top", b"Bottom", b"Map"]
    assert dup.screens_left_out is not None
    assert dup.screens_left_out[0] == 4

    _listed_screens(dup)[0].name = b"Changed"
    dup.screens_left_out[0] = 1
    assert _listed_screens(views)[0].name == b"Top"
    assert left_out[0] == 4


def test_retro_video_views_deepcopy_ignores_screens_without_the_flag() -> None:
    # An older core's struct ends before these fields, so a copy can't trust them
    views = retro_video_views(_views(), screens=_screens(), screens_left_out=(c_uint * 1)(4))
    assert views.num_screens == 3

    dup = copy.deepcopy(views)
    assert dup.num_views == 3
    assert dup.num_screens == 0
    assert dup.screens is None
    assert dup.screens_left_out is None


@pytest.mark.parametrize("flags", [0, VideoViewsFlags.SCREENS])
def test_retro_video_views_deepcopy_of_an_empty_map(flags: int) -> None:
    dup = copy.deepcopy(retro_video_views(flags=flags))
    assert dup.flags == flags
    assert dup.views is None
    assert dup.num_views == 0
    assert dup.screens is None
    assert dup.num_screens == 0
    assert dup.screens_left_out is None
