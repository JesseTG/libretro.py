"""Unit tests for :class:`.VideoViewsDriver`, :class:`.VideoViewsMixin`, and the drivers that use it."""

from __future__ import annotations

import gc
import re
from collections.abc import Callable
from ctypes import c_uint, cast, pointer
from math import inf, nan
from typing import override

import pytest

from libretro.api import (
    HardwareContext,
    PixelFormat,
    Rotation,
    VideoScreenAnchor,
    VideoScreenFlags,
    VideoScreenFormat,
    VideoScreenShow,
    VideoScreenState,
    VideoViewEye,
    VideoViewsFlags,
    VideoViewsStatus,
    VrReferenceSpace,
    retro_game_geometry,
    retro_hw_render_callback,
    retro_system_av_info,
    retro_system_timing,
    retro_video_screen,
    retro_video_screen_image,
    retro_video_view,
    retro_video_views,
)
from libretro.ctypes import TypedPointer, c_void_ptr
from libretro.drivers import (
    ArrayVideoDriver,
    MultiVideoDriver,
    VideoDriver,
    VideoViewsDriver,
    VideoViewsMixin,
)
from libretro.error import UnsupportedEnvCall

from .video_stand_ins import (
    PlainHardwareVideoDriver,
    PlainVideoDriver,
    PlainVulkanVideoDriver,
)

UINT_MAX = 2**32 - 1

PRESENTS = VideoViewsStatus.PRESENTS
HEADSET = VideoViewsStatus.PRESENTS | VideoViewsStatus.STEREO | VideoViewsStatus.HMD

INVALID_ADDRESS = 1
"""Not :obj:`None`, but reading it crashes."""

AV_INFO = retro_system_av_info(retro_game_geometry(4, 4, 4, 4), retro_system_timing(60, 44100))


def _edit[T](obj: T, **fields: object) -> T:
    for name, value in fields.items():
        setattr(obj, name, value)

    return obj


def _image(**fields: object) -> TypedPointer[retro_video_screen_image]:
    image = _edit(retro_video_screen_image(None, 48, 32, 48 * 4, PixelFormat.XRGB8888), **fields)
    return cast(pointer(image), TypedPointer[retro_video_screen_image])


def _listed(views: retro_video_views) -> list[retro_video_view]:
    assert views.views is not None
    return views.views[: views.num_views]


def _driver(status: VideoViewsStatus = PRESENTS) -> ArrayVideoDriver:
    driver = ArrayVideoDriver()
    driver.view_status = status
    return driver


class Draft:
    """A valid map to change: a DS's two screens, and an absent VMU that sits over the top one."""

    def __init__(self) -> None:
        self.views = [
            retro_video_view(0, 0, 256, 192, 0),
            retro_video_view(0, 192, 256, 192, 1),
        ]
        self.screens = [
            retro_video_screen(b"Top", VideoScreenFlags.EMPHASIS, order=2, swap_with=2, group=1),
            retro_video_screen(
                b"Bottom", state=VideoScreenState.BLANK, size=0.5, order=1, group=1
            ),
            retro_video_screen(
                b"VMU",
                VideoScreenFlags.PRIVATE,
                state=VideoScreenState.ABSENT,
                show=VideoScreenShow.OVER,
                size=0.25,
                anchor=VideoScreenAnchor.BOTTOM_RIGHT,
                opacity=0.75,
                order=3,
                owners=0b1,
            ),
        ]
        self.flags = VideoViewsFlags.SCREENS

    @property
    def vmu(self) -> retro_video_screen:
        return self.screens[2]

    def build(self) -> retro_video_views:
        return retro_video_views(self.views, flags=self.flags, screens=self.screens)

    def eyes(self, right_width: int = 256) -> None:
        """Make the top screen a pair of eyes."""
        self.views[0].eye = VideoViewEye.LEFT
        self.views.append(retro_video_view(256, 0, right_width, 192, 0, VideoViewEye.RIGHT))

    def layer(self, **fields: object) -> retro_video_screen:
        """Make the VMU a layer on the top screen."""
        return _edit(self.vmu, show=VideoScreenShow.LAYER, **fields)

    def bottom_layer(self) -> None:
        """Make the bottom screen a layer on the top one."""
        _edit(self.screens[0], swap_with=0)
        _edit(self.screens[1], show=VideoScreenShow.LAYER, group=0)


