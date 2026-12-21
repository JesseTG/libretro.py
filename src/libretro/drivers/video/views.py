"""
:class:`~typing.Protocol` and mixin for video drivers that answer the views environment calls.

.. seealso::

    :mod:`libretro.api.video.views`
        The matching :mod:`ctypes` types.
"""

from abc import abstractmethod
from collections.abc import Sequence
from copy import deepcopy
from ctypes import c_float
from math import inf
from typing import Protocol, override, runtime_checkable

from libretro.api.video import (
    RETRO_VIDEO_SCREENS_MAX,
    RETRO_VIDEO_VIEWS_MAX,
    PixelFormat,
    VideoScreenAnchor,
    VideoScreenFlags,
    VideoScreenFormat,
    VideoScreenShow,
    VideoScreenState,
    VideoViewEye,
    VideoViewsFlags,
    VideoViewsStatus,
    retro_video_screen,
    retro_video_screen_image,
    retro_video_view,
    retro_video_views,
)
from libretro.error import UnsupportedEnvCall

from .driver import VideoDriver

_UINT_MAX = 2**32 - 1

_MIN_ASPECT_RATIO = c_float(0.01).value
"""0.01 as the ``float`` that a core sends, which is a little less than 0.01."""

_MAX_ASPECT_RATIO = 100.0

_LAYER_EXTENT = 64.0
"""How far a layer's rectangle may reach past its root, in root widths or heights."""

_PIXEL_SIZES: dict[int, int] = {
    PixelFormat.RGB1555: 2,
    PixelFormat.XRGB8888: 4,
    PixelFormat.RGB565: 2,
    VideoScreenFormat.ARGB8888: 4,
}
"""Bytes per pixel of the image formats whose pitch is checked; the list of formats is open."""

_ROOT_SHOWS = (VideoScreenShow.SHOWN, VideoScreenShow.HIDDEN)
"""What a screen that others are drawn over or stacked on may show as."""


@runtime_checkable
class VideoViewsDriver(VideoDriver, Protocol):
    """
    Protocol for video drivers that answer the views environment calls.

    :class:`.CompositeEnvironmentDriver` answers
    :attr:`.EnvironmentCall.GET_VIDEO_VIEWS_STATUS` with :attr:`view_status`,
    and hands each :attr:`.EnvironmentCall.SET_VIDEO_VIEWS` map to :attr:`views`.
    It refuses both calls for other video drivers.

    .. seealso::

        :mod:`libretro.api.video.views`
            The matching :mod:`ctypes` types.

        :class:`VideoViewsMixin`
            An implementation that checks and stores what the core sends.
    """

    @property
    @abstractmethod
    def view_status(self) -> VideoViewsStatus | None:
        """
        What the driver tells a core that asks for :attr:`.EnvironmentCall.GET_VIDEO_VIEWS_STATUS`,
        or :obj:`None` to refuse both views calls.

        Set it before the core loads,
        as a core may stop asking after the first refusal.

        :raises TypeError: If set to anything other than
            a :class:`.VideoViewsStatus` or :obj:`None`.
        """
        ...

    @view_status.setter
    @abstractmethod
    def view_status(self, status: VideoViewsStatus | None) -> None:
        """See :attr:`view_status`."""
        ...

    @property
    @abstractmethod
    def views(self) -> retro_video_views | None:
        """
        A copy of the last map that the driver accepted,
        or :obj:`None` if there isn't one.

        Setting a map copies it,
        so the caller may change or free it afterwards.
        A map with no views is valid and clears the views.

        :raises TypeError: If set to anything other than
            a :class:`.retro_video_views` or :obj:`None`.
        :raises UnsupportedEnvCall: If set to a map that the driver refuses.
            The previous map stays.

        .. seealso::

            :attr:`.EnvironmentCall.SET_VIDEO_VIEWS`
                The environment call that sets this property.
        """
        ...

    @views.setter
    @abstractmethod
    def views(self, views: retro_video_views | None) -> None:
        """See :attr:`views`."""
        ...


