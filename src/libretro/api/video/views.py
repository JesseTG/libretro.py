"""
Types for describing how a frame divides into screens and eyes,
and how the frontend should show each screen.

.. seealso::

    :mod:`libretro.drivers.video`
        libretro.py's video drivers, none of which present views yet.
"""

from collections.abc import Sequence
from ctypes import POINTER, Array, Structure, c_char_p, c_float, c_size_t, c_uint
from dataclasses import dataclass
from enum import IntEnum, IntFlag
from typing import SupportsIndex

from libretro.api._utils import MemoDict, NullPointerToNoneMixin, deepcopy_array
from libretro.ctypes import TypedArray, TypedPointer, c_void_ptr

from .frame import PixelFormat
from .vr import VrReferenceSpace, retro_vr_reference_space

RETRO_VIDEO_VIEWS_STATUS_PRESENTS = 1 << 0
RETRO_VIDEO_VIEWS_STATUS_STEREO = 1 << 1
RETRO_VIDEO_VIEWS_STATUS_HMD = 1 << 2
RETRO_VIDEO_VIEWS_STATUS_SCREENS = 1 << 3
RETRO_VIDEO_VIEWS_STATUS_IMAGES = 1 << 4
RETRO_VIDEO_VIEWS_STATUS_BLEND_ALPHA = 1 << 5
RETRO_VIDEO_VIEWS_STATUS_BLEND_ADD = 1 << 6
RETRO_VIDEO_VIEWS_STATUS_BLEND_MULTIPLY = 1 << 7
RETRO_VIDEO_VIEWS_STATUS_BLEND_NONE = 1 << 8

RETRO_VIDEO_VIEW_EYE_NONE = 0
RETRO_VIDEO_VIEW_EYE_LEFT = 1
RETRO_VIDEO_VIEW_EYE_RIGHT = 2

RETRO_VIDEO_VIEWS_MAX = 8
"""The most views that one :class:`retro_video_views` may hold."""

RETRO_VIDEO_SCREENS_MAX = 8
"""The most screens that one :class:`retro_video_views` may describe."""

RETRO_VIDEO_VIEWS_FLAG_TRACKED = 1 << 0
RETRO_VIDEO_VIEWS_FLAG_SCREENS = 1 << 1

RETRO_VIDEO_SCREEN_SHOW_SHOWN = 0
RETRO_VIDEO_SCREEN_SHOW_HIDDEN = 1
RETRO_VIDEO_SCREEN_SHOW_OVER = 2
RETRO_VIDEO_SCREEN_SHOW_LAYER = 3

RETRO_VIDEO_SCREEN_STATE_ACTIVE = 0
RETRO_VIDEO_SCREEN_STATE_BLANK = 1
RETRO_VIDEO_SCREEN_STATE_ABSENT = 2

RETRO_VIDEO_SCREEN_ANCHOR_DEFAULT = 0
RETRO_VIDEO_SCREEN_ANCHOR_TOP_LEFT = 1
RETRO_VIDEO_SCREEN_ANCHOR_TOP = 2
RETRO_VIDEO_SCREEN_ANCHOR_TOP_RIGHT = 3
RETRO_VIDEO_SCREEN_ANCHOR_LEFT = 4
RETRO_VIDEO_SCREEN_ANCHOR_RIGHT = 5
RETRO_VIDEO_SCREEN_ANCHOR_BOTTOM_LEFT = 6
RETRO_VIDEO_SCREEN_ANCHOR_BOTTOM = 7
RETRO_VIDEO_SCREEN_ANCHOR_BOTTOM_RIGHT = 8

RETRO_VIDEO_SCREEN_FLAG_NO_INPUT = 1 << 0
RETRO_VIDEO_SCREEN_FLAG_EMPHASIS = 1 << 1
RETRO_VIDEO_SCREEN_FLAG_PRIVATE = 1 << 2
RETRO_VIDEO_SCREEN_FLAG_SHARP = 1 << 3
RETRO_VIDEO_SCREEN_FLAG_INTEGER = 1 << 4
RETRO_VIDEO_SCREEN_FLAG_GROUP_VERTICAL = 1 << 5
RETRO_VIDEO_SCREEN_FLAG_UPRIGHT = 1 << 6
RETRO_VIDEO_SCREEN_FLAG_LAYER_OFF = 1 << 7
RETRO_VIDEO_SCREEN_FLAG_NO_SHADER = 1 << 8