type Change = Callable[[Draft], object]


def _absent_layer_on(base: int) -> retro_video_screen:
    return retro_video_screen(state=VideoScreenState.ABSENT, show=VideoScreenShow.LAYER, base=base)


# Each change, and the start of the reason the map is refused
REFUSED: dict[str, tuple[Change, str]] = {
    "view-zero-width": (lambda d: _edit(d.views[0], width=0), "View 0 is 0x192"),
    "view-zero-height": (lambda d: _edit(d.views[1], height=0), "View 1 is 256x0"),
    "view-past-uint-max-across": (
        lambda d: _edit(d.views[0], x=UINT_MAX - 255),
        "View 0 ends past",
    ),
    "view-past-uint-max-down": (
        lambda d: _edit(d.views[1], y=UINT_MAX - 191),
        "View 1 ends past",
    ),
    "view-past-screen-count": (lambda d: _edit(d.views[1], screen=3), "View 1 is on screen 3"),
    "aspect-ratio-under-0.01": (
        lambda d: _edit(d.views[0], aspect_ratio=0.0099),
        "View 0's aspect ratio",
    ),
    "aspect-ratio-over-100": (
        lambda d: _edit(d.views[0], aspect_ratio=100.01),
        "View 0's aspect ratio",
    ),
    "aspect-ratio-infinite": (
        lambda d: _edit(d.views[0], aspect_ratio=inf),
        "View 0's aspect ratio",
    ),
    "eye-unknown": (lambda d: _edit(d.views[0], eye=3), "View 0's eye"),
    "screen-gap": (
        lambda d: (_edit(d, flags=0), _edit(d.views[1], screen=2)),
        "Screen 1 has no views",
    ),
    "screen-two-views": (
        lambda d: d.views.append(retro_video_view(256, 0, 256, 192, 0)),
        "Screen 0 needs one view",
    ),
    "eye-unpaired": (
        lambda d: _edit(d.views[1], eye=VideoViewEye.LEFT),
        "Screen 1 needs one view",
    ),
    "eyes-both-left": (
        lambda d: (d.eyes(), _edit(d.views[2], eye=VideoViewEye.LEFT)),
        "Screen 0 needs one view",
    ),
    "eyes-different-sizes": (lambda d: d.eyes(right_width=255), "Screen 0's eyes"),
    "eyes-and-a-view": (
        lambda d: (d.eyes(), d.views.append(retro_video_view(0, 0, 256, 192, 0))),
        "Screen 0 needs one view",
    ),
    "active-viewless": (
        lambda d: _edit(d.vmu, state=VideoScreenState.ACTIVE),
        "Screen 2 has no views",
    ),
    "blank-viewless": (
        lambda d: _edit(d.vmu, state=VideoScreenState.BLANK),
        "Screen 2 has no views",
    ),
    "image-and-views": (
        lambda d: _edit(d.screens[1], image=_image()),
        "Screen 1 has an image and views",
    ),
    "image-zero-width": (
        lambda d: _edit(d.vmu, image=_image(width=0)),
        "Screen 2's image is 0x32",
    ),
    "image-zero-height": (
        lambda d: _edit(d.vmu, image=_image(height=0)),
        "Screen 2's image is 48x0",
    ),
    "image-pitch-xrgb8888": (
        lambda d: _edit(d.vmu, image=_image(pitch=48 * 4 - 1)),
        "Screen 2's image has a pitch",
    ),
    "image-pitch-rgb565": (
        lambda d: _edit(d.vmu, image=_image(format=PixelFormat.RGB565, pitch=48 * 2 - 1)),
        "Screen 2's image has a pitch",
    ),
    "image-pitch-0rgb1555": (
        lambda d: _edit(d.vmu, image=_image(format=PixelFormat.RGB1555, pitch=48 * 2 - 1)),
        "Screen 2's image has a pitch",
    ),
    "image-pitch-argb8888": (
        lambda d: _edit(d.vmu, image=_image(format=VideoScreenFormat.ARGB8888, pitch=191)),
        "Screen 2's image has a pitch",
    ),
    "image-aspect-ratio": (
        lambda d: _edit(d.vmu, image=_image(aspect_ratio=101)),
        "Screen 2's image's aspect ratio",
    ),
    "show-unknown": (lambda d: _edit(d.vmu, show=4), "Screen 2's show"),
    "state-unknown": (lambda d: _edit(d.vmu, state=3), "Screen 2's state"),
    "state-unknown-viewed": (lambda d: _edit(d.screens[0], state=3), "Screen 0's state"),
    "base-past-count": (lambda d: _edit(d.screens[1], base=3), "Screen 1's base"),
    "opacity-over-1": (lambda d: _edit(d.vmu, opacity=1.01), "Screen 2's opacity"),
    "opacity-negative": (lambda d: _edit(d.vmu, opacity=-0.01), "Screen 2's opacity"),
    "opacity-nan": (lambda d: _edit(d.vmu, opacity=nan), "Screen 2's opacity"),
    "private-ownerless": (lambda d: _edit(d.vmu, owners=0), "Screen 2 is private"),
    "anchor-unknown": (lambda d: _edit(d.vmu, anchor=9), "Screen 2's anchor"),
    "size-negative": (lambda d: _edit(d.screens[1], size=-0.5), "Screen 1's size"),
    "size-nan": (lambda d: _edit(d.screens[1], size=nan), "Screen 1's size"),
    "size-infinite": (lambda d: _edit(d.screens[1], size=inf), "Screen 1's size"),
    "over-size": (lambda d: _edit(d.vmu, size=1.01), "Screen 2 is drawn over another"),
    "over-self": (lambda d: _edit(d.vmu, base=2), "Screen 2 is drawn over a screen that"),
    "over-over": (
        lambda d: _edit(d.screens[0], show=VideoScreenShow.OVER, base=1),
        "Screen 2 is drawn over a screen that",
    ),
    "over-layer": (
        lambda d: (d.bottom_layer(), _edit(d.vmu, base=1)),
        "Screen 2 is drawn over a screen that",
    ),
    "order-mixed": (lambda d: _edit(d.vmu, order=0), "Some screens have an order"),
    "order-mixed-first": (lambda d: _edit(d.screens[0], order=0), "Some screens have an order"),
    "swap-self": (lambda d: _edit(d.screens[0], swap_with=1), "Screen 0 swaps with itself"),
    "swap-past-count": (
        lambda d: _edit(d.screens[0], swap_with=4),
        "Screen 0 swaps with screen 3",
    ),
    "swap-disagree": (
        lambda d: _edit(d.screens[1], swap_with=3),
        "Screen 1 or 2 is already in another pair",
    ),
    "swap-layer": (
        lambda d: (d.layer(), _edit(d.screens[0], swap_with=3)),
        "Screen 0 swaps with layer 2",
    ),
    "layer-self": (lambda d: d.layer(base=2), "Layer 2's base"),
    "layer-on-layer": (
        lambda d: (d.layer(), d.screens.append(_absent_layer_on(2))),
        "Layer 3's base",
    ),
    "layer-on-over": (lambda d: d.screens.append(_absent_layer_on(2)), "Layer 3's base"),
    "layer-swap": (lambda d: d.layer(swap_with=1), "Layer 2 is in a pair"),
    "layer-group": (lambda d: d.layer(group=1), "Layer 2 is in a pair or a group"),
    "layer-past-64": (lambda d: d.layer(x=64.01, width=1, height=1), "Layer 2's rectangle"),
    "layer-nan": (lambda d: d.layer(width=nan), "Layer 2's rectangle"),
    "layer-infinite": (lambda d: d.layer(y=-inf), "Layer 2's rectangle"),
    "layer-negative-size": (lambda d: d.layer(width=-0.5, height=0.5), "Layer 2 is -0"),
    "layer-one-side": (lambda d: d.layer(width=0.5), "Layer 2 has no image"),
}