class VideoViewsMixin(VideoViewsDriver):
    """
    Implements :class:`VideoViewsDriver` by checking and storing what the core sends.

    It refuses a map that breaks the rules of :attr:`.EnvironmentCall.SET_VIDEO_VIEWS`,
    as RetroArch does.
    It doesn't draw views, so it can't leave a screen out:
    it accepts every valid map in full.

    List it before the driver's other base classes,
    and call ``super().__init__()`` from the driver's ``__init__``.
    """

    def __init__(self) -> None:
        """Initialize the mixin without a status or a map."""
        super().__init__()
        self._view_status: VideoViewsStatus | None = None
        self._views: retro_video_views | None = None

    @property
    @override
    def view_status(self) -> VideoViewsStatus | None:
        return self._view_status

    @view_status.setter
    @override
    def view_status(self, status: VideoViewsStatus | None) -> None:
        if status is not None and not isinstance(status, VideoViewsStatus):
            raise TypeError(f"Expected a VideoViewsStatus or None, got {type(status).__name__}")

        self._view_status = status

    @property
    @override
    def views(self) -> retro_video_views | None:
        return deepcopy(self._views)

    @views.setter
    @override
    def views(self, views: retro_video_views | None) -> None:
        if views is not None:
            if not isinstance(views, retro_video_views):
                raise TypeError(
                    f"Expected a retro_video_views or None, got {type(views).__name__}"
                )

            self._check_views(views)

        self._store_views(views)

    def _check_views(self, views: retro_video_views) -> None:
        """
        Check a map against the rules of :attr:`.EnvironmentCall.SET_VIDEO_VIEWS`.

        Reads only as many views and screens as the map says it has,
        and no screens without :attr:`.VideoViewsFlags.SCREENS`.

        :param views: The map to check.
        :raises UnsupportedEnvCall: If the map breaks a rule.
        """
        if views.num_views == 0:
            return  # Clears the views, whatever the rest says

        view_list = _views_of(views)
        screens = _screens_of(views)
        for i, view in enumerate(view_list):
            _check_view(i, view, len(screens))

        for i, screen in enumerate(screens):
            _check_screen(i, screen, screens)

        _check_order(screens)
        _check_swaps(screens)
        _check_screen_views(view_list, screens)
        status = self._view_status
        if status and status & VideoViewsStatus.HMD and views.flags & VideoViewsFlags.TRACKED:
            eyes = [view.eye for view in view_list]
            if eyes.count(VideoViewEye.LEFT) != 1 or eyes.count(VideoViewEye.RIGHT) != 1:
                raise UnsupportedEnvCall("A tracked map needs exactly one view per eye")

    def _store_views(self, views: retro_video_views | None) -> None:
        """
        Store a copy of a map that the driver accepted.

        A map with no views is stored without its screens,
        which :meth:`_check_views` didn't check.

        :param views: The map, or :obj:`None` to forget the last one.
        """
        if views is None or views.num_views:
            self._views = deepcopy(views)
        else:
            self._views = retro_video_views(
                flags=views.flags, reference_space=views.reference_space
            )


def _views_of(views: retro_video_views) -> list[retro_video_view]:
    if views.num_views > RETRO_VIDEO_VIEWS_MAX:
        raise UnsupportedEnvCall(f"{views.num_views} views, more than {RETRO_VIDEO_VIEWS_MAX}")

    if views.views is None:
        raise UnsupportedEnvCall(f"{views.num_views} views at NULL")

    return views.views[: views.num_views]


def _screens_of(views: retro_video_views) -> list[retro_video_screen]:
    if not views.flags & VideoViewsFlags.SCREENS:
        return []  # A core built against an older libretro.h has no fields for them

    if views.num_screens > RETRO_VIDEO_SCREENS_MAX:
        raise UnsupportedEnvCall(
            f"{views.num_screens} screens, more than {RETRO_VIDEO_SCREENS_MAX}"
        )

    if views.num_screens and views.screens is None:
        raise UnsupportedEnvCall(f"{views.num_screens} screens at NULL")

    return views.screens[: views.num_screens] if views.screens else []


def _valid_aspect_ratio(ratio: float) -> bool:
    # At or below 0 means width / height, and so does NaN
    return not ratio > 0 or _MIN_ASPECT_RATIO <= ratio <= _MAX_ASPECT_RATIO


def _check_view(i: int, view: retro_video_view, num_screens: int) -> None:
    if not view.width or not view.height:
        raise UnsupportedEnvCall(f"View {i} is {view.width}x{view.height}")

    if view.x + view.width > _UINT_MAX or view.y + view.height > _UINT_MAX:
        raise UnsupportedEnvCall(f"View {i} ends past {_UINT_MAX}")

    # Without screens, at most one screen per view
    if view.screen >= (num_screens or RETRO_VIDEO_VIEWS_MAX):
        raise UnsupportedEnvCall(f"View {i} is on screen {view.screen}, past the last one")

    if not _valid_aspect_ratio(view.aspect_ratio):
        raise UnsupportedEnvCall(f"View {i}'s aspect ratio is {view.aspect_ratio}")

    if view.eye not in VideoViewEye:
        raise UnsupportedEnvCall(f"View {i}'s eye is {view.eye}")


def _check_image(i: int, image: retro_video_screen_image) -> None:
    if not image.width or not image.height:
        raise UnsupportedEnvCall(f"Screen {i}'s image is {image.width}x{image.height}")

    pixel_size = _PIXEL_SIZES.get(image.format)
    if pixel_size and image.pitch < image.width * pixel_size:
        raise UnsupportedEnvCall(f"Screen {i}'s image has a pitch of {image.pitch}")

    if not _valid_aspect_ratio(image.aspect_ratio):
        raise UnsupportedEnvCall(f"Screen {i}'s image's aspect ratio is {image.aspect_ratio}")


