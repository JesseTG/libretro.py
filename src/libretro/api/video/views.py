"""
Types for describing how a frame divides into screens and eyes.

.. seealso::

    :mod:`libretro.drivers.video`
        libretro.py's video drivers, none of which present views yet.
"""

from collections.abc import Iterator, Sequence
from ctypes import POINTER, Array, Structure, c_float, c_uint
from dataclasses import dataclass
from enum import IntEnum, IntFlag
from typing import overload

from libretro.api._utils import MemoDict, NullPointerToNoneMixin, deepcopy_array
from libretro.ctypes import CIntArg, TypedArray, TypedPointer

from .vr import VrReferenceSpace, retro_vr_reference_space

RETRO_VIDEO_VIEWS_STATUS_PRESENTS = 1 << 0
RETRO_VIDEO_VIEWS_STATUS_STEREO = 1 << 1
RETRO_VIDEO_VIEWS_STATUS_HMD = 1 << 2

RETRO_VIDEO_VIEW_EYE_NONE = 0
RETRO_VIDEO_VIEW_EYE_LEFT = 1
RETRO_VIDEO_VIEW_EYE_RIGHT = 2

RETRO_VIDEO_VIEWS_MAX = 8
"""The most views that one :class:`retro_video_views` may hold."""

RETRO_VIDEO_VIEWS_FLAG_TRACKED = 1 << 0


class VideoViewsStatus(IntFlag):
    """
    What the frontend can do with views, as :attr:`.EnvironmentCall.GET_VIDEO_VIEWS_STATUS` reports.

    Corresponds to the ``RETRO_VIDEO_VIEWS_STATUS_*`` constants in ``libretro.h``.
    The answer can change at any time, so a core asks every frame before it draws.
    """

    PRESENTS = RETRO_VIDEO_VIEWS_STATUS_PRESENTS
    """The frontend would lay out a valid map sent now, whether or not one is set."""

    STEREO = RETRO_VIDEO_VIEWS_STATUS_STEREO
    """Both eyes are shown. Only set together with :attr:`PRESENTS`."""

    HMD = RETRO_VIDEO_VIEWS_STATUS_HMD
    """
    A headset session is running and head tracking is available.

    :attr:`.EnvironmentCall.GET_VR_FRAME_STATE` and
    :attr:`.EnvironmentCall.GET_VR_HEAD_POSE` answer,
    and a map with :attr:`.VideoViewsFlags.TRACKED` becomes the head-tracked view.
    Only set together with :attr:`PRESENTS` and :attr:`STEREO`.
    This bit is the only way a core learns that there is a headset.
    """


class VideoViewEye(IntEnum):
    """
    The eye that a :class:`retro_video_view` shows.

    Corresponds to the ``RETRO_VIDEO_VIEW_EYE_*`` constants in ``libretro.h``.
    """

    NONE = RETRO_VIDEO_VIEW_EYE_NONE
    """Not an eye: the view is a whole screen, shown the same to both."""

    LEFT = RETRO_VIDEO_VIEW_EYE_LEFT
    """The left eye."""

    RIGHT = RETRO_VIDEO_VIEW_EYE_RIGHT
    """The right eye."""


class VideoViewsFlags(IntFlag):
    """
    Options of a :class:`retro_video_views`.

    Corresponds to the ``RETRO_VIDEO_VIEWS_FLAG_*`` constants in ``libretro.h``.
    """

    TRACKED = RETRO_VIDEO_VIEWS_FLAG_TRACKED
    """
    The map's left and right views were drawn
    from this frame's :class:`.retro_vr_frame_state` eye poses and fields of view.

    While :attr:`.VideoViewsStatus.HMD` is set,
    the frontend shows those two as the headset's head-tracked view,
    and every other view as a screen.
    Such a map must hold exactly one left and one right view if it holds any,
    or it is refused.
    Without a headset the flag changes nothing.
    """