ACCEPTED: dict[str, Change] = {
    "as-drafted": lambda _: None,
    "no-screens-flag": lambda d: (
        _edit(d, flags=0),
        [_edit(screen, anchor=99) for screen in d.screens],
    ),
    "no-screens": lambda d: d.screens.clear(),
    "view-at-uint-max": lambda d: _edit(d.views[0], x=UINT_MAX - 256),
    "aspect-ratio-0.01": lambda d: _edit(d.views[0], aspect_ratio=0.01),
    "aspect-ratio-100": lambda d: _edit(d.views[0], aspect_ratio=100),
    "aspect-ratio-negative": lambda d: _edit(d.views[0], aspect_ratio=-1),
    "aspect-ratio-nan": lambda d: _edit(d.views[0], aspect_ratio=nan),
    "aspect-ratio-minus-infinity": lambda d: _edit(d.views[0], aspect_ratio=-inf),
    "eyes": lambda d: d.eyes(),
    "absent-viewed": lambda d: d.views.append(retro_video_view(256, 0, 48, 32, 2)),
    "image": lambda d: _edit(d.vmu, image=_image(), state=VideoScreenState.ACTIVE),
    "image-absent": lambda d: _edit(d.vmu, image=_image()),
    "image-pitch-rgb565": lambda d: _edit(
        d.vmu, image=_image(format=PixelFormat.RGB565, pitch=48 * 2)
    ),
    # Left out by a frontend that can't take them, but not refused
    "image-format-unknown": lambda d: _edit(d.vmu, image=_image(format=7, pitch=1)),
    "image-argb8888-off-a-layer": lambda d: _edit(
        d.vmu, image=_image(format=VideoScreenFormat.ARGB8888)
    ),
    "opacity-1": lambda d: _edit(d.vmu, opacity=1),
    "opacity-0": lambda d: _edit(d.vmu, opacity=0),
    "size-negative-zero": lambda d: _edit(d.screens[1], size=-0.0),
    "size-huge": lambda d: _edit(d.screens[1], size=3e38),
    "over-size-1": lambda d: _edit(d.vmu, size=1),
    "over-hidden": lambda d: _edit(d.screens[0], show=VideoScreenShow.HIDDEN),
    "order-none": lambda d: [_edit(screen, order=0) for screen in d.screens],
    "swap-one-side": lambda d: (
        _edit(d.screens[0], swap_with=0),
        _edit(d.screens[1], swap_with=1),
    ),
    "swap-both-sides": lambda d: _edit(d.screens[1], swap_with=1),
    "layer": lambda d: d.layer(),
    "layer-from-the-frame": lambda d: d.bottom_layer(),
    "layer-on-hidden": lambda d: (d.layer(), _edit(d.screens[0], show=VideoScreenShow.HIDDEN)),
    "layer-at-the-limits": lambda d: d.layer(x=-64, y=64, width=64, height=64),
    "layer-image-one-side": lambda d: d.layer(x=0.5, height=1, image=_image()),
    "layer-unordered": lambda d: d.layer(order=0),
    "layer-ignored-fields": lambda d: d.layer(anchor=99, size=nan, blend=99),
    "unknown-flags": lambda d: (
        _edit(d, flags=d.flags | 1 << 31),
        _edit(d.screens[1], flags=1 << 31),
    ),
    "eight-screens": lambda d: d.screens.extend(
        retro_video_screen(state=VideoScreenState.ABSENT, order=4 + i) for i in range(5)
    ),
}


