"""
Integration tests for :class:`.VideoViewsDriver` against the ``video_views_test`` sample core.

``video_views_test`` logs the results and outputs of both calls
as space-separated events;
see ``cores/custom/video_views_test/video_views_test.c`` for the format.
"""

from __future__ import annotations

from ctypes import POINTER, c_uint16, cast
from typing import TYPE_CHECKING

import pytest

from libretro.api import (
    RETRO_MEMORY_SYSTEM_RAM,
    HardwareContext,
    PixelFormat,
    VideoScreenAnchor,
    VideoScreenFlags,
    VideoScreenShow,
    VideoViewsFlags,
    VideoViewsStatus,
    retro_video_views,
)
from libretro.drivers import ArrayVideoDriver, MultiVideoDriver
from libretro.session import Session

from .conftest import SampleCoreLoader

if TYPE_CHECKING:
    from libretro.core import Core

PRESENTS = VideoViewsStatus.PRESENTS

REFUSED = "status:0/- views:0/-x-/-"
"""Both calls, refused."""

FRAME_VIEWS = [(0, 0, 256, 112, 0), (0, 112, 256, 112, 1)]
"""Each view's rectangle and screen, which every map but ``empty`` sends."""


def _log(core: Core) -> str:
    ram = core.get_memory(RETRO_MEMORY_SYSTEM_RAM)
    assert ram is not None
    return bytes(ram).split(b"\0", 1)[0].decode()


def _video(status: VideoViewsStatus | None) -> MultiVideoDriver:
    video = MultiVideoDriver()
    video.view_status = status
    return video


def _views(views: retro_video_views | None) -> list[tuple[int, int, int, int, int]]:
    assert views is not None
    if not views.num_views:
        return []

    assert views.views is not None
    return [(v.x, v.y, v.width, v.height, v.screen) for v in views.views[: views.num_views]]


def test_core_without_views_is_refused(load_core: SampleCoreLoader) -> None:
    core = load_core("custom", "video_views_test")
    with Session(core, None) as session:
        session.run()
        assert session.video.views is None

    assert _log(core) == f"init load {REFUSED} run {REFUSED} unload deinit"


@pytest.mark.parametrize(
    "status",
    [
        VideoViewsStatus(0),
        PRESENTS,
        PRESENTS | VideoViewsStatus.STEREO | VideoViewsStatus.SCREENS | VideoViewsStatus.IMAGES,
    ],
)
def test_core_gets_the_status(load_core: SampleCoreLoader, status: VideoViewsStatus) -> None:
    core = load_core("custom", "video_views_test")
    with Session(core, None, video=_video(status)) as session:
        session.run()

    calls = f"status:1/{status:d} views:1/0x0/-"
    assert _log(core) == f"init load {calls} run {calls} unload deinit"


def test_core_gets_the_latest_status(load_core: SampleCoreLoader) -> None:
    core = load_core("custom", "video_views_test")
    with Session(core, None, video=_video(None)) as session:
        session.video.view_status = PRESENTS
        session.run()
        session.video.view_status = PRESENTS | VideoViewsStatus.STEREO
        session.run()
        session.video.view_status = None
        session.run()

        # The status doesn't affect the last map
        assert _views(session.video.views) == FRAME_VIEWS

    assert _log(core) == (
        f"init load {REFUSED} "
        "run status:1/1 views:1/0x0/- "
        "run status:1/3 views:1/0x0/- "
        f"run {REFUSED} "
        "unload deinit"
    )


def test_map_arrives_intact(load_core: SampleCoreLoader) -> None:
    core = load_core("custom", "video_views_test")
    with Session(core, None, video=_video(PRESENTS)) as session:
        session.run()
        views = session.video.views

    assert views is not None
    assert _views(views) == FRAME_VIEWS
    assert views.flags == 0
    assert views.num_screens == 0
    assert views.screens is None


def test_screens_arrive_intact(load_core: SampleCoreLoader) -> None:
    core = load_core("custom", "video_views_test")
    video = _video(PRESENTS)
    with Session(core, None, video=video, options={"video_views_test_map": "screens"}) as session:
        session.run()

    # The core wiped its map after each call, so these come from the driver's copy
    views = video.views
    assert views is not None
    assert _views(views) == FRAME_VIEWS
    assert views.flags == VideoViewsFlags.SCREENS
    assert views.num_screens == 3
    assert views.screens is not None

    top, bottom, status = views.screens[:3]
    assert [top.name, bottom.name, status.name] == [b"Top", b"Bottom", b"Status"]
    assert (top.flags, top.swap_with) == (VideoScreenFlags.EMPHASIS, 2)
    assert (bottom.flags, bottom.swap_with, bottom.image) == (0, 0, None)
    assert (status.show, status.base, status.size, status.anchor) == (
        VideoScreenShow.OVER,
        0,
        0.25,
        VideoScreenAnchor.BOTTOM_RIGHT,
    )

    assert status.image is not None
    image = status.image[0]
    assert (image.width, image.height, image.pitch, image.format, image.serial) == (
        32,
        16,
        64,
        PixelFormat.RGB565,
        1,
    )

    # The pixels are the core's own, which outlive the call
    assert image.data is not None
    assert cast(image.data, POINTER(c_uint16))[:4] == [0, 1, 2, 3]

    assert _log(core) == (
        "init load status:1/1 views:1/0x0/0 run status:1/1 views:1/0x0/0 unload deinit"
    )


def test_map_reaches_the_driver_that_draws(load_core: SampleCoreLoader) -> None:
    core = load_core("custom", "video_views_test")
    inner = ArrayVideoDriver()
    video = MultiVideoDriver({HardwareContext.NONE: lambda: inner})
    video.view_status = PRESENTS
    with Session(core, None, video=video, options={"video_views_test_map": "screens"}) as session:
        # The core sent its first map before this driver existed
        assert inner.view_status == PRESENTS
        assert _views(inner.views) == FRAME_VIEWS

        session.video.view_status = PRESENTS | VideoViewsStatus.SCREENS
        assert inner.view_status == PRESENTS | VideoViewsStatus.SCREENS

        session.options.variables["video_views_test_map"] = "empty"
        session.run()
        assert _views(inner.views) == []


def test_empty_map_replaces_the_last_one(load_core: SampleCoreLoader) -> None:
    core = load_core("custom", "video_views_test")
    video = _video(PRESENTS)
    with Session(core, None, video=video, options={"video_views_test_map": "screens"}) as session:
        session.options.variables["video_views_test_map"] = "empty"
        session.run()

        views = video.views
        assert views is not None
        assert views.num_views == 0
        assert views.views is None
        assert views.screens is None

    assert _log(core) == (
        "init load status:1/1 views:1/0x0/0 run status:1/1 views:1/0x0/0 unload deinit"
    )


def test_invalid_map_is_refused(load_core: SampleCoreLoader) -> None:
    core = load_core("custom", "video_views_test")
    video = _video(PRESENTS)
    with Session(core, None, video=video, options={"video_views_test_map": "screens"}) as session:
        session.options.variables["video_views_test_map"] = "invalid"
        session.run()

        # Refused maps leave the last one in effect
        views = video.views
        assert views is not None
        assert _views(views) == FRAME_VIEWS
        assert views.num_screens == 3

    assert _log(core) == (
        "init load status:1/1 views:1/0x0/0 run status:1/1 views:0/-x-/- unload deinit"
    )