@dataclass(init=False, slots=True)
class retro_video_view(Structure):
    """
    One view of the frame: a screen, or one eye of a screen.

    Corresponds to :c:type:`retro_video_view` in ``libretro.h``.
    """

    x: int
    """Left edge of the view's rectangle in the frame, as displayed."""

    y: int
    """
    Top edge of the rectangle in the frame, as displayed.

    A GL core that renders bottom-up still measures from the top.
    """

    width: int
    """Width of the rectangle in pixels. Not 0."""

    height: int
    """Height of the rectangle in pixels. Not 0."""

    screen: int
    """Screen number, from 0 with no gaps; screen 0 is the primary."""

    eye: VideoViewEye
    """The eye this view shows."""

    aspect_ratio: float
    """
    Display aspect ratio of the view.

    At or below zero means :attr:`width` / :attr:`height`.
    Above zero, it must be from 0.01 to 100.
    """

    _fields_ = (
        ("x", c_uint),
        ("y", c_uint),
        ("width", c_uint),
        ("height", c_uint),
        ("screen", c_uint),
        ("eye", c_uint),
        ("aspect_ratio", c_float),
    )

    def __deepcopy__(self, _):
        """
        Return a copy of this view.

        Intended for use with :func:`copy.deepcopy`.
        """
        return retro_video_view(
            self.x,
            self.y,
            self.width,
            self.height,
            self.screen,
            self.eye,
            self.aspect_ratio,
        )