@pytest.mark.parametrize(("change", "reason"), REFUSED.values(), ids=REFUSED.keys())
def test_map_that_breaks_a_rule_is_refused(change: Change, reason: str) -> None:
    draft = Draft()
    change(draft)
    driver = _driver()
    with pytest.raises(UnsupportedEnvCall, match=f"^{re.escape(reason)}"):
        driver.views = draft.build()

    assert driver.views is None


@pytest.mark.parametrize("change", ACCEPTED.values(), ids=ACCEPTED.keys())
def test_map_that_keeps_the_rules_is_accepted(change: Change) -> None:
    draft = Draft()
    change(draft)
    driver = _driver()
    driver.views = draft.build()

    stored = driver.views
    assert stored is not None
    assert stored.num_views == len(draft.views)


def test_empty_map_is_accepted_without_reading_the_rest() -> None:
    views = retro_video_views(
        flags=VideoViewsFlags.SCREENS | VideoViewsFlags.TRACKED,
        reference_space=VrReferenceSpace.STAGE,
        num_screens=99,
        screens=cast(c_void_ptr(INVALID_ADDRESS), TypedPointer[retro_video_screen]),
        screens_left_out=cast(c_void_ptr(INVALID_ADDRESS), TypedPointer[c_uint]),
    )
    driver = _driver(HEADSET)
    driver.views = views

    stored = driver.views
    assert stored is not None
    assert stored.num_views == 0
    assert stored.views is None
    assert stored.flags == VideoViewsFlags.SCREENS | VideoViewsFlags.TRACKED
    assert stored.reference_space == VrReferenceSpace.STAGE
    assert stored.num_screens == 0
    assert stored.screens is None
    assert stored.screens_left_out is None