RETRO_VIDEO_SCREEN_BLEND_ALPHA = 0
RETRO_VIDEO_SCREEN_BLEND_ADD = 1
RETRO_VIDEO_SCREEN_BLEND_MULTIPLY = 2
RETRO_VIDEO_SCREEN_BLEND_NONE = 3

RETRO_VIDEO_SCREEN_FORMAT_ARGB8888 = 0x100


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

    SCREENS = RETRO_VIDEO_VIEWS_STATUS_SCREENS
    """
    The frontend follows each :class:`retro_video_screen`'s name, show, and state,
    and its :attr:`~.VideoScreenFlags.NO_INPUT` and :attr:`~.VideoScreenFlags.UPRIGHT` flags.

    It treats the other fields as hints.
    Only set together with :attr:`PRESENTS`.
    """

    IMAGES = RETRO_VIDEO_VIEWS_STATUS_IMAGES
    """
    The frontend draws screens that have their own :attr:`~.retro_video_screen.image`,
    and lends buffers for them.

    Only set together with :attr:`SCREENS`.

    .. seealso:: :attr:`.EnvironmentCall.GET_VIDEO_SCREEN_BUFFER`
    """

    BLEND_ALPHA = RETRO_VIDEO_VIEWS_STATUS_BLEND_ALPHA
    """
    The frontend draws layers that use :attr:`.VideoScreenBlend.ALPHA`.

    Only set together with :attr:`SCREENS`.
    """

    BLEND_ADD = RETRO_VIDEO_VIEWS_STATUS_BLEND_ADD
    """Like :attr:`BLEND_ALPHA`, for :attr:`.VideoScreenBlend.ADD`."""

    BLEND_MULTIPLY = RETRO_VIDEO_VIEWS_STATUS_BLEND_MULTIPLY
    """Like :attr:`BLEND_ALPHA`, for :attr:`.VideoScreenBlend.MULTIPLY`."""

    BLEND_NONE = RETRO_VIDEO_VIEWS_STATUS_BLEND_NONE
    """Like :attr:`BLEND_ALPHA`, for :attr:`.VideoScreenBlend.NONE`."""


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

    SCREENS = RETRO_VIDEO_VIEWS_FLAG_SCREENS
    """
    The map describes its screens.

    Without this flag, the frontend doesn't read
    :attr:`~.retro_video_views.num_screens`,
    :attr:`~.retro_video_views.screens`,
    or :attr:`~.retro_video_views.screens_left_out`.
    The struct of a core built with an older ``libretro.h`` ends before them.
    """


class VideoScreenShow(IntEnum):
    """
    Where the frontend shows a :class:`retro_video_screen`, unless the user chooses otherwise.

    Corresponds to the ``RETRO_VIDEO_SCREEN_SHOW_*`` constants in ``libretro.h``.
    """

    SHOWN = RETRO_VIDEO_SCREEN_SHOW_SHOWN
    """In the layout, with a place of its own."""

    HIDDEN = RETRO_VIDEO_SCREEN_SHOW_HIDDEN
    """Nowhere."""

    OVER = RETRO_VIDEO_SCREEN_SHOW_OVER
    """
    Over the screen :attr:`~.retro_video_screen.base`, at :attr:`~.retro_video_screen.anchor`.

    It is only drawn while that screen is.
    An output that can't draw one screen over another hides it.
    """

    LAYER = RETRO_VIDEO_SCREEN_SHOW_LAYER
    """
    In the stack of layers on the screen :attr:`~.retro_video_screen.base`.

    A core only sends layers while the frontend sets
    a ``BLEND_*`` flag of :class:`VideoViewsStatus`.
    """


class VideoScreenState(IntEnum):
    """
    Whether a :class:`retro_video_screen` is in use right now.

    Corresponds to the ``RETRO_VIDEO_SCREEN_STATE_*`` constants in ``libretro.h``.
    The user can't override it.
    """

    ACTIVE = RETRO_VIDEO_SCREEN_STATE_ACTIVE
    """The screen is on."""

    BLANK = RETRO_VIDEO_SCREEN_STATE_BLANK
    """The screen is off: it keeps its place, but is drawn black."""

    ABSENT = RETRO_VIDEO_SCREEN_STATE_ABSENT
    """
    The screen isn't there, so the layout has no place for it.

    It still counts as a screen, so that the others keep their numbers.
    """