def _check_screen(
    i: int, screen: retro_video_screen, screens: Sequence[retro_video_screen]
) -> None:
    if screen.image is not None:
        _check_image(i, screen.image[0])

    if screen.show not in VideoScreenShow:
        raise UnsupportedEnvCall(f"Screen {i}'s show is {screen.show}")

    if screen.state not in VideoScreenState:
        raise UnsupportedEnvCall(f"Screen {i}'s state is {screen.state}")

    if screen.base >= len(screens):
        raise UnsupportedEnvCall(f"Screen {i}'s base is {screen.base}, past the last screen")

    if not 0 <= screen.opacity <= 1:
        raise UnsupportedEnvCall(f"Screen {i}'s opacity is {screen.opacity}")

    if screen.flags & VideoScreenFlags.PRIVATE and not screen.owners:
        raise UnsupportedEnvCall(f"Screen {i} is private but has no owners")

    # Also refuses a screen drawn over or stacked on itself
    base_is_root = screens[screen.base].show in _ROOT_SHOWS
    if screen.show == VideoScreenShow.LAYER:
        if not base_is_root:
            raise UnsupportedEnvCall(f"Layer {i}'s base isn't shown or hidden")

        if screen.swap_with or screen.group:
            raise UnsupportedEnvCall(f"Layer {i} is in a pair or a group")

        rect = (screen.x, screen.y, screen.width, screen.height)
        if not all(-_LAYER_EXTENT <= edge <= _LAYER_EXTENT for edge in rect):
            raise UnsupportedEnvCall(f"Layer {i}'s rectangle {rect} isn't from -64 to 64")

        if screen.width < 0 or screen.height < 0:
            raise UnsupportedEnvCall(f"Layer {i} is {screen.width}x{screen.height}")

        # An image's aspect ratio gives the side that's left at 0
        if screen.image is None and (screen.width > 0) != (screen.height > 0):
            raise UnsupportedEnvCall(
                f"Layer {i} has no image but is {screen.width}x{screen.height}"
            )
    else:
        if screen.anchor not in VideoScreenAnchor:
            raise UnsupportedEnvCall(f"Screen {i}'s anchor is {screen.anchor}")

        if not 0 <= screen.size < inf:
            raise UnsupportedEnvCall(f"Screen {i}'s size is {screen.size}")

        if screen.show == VideoScreenShow.OVER:
            if not base_is_root:
                raise UnsupportedEnvCall(
                    f"Screen {i} is drawn over a screen that isn't shown or hidden"
                )

            if screen.size > 1:
                raise UnsupportedEnvCall(f"Screen {i} is drawn over another but is taller than it")


def _check_order(screens: Sequence[retro_video_screen]) -> None:
    ordered = [screen.order != 0 for screen in screens if screen.show != VideoScreenShow.LAYER]
    if any(ordered) and not all(ordered):
        raise UnsupportedEnvCall("Some screens have an order but others don't")


def _check_swaps(screens: Sequence[retro_video_screen]) -> None:
    partners: dict[int, int] = {}
    for i, screen in enumerate(screens):
        if not screen.swap_with:
            continue

        other = screen.swap_with - 1
        if other == i:
            raise UnsupportedEnvCall(f"Screen {i} swaps with itself")

        if other >= len(screens):
            raise UnsupportedEnvCall(f"Screen {i} swaps with screen {other}, past the last one")

        if screens[other].show == VideoScreenShow.LAYER:
            raise UnsupportedEnvCall(f"Screen {i} swaps with layer {other}")

        # One side may declare the pair, but both sides must agree
        if partners.get(i, other) != other or partners.get(other, i) != i:
            raise UnsupportedEnvCall(f"Screen {i} or {other} is already in another pair")

        partners[i] = other
        partners[other] = i


def _check_screen_views(
    views: Sequence[retro_video_view], screens: Sequence[retro_video_screen]
) -> None:
    num_screens = len(screens) or max(view.screen for view in views) + 1
    for n in range(num_screens):
        # Sorted by eye: NONE, LEFT, RIGHT
        on_screen = sorted((view for view in views if view.screen == n), key=lambda v: v.eye)
        eyes = [view.eye for view in on_screen]
        screen = screens[n] if screens else None
        if screen is not None and screen.image is not None:
            if on_screen:
                raise UnsupportedEnvCall(f"Screen {n} has an image and views")
        elif not on_screen:
            if screen is None or screen.state != VideoScreenState.ABSENT:
                raise UnsupportedEnvCall(f"Screen {n} has no views")
        elif eyes == [VideoViewEye.LEFT, VideoViewEye.RIGHT]:
            left, right = on_screen
            if (left.width, left.height) != (right.width, right.height):
                raise UnsupportedEnvCall(f"Screen {n}'s eyes aren't the same size")
        elif eyes != [VideoViewEye.NONE]:
            raise UnsupportedEnvCall(f"Screen {n} needs one view, or one view per eye")


__all__ = [
    "VideoViewsDriver",
    "VideoViewsMixin",
]