def test_screens_are_not_read_without_the_flag() -> None:
    # A core built against an older libretro.h has no fields for them
    views = retro_video_views(
        Draft().views,
        num_screens=99,
        screens=cast(c_void_ptr(INVALID_ADDRESS), TypedPointer[retro_video_screen]),
        screens_left_out=cast(c_void_ptr(INVALID_ADDRESS), TypedPointer[c_uint]),
    )
    driver = _driver()
    driver.views = views

    stored = driver.views
    assert stored is not None
    assert stored.num_views == 2
    assert stored.num_screens == 0


def test_eight_views_are_the_most() -> None:
    views = [retro_video_view(i, 0, 1, 1, i) for i in range(9)]
    driver = _driver()
    driver.views = retro_video_views(views[:8])
    with pytest.raises(UnsupportedEnvCall):
        driver.views = retro_video_views(views)


def test_eight_screens_are_the_most() -> None:
    draft = Draft()
    draft.screens.extend(
        retro_video_screen(state=VideoScreenState.ABSENT, order=4 + i) for i in range(6)
    )
    with pytest.raises(UnsupportedEnvCall):
        _driver().views = draft.build()


def test_views_at_null_are_refused() -> None:
    with pytest.raises(UnsupportedEnvCall):
        _driver().views = retro_video_views(None, num_views=1)


def test_screens_at_null_are_refused() -> None:
    views = retro_video_views(Draft().views, flags=VideoViewsFlags.SCREENS, num_screens=2)
    with pytest.raises(UnsupportedEnvCall):
        _driver().views = views


L, R, N = VideoViewEye.LEFT, VideoViewEye.RIGHT, VideoViewEye.NONE
STEREO = PRESENTS | VideoViewsStatus.STEREO


@pytest.mark.parametrize(
    ("eyes", "status", "accepted"),
    [
        ([(0, L), (0, R)], HEADSET, True),
        ([(0, L), (0, R), (1, N)], HEADSET, True),
        ([(0, N), (1, N)], HEADSET, False),
        ([(0, L), (0, R), (1, L), (1, R)], HEADSET, False),
        ([(0, N), (1, N)], STEREO, True),
        ([(0, L), (0, R), (1, L), (1, R)], STEREO, True),
    ],
    ids=["pair", "pair-and-screen", "screens", "two-pairs", "screens-off-hmd", "pairs-off-hmd"],
)
def test_tracked_map_needs_one_pair_of_eyes_on_a_headset(
    eyes: list[tuple[int, VideoViewEye]], status: VideoViewsStatus, accepted: bool
) -> None:
    views = retro_video_views(
        [retro_video_view(256 * i, 0, 256, 192, s, e) for i, (s, e) in enumerate(eyes)],
        flags=VideoViewsFlags.TRACKED,
    )
    driver = _driver(status)
    if accepted:
        driver.views = views
        assert driver.views is not None
    else:
        with pytest.raises(UnsupportedEnvCall):
            driver.views = views