class VideoScreenAnchor(IntEnum):
    """
    Where a :class:`retro_video_screen` sits on the one it is drawn :attr:`~.VideoScreenShow.OVER`.

    Corresponds to the ``RETRO_VIDEO_SCREEN_ANCHOR_*`` constants in ``libretro.h``.
    """

    DEFAULT = RETRO_VIDEO_SCREEN_ANCHOR_DEFAULT
    """Wherever the frontend likes."""

    TOP_LEFT = RETRO_VIDEO_SCREEN_ANCHOR_TOP_LEFT
    """The top left corner."""

    TOP = RETRO_VIDEO_SCREEN_ANCHOR_TOP
    """The middle of the top edge."""

    TOP_RIGHT = RETRO_VIDEO_SCREEN_ANCHOR_TOP_RIGHT
    """The top right corner."""

    LEFT = RETRO_VIDEO_SCREEN_ANCHOR_LEFT
    """The middle of the left edge."""

    RIGHT = RETRO_VIDEO_SCREEN_ANCHOR_RIGHT
    """The middle of the right edge."""

    BOTTOM_LEFT = RETRO_VIDEO_SCREEN_ANCHOR_BOTTOM_LEFT
    """The bottom left corner."""

    BOTTOM = RETRO_VIDEO_SCREEN_ANCHOR_BOTTOM
    """The middle of the bottom edge."""

    BOTTOM_RIGHT = RETRO_VIDEO_SCREEN_ANCHOR_BOTTOM_RIGHT
    """The bottom right corner."""


class VideoScreenFlags(IntFlag):
    """
    Options of a :class:`retro_video_screen`.

    Corresponds to the ``RETRO_VIDEO_SCREEN_FLAG_*`` constants in ``libretro.h``.
    """

    NO_INPUT = RETRO_VIDEO_SCREEN_FLAG_NO_INPUT
    """Pointer, touch, and light gun input passes through the screen."""

    EMPHASIS = RETRO_VIDEO_SCREEN_FLAG_EMPHASIS
    """
    The screen should get the large place in a layout that has one.

    If several screens have this flag, the lowest-numbered one gets it.
    """

    PRIVATE = RETRO_VIDEO_SCREEN_FLAG_PRIVATE
    """
    In netplay, the screen is only shown where one of its owners plays locally.

    :attr:`~.retro_video_screen.owners` must not be 0.
    """

    SHARP = RETRO_VIDEO_SCREEN_FLAG_SHARP
    """The screen uses nearest-neighbor filtering by default."""

    INTEGER = RETRO_VIDEO_SCREEN_FLAG_INTEGER
    """The screen scales by whole numbers by default."""

    GROUP_VERTICAL = RETRO_VIDEO_SCREEN_FLAG_GROUP_VERTICAL
    """
    The screen's :attr:`~.retro_video_screen.group` stacks from top to bottom.

    Set on the lowest-numbered screen of the group.
    """

    UPRIGHT = RETRO_VIDEO_SCREEN_FLAG_UPRIGHT
    """
    :attr:`.EnvironmentCall.SET_ROTATION` doesn't turn the screen.

    A frontend that can't do this leaves the screen out while the core's rotation isn't 0.
    """

    LAYER_OFF = RETRO_VIDEO_SCREEN_FLAG_LAYER_OFF
    """The layer is off until the user turns it on. Ignored on other screens."""

    NO_SHADER = RETRO_VIDEO_SCREEN_FLAG_NO_SHADER
    """The screen is drawn without the game's shader until the user picks one for the screen."""


class VideoScreenBlend(IntEnum):
    """
    How a layer combines with the layers below it.

    Corresponds to the ``RETRO_VIDEO_SCREEN_BLEND_*`` constants in ``libretro.h``.

    In the formulas, ``s`` is the layer's color, ``d`` is the color below it,
    and ``a`` is the pixel's alpha times the layer's :attr:`~.retro_video_screen.opacity`.
    All of them go from 0 to 1.

    The ``BLEND_*`` flags of :class:`VideoViewsStatus` say which of these the frontend draws.
    It leaves out layers that use any other.
    """

    ALPHA = RETRO_VIDEO_SCREEN_BLEND_ALPHA
    """``s * a + d * (1 - a)``"""

    ADD = RETRO_VIDEO_SCREEN_BLEND_ADD
    """``min(1, d + s * a)``"""

    MULTIPLY = RETRO_VIDEO_SCREEN_BLEND_MULTIPLY
    """``d * (1 - a + s * a)``"""

    NONE = RETRO_VIDEO_SCREEN_BLEND_NONE
    """``s``, whatever the alpha and opacity."""