@dataclass(init=False, slots=True)
class retro_video_views(Structure, NullPointerToNoneMixin):
    """
    The argument of :attr:`.EnvironmentCall.SET_VIDEO_VIEWS`: how a frame divides into views.

    Corresponds to :c:type:`retro_video_views` in ``libretro.h``.

    The core draws every view into its one frame, packed however it likes,
    and this struct says where each view is.
    Each screen has one view without an eye,
    or one left and one right view of the same size.
    Zero views clear the map, and at most :data:`RETRO_VIDEO_VIEWS_MAX` are allowed.

    It acts as a sequence of its views:

    >>> from libretro.api import retro_video_view, retro_video_views
    >>> views = retro_video_views(
    ...     [retro_video_view(0, 0, 256, 192, 0), retro_video_view(0, 192, 256, 192, 1)]
    ... )
    >>> len(views)
    2
    >>> [view.y for view in views]
    [0, 192]
    """

    views: TypedPointer[retro_video_view] | None
    """The views, or :obj:`None` if :attr:`num_views` is 0."""

    num_views: int
    """The number of views."""

    flags: VideoViewsFlags
    """Options of the map."""

    reference_space: VrReferenceSpace
    """
    The space that a :attr:`~.VideoViewsFlags.TRACKED` map's poses are in.

    A :attr:`~.VrReferenceSpace.STAGE` request falls back to local
    where the runtime has no stage.
    """

    recommended_view_width: int
    """
    Output, while :attr:`.VideoViewsStatus.HMD` is set:
    the recommended width of one eye's render target, and 0 otherwise.

    The frontend doesn't change the core's geometry for it:
    a core that draws at this size reports its new frame size with
    :attr:`.EnvironmentCall.SET_SYSTEM_AV_INFO`.
    """

    recommended_view_height: int
    """The recommended height, like :attr:`recommended_view_width`."""

    _fields_ = (
        ("views", POINTER(retro_video_view)),
        ("num_views", c_uint),
        ("flags", c_uint),
        ("reference_space", retro_vr_reference_space),
        ("recommended_view_width", c_uint),
        ("recommended_view_height", c_uint),
    )

    def __init__(
        self,
        views: TypedPointer[retro_video_view]
        | TypedArray[retro_video_view]
        | Array[retro_video_view]
        | Sequence[retro_video_view]
        | None = None,
        num_views: CIntArg[c_uint] | None = None,
        flags: CIntArg[c_uint] = 0,
        reference_space: VrReferenceSpace = VrReferenceSpace.LOCAL,
        recommended_view_width: CIntArg[c_uint] = 0,
        recommended_view_height: CIntArg[c_uint] = 0,
    ):
        """
        Initialize a map of views.

        :param views: The views, as a pointer, an array, or a sequence of :class:`retro_video_view`.
        :param num_views: The number of views;
            inferred from ``views`` when it is an array or a sequence,
            and 0 when it is a pointer.
        :param flags: :class:`VideoViewsFlags`.
        :param reference_space: The space of a tracked map's poses.
        :param recommended_view_width: The frontend's recommended eye width.
        :param recommended_view_height: The frontend's recommended eye height.
        """
        if isinstance(views, Sequence) and not isinstance(views, Array):
            items = list(views)
            views = (retro_video_view * len(items))(*items)
        if num_views is None:
            num_views = len(views) if isinstance(views, Array) else 0

        super(retro_video_views, self).__init__(
            views,
            num_views,
            flags,
            reference_space,
            recommended_view_width,
            recommended_view_height,
        )

    def __len__(self):
        """Return the number of views."""
        return self.num_views

    @overload
    def __getitem__(self, item: int) -> retro_video_view: ...
    @overload
    def __getitem__(self, item: "slice[int | None]") -> list[retro_video_view]: ...
    def __getitem__(
        self, item: "int | slice[int | None]"
    ) -> retro_video_view | list[retro_video_view]:
        """
        Return a view by index, or a list of views by slice.

        :param item: An integer index or slice.
        :return: A single :class:`retro_video_view` or a list of them.
        :raises RuntimeError: If :attr:`views` is :obj:`None` but :attr:`num_views` isn't 0.
        :raises IndexError: If ``item`` is an integer outside ``[-len, len)``.
        :raises TypeError: If ``item`` is neither an :class:`int` nor a :class:`slice`.
        """
        if self.num_views and not self.views:
            raise RuntimeError("views is NULL")

        match item:
            case int(i):
                n = len(self)
                if not (-n <= i < n):
                    raise IndexError(f"Expected {-n} <= index < {n}, got {i}")
                assert self.views is not None
                return self.views[i % n]
            case slice() as s:
                return [self[i] for i in range(*s.indices(len(self)))]
            case _:
                raise TypeError(f"Expected an int or slice, got {type(item).__name__}")

    def __iter__(self) -> Iterator[retro_video_view]:
        """Iterate over the views."""
        if not self.views:
            return
        for i in range(self.num_views):
            yield self.views[i]

    def __contains__(self, item: object) -> bool:
        """
        Test whether ``item`` appears in this sequence.

        :param item: The element to search for.
        :return: :obj:`True` if found, :obj:`False` otherwise.
        """
        return any(v is item or v == item for v in self)

    def __reversed__(self) -> Iterator[retro_video_view]:
        """Iterate over the views in reverse order."""
        if not self.views:
            return
        for i in range(self.num_views - 1, -1, -1):
            yield self.views[i]

    def count(self, value: object) -> int:
        """
        Count occurrences of ``value`` in this sequence.

        :param value: The element to count.
        :return: The number of times ``value`` appears.
        """
        return sum(1 for v in self if v is value or v == value)

    def index(self, value: object, start: int = 0, stop: int | None = None) -> int:
        """
        Return the index of the first occurrence of ``value``.

        :param value: The element to search for.
        :param start: Optional start index (inclusive).
        :param stop: Optional stop index (exclusive).
        :return: The index of the first match within ``[start, stop)``.
        :raises ValueError: If ``value`` is not found within the given range.
        """
        n = len(self)
        if start < 0:
            start = max(n + start, 0)
        if stop is None:
            stop = n
        elif stop < 0:
            stop = max(n + stop, 0)
        for i in range(start, min(stop, n)):
            v = self[i]
            if v is value or v == value:
                return i
        raise ValueError(f"{value!r} is not in sequence")

    def __deepcopy__(self, memodict: MemoDict = None):
        """
        Return a deep copy of this map, including its views.

        Intended for use with :func:`copy.deepcopy`.
        """
        return retro_video_views(
            deepcopy_array(self.views, self.num_views, memodict),
            self.num_views,
            self.flags,
            self.reference_space,
            self.recommended_view_width,
            self.recommended_view_height,
        )


Sequence.register(retro_video_views)  # type: ignore
# Sequence.register isn't part of the type stubs


__all__ = [
    "RETRO_VIDEO_VIEWS_MAX",
    "VideoViewsStatus",
    "VideoViewEye",
    "VideoViewsFlags",
    "retro_video_view",
    "retro_video_views",
]