def test_refused_map_keeps_the_previous_one() -> None:
    driver = _driver()
    driver.views = Draft().build()
    broken = Draft()
    _edit(broken.views[0], width=0)
    with pytest.raises(UnsupportedEnvCall):
        driver.views = broken.build()

    stored = driver.views
    assert stored is not None
    assert _listed(stored)[0].width == 256


def test_driver_keeps_its_own_copy() -> None:
    draft = Draft()
    sent = draft.build()
    driver = _driver()
    driver.views = sent

    # A core may reuse or free its map once the call returns
    _listed(sent)[0].width = 1
    assert sent.screens is not None
    sent.screens[0].name = b"Changed"
    del draft, sent
    gc.collect()

    stored = driver.views
    assert stored is not None
    assert _listed(stored)[0].width == 256
    assert stored.screens is not None
    assert [screen.name for screen in stored.screens[: stored.num_screens]] == [
        b"Top",
        b"Bottom",
        b"VMU",
    ]


def test_driver_hands_out_copies() -> None:
    driver = _driver()
    driver.views = Draft().build()
    first = driver.views
    assert first is not None
    _listed(first)[0].width = 1

    second = driver.views
    assert second is not None
    assert _listed(second)[0].width == 256


def test_none_forgets_the_map() -> None:
    driver = _driver()
    driver.views = Draft().build()
    driver.views = None
    assert driver.views is None


def test_status_is_stored() -> None:
    driver = ArrayVideoDriver()
    assert driver.view_status is None

    driver.view_status = VideoViewsStatus(0)
    assert driver.view_status == 0

    driver.view_status = HEADSET
    assert driver.view_status == HEADSET

    driver.view_status = None
    assert driver.view_status is None


@pytest.mark.parametrize("driver_type", [ArrayVideoDriver, MultiVideoDriver])
@pytest.mark.parametrize(
    ("name", "value"), [("view_status", 1), ("views", retro_video_view()), ("views", 0)]
)
def test_wrong_types_are_refused(
    driver_type: Callable[[], VideoViewsDriver], name: str, value: object
) -> None:
    driver = driver_type()
    with pytest.raises(TypeError):
        setattr(driver, name, value)


def test_video_drivers_take_views() -> None:
    for driver in (ArrayVideoDriver(), MultiVideoDriver()):
        assert isinstance(driver, VideoViewsDriver)
        assert driver.view_status is None
        assert driver.views is None


def test_moderngl_video_driver_takes_views() -> None:
    pytest.importorskip("moderngl")
    from libretro.drivers.video.opengl.moderngl import ModernGlVideoDriver

    driver = ModernGlVideoDriver()
    assert isinstance(driver, VideoViewsDriver)
    assert driver.view_status is None
    assert driver.views is None


def test_driver_without_the_properties_doesnt_take_views() -> None:
    assert not isinstance(PlainVideoDriver(), VideoViewsDriver)


def test_mixin_runs_the_driver_s_own_constructor_too() -> None:
    class Driver(VideoViewsMixin, PlainVideoDriver):
        pass

    driver = Driver()
    assert driver.view_status is None
    assert driver.views is None
    assert driver.rotation == Rotation.NONE  # Set by PlainVideoDriver.__init__


class GlVideoDriver(VideoViewsMixin, PlainHardwareVideoDriver):
    """Claims OpenGL, so that :class:`.MultiVideoDriver` switches to it."""


class PickyVideoDriver(GlVideoDriver):
    """Refuses every map that has views."""

    @override
    def _check_views(self, views: retro_video_views) -> None:
        super()._check_views(views)
        if views.num_views:
            raise UnsupportedEnvCall("No views")


def _only(driver: VideoDriver) -> MultiVideoDriver:
    return MultiVideoDriver({HardwareContext.NONE: lambda: driver})


def _request(context: HardwareContext) -> retro_hw_render_callback:
    return retro_hw_render_callback(context_type=context)