class VideoScreenFormat(IntEnum):
    """
    Pixel formats for a :class:`retro_video_screen_image` that :class:`.PixelFormat` doesn't have.

    Corresponds to the ``RETRO_VIDEO_SCREEN_FORMAT_*`` constants in ``libretro.h``.
    """

    ARGB8888 = RETRO_VIDEO_SCREEN_FORMAT_ARGB8888
    """
    Like :attr:`.PixelFormat.XRGB8888`, with alpha in the top 8 bits.

    The alpha is straight, not premultiplied.
    Only the image of a :attr:`~.VideoScreenShow.LAYER` may use this.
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
    Display aspect ratio of the view,
    before :attr:`.EnvironmentCall.SET_ROTATION` turns it.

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
class retro_video_screen_image(Structure, NullPointerToNoneMixin):
    """
    The pixels of a screen that isn't in the frame.

    Corresponds to :c:type:`retro_video_screen_image` in ``libretro.h``.

    The first row is the top of the screen as the player sees it.
    Colors are SDR sRGB, even beside an HDR frame.
    """

    data: c_void_ptr | None
    """
    The pixels, either the core's own or in a lent :class:`retro_video_screen_buffer`.

    The frontend keeps the last image and only reads this when :attr:`serial` changes,
    so until then it may be stale or :obj:`None`.
    """

    width: int
    """Width of the image in pixels. Not 0."""

    height: int
    """Height of the image in pixels. Not 0."""

    pitch: int
    """Length of one row in :attr:`data`, in bytes."""

    format: PixelFormat | VideoScreenFormat
    """
    Format of the pixels.

    This is :attr:`.PixelFormat.XRGB8888`, :attr:`.PixelFormat.RGB565`,
    or (for a :attr:`~.VideoScreenShow.LAYER`) :attr:`.VideoScreenFormat.ARGB8888`.
    """

    aspect_ratio: float
    """Display aspect ratio of the image, like :attr:`.retro_video_view.aspect_ratio`."""

    serial: int
    """
    A number that the core changes whenever the pixels, size, or format do, and only then.

    It isn't part of the core's savestates.
    """

    _fields_ = (
        ("data", c_void_ptr),
        ("width", c_uint),
        ("height", c_uint),
        ("pitch", c_size_t),
        ("format", c_uint),
        ("aspect_ratio", c_float),
        ("serial", c_uint),
    )

    def __deepcopy__(self, _):
        """
        Return a copy of this struct that points to the same pixels.

        The pixels aren't copied because :attr:`data` may be stale.
        Intended for use with :func:`copy.deepcopy`.
        """
        return retro_video_screen_image(
            self.data,
            self.width,
            self.height,
            self.pitch,
            self.format,
            self.aspect_ratio,
            self.serial,
        )


@dataclass(init=False, slots=True)
class retro_video_screen(Structure, NullPointerToNoneMixin):
    """
    One screen of a :class:`retro_video_views`.

    Corresponds to :c:type:`retro_video_screen` in ``libretro.h``.

    A screen's number is its index in :attr:`.retro_video_views.screens`.
    It means the same screen for as long as content is loaded,
    as frontends remember the user's choices by number.

    Fields that are left at 0 keep the frontend's usual behavior.
    """

    name: bytes | None
    """Name of the screen in UTF-8, or :obj:`None` to let the frontend name it."""

    flags: VideoScreenFlags
    """Options of the screen."""

    state: VideoScreenState
    """Whether the screen is in use right now."""

    show: VideoScreenShow
    """Where the screen is shown by default."""

    base: int
    """
    Number of the screen that :attr:`size` is relative to.

    It is also the screen that this one is drawn :attr:`~.VideoScreenShow.OVER`,
    or that this :attr:`~.VideoScreenShow.LAYER` is stacked on.
    """

    size: float
    """Height of the screen as a fraction of :attr:`base`'s, or 0 for the default."""

    anchor: VideoScreenAnchor
    """Where a screen that is drawn :attr:`~.VideoScreenShow.OVER` another one sits."""

    opacity: float
    """
    Opacity of a screen that is drawn over another one, or of a layer, from 0 to 1.

    0 means the frontend's default for the former, and full opacity for the latter.
    """

    order: int
    """
    The screen's place in the layout, from 1.

    If this is 0 on every screen, they are placed by number.
    """

    owners: int
    """
    The input ports that the screen belongs to, as a bit mask, or 0 for none.

    For example, the screen of a VMU belongs to the port of its controller.
    """

    swap_with: int
    """Number of the screen that this one forms a swappable pair with, plus 1, or 0 for none."""

    group: int
    """Which group of screens this one forms a panorama with, from 1, or 0 for none."""

    image: TypedPointer[retro_video_screen_image] | None
    """The screen's pixels, or :obj:`None` if they are in the frame."""

    blend: VideoScreenBlend
    """How a layer combines with the layers below it."""

    z: int
    """A layer's place in its stack. The lowest is drawn first."""

    x: float
    """Left edge of a layer, as a fraction of :attr:`base`'s width."""

    y: float
    """Top edge of a layer, as a fraction of :attr:`base`'s height."""

    width: float
    """
    Width of a layer, as a fraction of :attr:`base`'s.

    If this and :attr:`height` are 0, the layer covers all of :attr:`base`.

    If just one of them is 0, it follows from the aspect ratio of the layer's :attr:`image`,
    and :attr:`x` (or :attr:`y` for the height) is the layer's center instead of its edge.
    """

    height: float
    """Height of a layer, like :attr:`width`."""

    _fields_ = (
        ("name", c_char_p),
        ("flags", c_uint),
        ("state", c_uint),
        ("show", c_uint),
        ("base", c_uint),
        ("size", c_float),
        ("anchor", c_uint),
        ("opacity", c_float),
        ("order", c_uint),
        ("owners", c_uint),
        ("swap_with", c_uint),
        ("group", c_uint),
        ("image", POINTER(retro_video_screen_image)),
        ("blend", c_uint),
        ("z", c_uint),
        ("x", c_float),
        ("y", c_float),
        ("width", c_float),
        ("height", c_float),
    )

    def __deepcopy__(self, memodict: MemoDict = None):
        """
        Return a copy of this screen, including its name and image but not the image's pixels.

        Intended for use with :func:`copy.deepcopy`.
        """
        return retro_video_screen(
            self.name,
            self.flags,
            self.state,
            self.show,
            self.base,
            self.size,
            self.anchor,
            self.opacity,
            self.order,
            self.owners,
            self.swap_with,
            self.group,
            deepcopy_array(self.image, 1, memodict),
            self.blend,
            self.z,
            self.x,
            self.y,
            self.width,
            self.height,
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

    With the :attr:`~.VideoViewsFlags.SCREENS` flag, the map also describes each screen.
    In that case a screen with its own image has no views, and an absent one may have none.

    If the frontend can't show a screen, it accepts the map but leaves that screen out.
    If it refuses the map, the previous one stays in effect.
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

    num_screens: int
    """
    The number of screens, up to :data:`RETRO_VIDEO_SCREENS_MAX`.

    If this is 0, the map doesn't describe its screens.
    Only used with the :attr:`~.VideoViewsFlags.SCREENS` flag.
    """

    screens: TypedPointer[retro_video_screen] | None
    """
    The screens, or :obj:`None` if :attr:`num_screens` is 0.

    Only used with the :attr:`~.VideoViewsFlags.SCREENS` flag.
    """

    screens_left_out: TypedPointer[c_uint] | None
    """
    Output: if this isn't :obj:`None`, a frontend that accepts the map
    sets it to a bit mask of the screens that it left out.

    Only used with the :attr:`~.VideoViewsFlags.SCREENS` flag.
    """

    _fields_ = (
        ("views", POINTER(retro_video_view)),
        ("num_views", c_uint),
        ("flags", c_uint),
        ("reference_space", retro_vr_reference_space),
        ("recommended_view_width", c_uint),
        ("recommended_view_height", c_uint),
        ("num_screens", c_uint),
        ("screens", POINTER(retro_video_screen)),
        ("screens_left_out", POINTER(c_uint)),
    )

    def __init__(
        self,
        views: TypedPointer[retro_video_view]
        | TypedArray[retro_video_view]
        | Array[retro_video_view]
        | Sequence[retro_video_view]
        | None = None,
        num_views: c_uint | SupportsIndex | None = None,
        flags: c_uint | SupportsIndex = 0,
        reference_space: VrReferenceSpace = VrReferenceSpace.LOCAL,
        recommended_view_width: c_uint | SupportsIndex = 0,
        recommended_view_height: c_uint | SupportsIndex = 0,
        num_screens: c_uint | SupportsIndex | None = None,
        screens: TypedPointer[retro_video_screen]
        | TypedArray[retro_video_screen]
        | Array[retro_video_screen]
        | Sequence[retro_video_screen]
        | None = None,
        screens_left_out: TypedPointer[c_uint] | Array[c_uint] | None = None,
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
        :param num_screens: The number of screens, inferred from ``screens`` like ``num_views``.
        :param screens: The screens,
            as a pointer, an array, or a sequence of :class:`retro_video_screen`.
        :param screens_left_out: Where the frontend says which screens it left out.
        """
        if isinstance(views, Sequence) and not isinstance(views, Array):
            items = list(views)
            views = (retro_video_view * len(items))(*items)
        if num_views is None:
            num_views = len(views) if isinstance(views, Array) else 0

        if isinstance(screens, Sequence) and not isinstance(screens, Array):
            items = list(screens)
            screens = (retro_video_screen * len(items))(*items)
        if num_screens is None:
            num_screens = len(screens) if isinstance(screens, Array) else 0

        super(retro_video_views, self).__init__(
            views,
            num_views,
            flags,
            reference_space,
            recommended_view_width,
            recommended_view_height,
            num_screens,
            screens,
            screens_left_out,
        )

    def __deepcopy__(self, memodict: MemoDict = None):
        """
        Return a deep copy of this map, including its views and screens
        but not the pixels of their images.

        Without the :attr:`~.VideoViewsFlags.SCREENS` flag, the copy describes no screens.
        Intended for use with :func:`copy.deepcopy`.
        """
        num_screens, screens, screens_left_out = 0, None, None
        if self.flags & VideoViewsFlags.SCREENS:
            # An older core's struct ends before these, so don't read them unasked.
            num_screens = self.num_screens
            screens = deepcopy_array(self.screens, num_screens, memodict)
            screens_left_out = deepcopy_array(self.screens_left_out, 1, memodict)

        return retro_video_views(
            deepcopy_array(self.views, self.num_views, memodict),
            self.num_views,
            self.flags,
            self.reference_space,
            self.recommended_view_width,
            self.recommended_view_height,
            num_screens,
            screens,
            screens_left_out,
        )


@dataclass(init=False, slots=True)
class retro_video_screen_buffer(Structure, NullPointerToNoneMixin):
    """
    The argument of :attr:`.EnvironmentCall.GET_VIDEO_SCREEN_BUFFER`:
    a buffer that the frontend lends for a screen's pixels.

    Corresponds to :c:type:`retro_video_screen_buffer` in ``libretro.h``.

    The core writes the whole image to the buffer,
    then puts :attr:`data` and :attr:`pitch` in the screen's :class:`retro_video_screen_image`,
    which saves the frontend a copy.

    The core may use the buffer until the frontend accepts it in a map,
    the core asks for another one for the same screen, or content is unloaded.
    """

    screen: int
    """Number of the screen that the buffer is for."""

    width: int
    """Width of the image in pixels."""

    height: int
    """Height of the image in pixels."""

    format: PixelFormat | VideoScreenFormat
    """Format of the pixels, like :attr:`.retro_video_screen_image.format`."""

    data: c_void_ptr | None
    """Output: the buffer. Its contents are undefined."""

    pitch: int
    """Output: the length of one row in :attr:`data`, in bytes."""

    _fields_ = (
        ("screen", c_uint),
        ("width", c_uint),
        ("height", c_uint),
        ("format", c_uint),
        ("data", c_void_ptr),
        ("pitch", c_size_t),
    )

    def __deepcopy__(self, _):
        """
        Return a copy of this struct that points to the same buffer.

        Intended for use with :func:`copy.deepcopy`.
        """
        return retro_video_screen_buffer(
            self.screen,
            self.width,
            self.height,
            self.format,
            self.data,
            self.pitch,
        )


__all__ = [
    "RETRO_VIDEO_VIEWS_MAX",
    "RETRO_VIDEO_SCREENS_MAX",
    "VideoViewsStatus",
    "VideoViewEye",
    "VideoViewsFlags",
    "VideoScreenShow",
    "VideoScreenState",
    "VideoScreenAnchor",
    "VideoScreenFlags",
    "VideoScreenBlend",
    "VideoScreenFormat",
    "retro_video_view",
    "retro_video_screen_image",
    "retro_video_screen",
    "retro_video_views",
    "retro_video_screen_buffer",
]