def test_multi_takes_views_before_its_initialized() -> None:
    inner = ArrayVideoDriver()
    multi = _only(inner)
    multi.view_status = PRESENTS
    multi.views = Draft().build()

    for _ in range(2):  # Before and after it's initialized
        assert multi.view_status == PRESENTS
        assert multi.views is not None
        assert inner.view_status == PRESENTS
        stored = inner.views
        assert stored is not None
        assert stored.num_views == 2
        multi.system_av_info = AV_INFO


def test_multi_forwards_to_its_active_driver() -> None:
    inner = ArrayVideoDriver()
    multi = _only(inner)
    multi.system_av_info = AV_INFO

    multi.view_status = HEADSET
    multi.views = Draft().build()
    assert inner.view_status == HEADSET
    assert inner.views is not None

    multi.views = None
    multi.view_status = None
    assert inner.views is None
    assert inner.view_status is None


def test_multi_hands_both_to_the_driver_it_switches_to() -> None:
    gl = GlVideoDriver()
    multi = MultiVideoDriver(
        {HardwareContext.NONE: ArrayVideoDriver, HardwareContext.OPENGL_CORE: lambda: gl}
    )
    multi.view_status = PRESENTS
    multi.system_av_info = AV_INFO
    multi.views = Draft().build()

    multi.set_context(_request(HardwareContext.OPENGL_CORE))
    multi.reinit()
    assert multi.active_context == HardwareContext.OPENGL_CORE
    assert gl.view_status == PRESENTS
    stored = gl.views
    assert stored is not None
    assert stored.num_views == 2


def test_multi_refuses_a_map_its_driver_refuses() -> None:
    multi = _only(PickyVideoDriver())
    multi.view_status = PRESENTS
    multi.system_av_info = AV_INFO
    multi.views = retro_video_views()
    with pytest.raises(UnsupportedEnvCall):
        multi.views = Draft().build()

    stored = multi.views
    assert stored is not None
    assert stored.num_views == 0


def test_multi_drops_a_map_its_new_driver_refuses() -> None:
    multi = MultiVideoDriver(
        {HardwareContext.NONE: ArrayVideoDriver, HardwareContext.OPENGL_CORE: PickyVideoDriver}
    )
    multi.view_status = PRESENTS
    multi.views = Draft().build()

    multi.set_context(_request(HardwareContext.OPENGL_CORE))
    assert multi.view_status == PRESENTS
    assert multi.views is None


def test_multi_refuses_views_for_a_driver_without_them() -> None:
    multi = MultiVideoDriver({HardwareContext.NONE: PlainVideoDriver})
    multi.view_status = PRESENTS
    assert multi.view_status is None

    with pytest.raises(UnsupportedEnvCall):
        multi.views = Draft().build()

    assert multi.views is None


def test_multi_keeps_both_until_a_driver_takes_them() -> None:
    multi = MultiVideoDriver(
        {
            HardwareContext.NONE: ArrayVideoDriver,
            HardwareContext.VULKAN: PlainVulkanVideoDriver,
            HardwareContext.OPENGL_CORE: GlVideoDriver,
        }
    )
    multi.view_status = PRESENTS
    multi.views = Draft().build()

    multi.set_context(_request(HardwareContext.VULKAN))
    assert multi.view_status is None
    assert multi.views is None

    multi.view_status = HEADSET
    multi.set_context(_request(HardwareContext.OPENGL_CORE))
    assert multi.view_status == HEADSET
    stored = multi.views
    assert stored is not None
    assert stored.num_views == 2


def test_multi_forwards_to_the_driver_that_draws_until_the_switch() -> None:
    inner, gl = ArrayVideoDriver(), GlVideoDriver()
    multi = MultiVideoDriver(
        {HardwareContext.NONE: lambda: inner, HardwareContext.OPENGL_CORE: lambda: gl}
    )
    multi.system_av_info = AV_INFO
    multi.set_context(_request(HardwareContext.OPENGL_CORE))

    multi.view_status = PRESENTS
    multi.views = Draft().build()
    for driver in (inner, gl):
        assert driver.view_status == PRESENTS
        assert driver.views is not None
