"""
Types for handing frames to the frontend's temporal upscaler.

.. seealso::

    :class:`.UpscalerVideoDriver`
        The protocol for video drivers with an upscaler.
        None of libretro.py's have one yet.
"""

from ctypes import Structure, c_bool, c_float, c_uint, c_uint64
from dataclasses import dataclass
from enum import IntFlag

from libretro.api._utils import NullPointerToNoneMixin
from libretro.ctypes import TypedFunctionPointer, TypedPointer, c_void_ptr

RETRO_HW_RENDER_UPSCALER_INTERFACE_VERSION = 1
"""The newest version of :class:`retro_hw_render_upscaler_interface`."""

RETRO_HW_UPSCALER_MV_JITTERED = 1 << 0
RETRO_HW_UPSCALER_DEPTH_INVERTED = 1 << 1
RETRO_HW_UPSCALER_HDR = 1 << 2
RETRO_HW_UPSCALER_RESET = 1 << 3
RETRO_HW_UPSCALER_MV_OUTPUT_RES = 1 << 4


class HardwareUpscalerFlags(IntFlag):
    """
    Properties of the images in a :class:`retro_hw_upscaler_inputs`.

    Corresponds to the ``RETRO_HW_UPSCALER_*`` constants in ``libretro.h``.
    """

    MV_JITTERED = RETRO_HW_UPSCALER_MV_JITTERED
    """
    The motion vectors include this frame's jitter,
    which the upscaler removes with ``jitter_x`` and ``jitter_y``.
    Without this flag they are the unjittered motion.
    """

    DEPTH_INVERTED = RETRO_HW_UPSCALER_DEPTH_INVERTED
    """Depth runs from 1 at the near plane to 0 at the far plane."""

    HDR = RETRO_HW_UPSCALER_HDR
    """The color image is linear light and unbounded, not display-encoded SDR."""

    RESET = RETRO_HW_UPSCALER_RESET
    """
    Nothing from previous frames applies to this one (a cut, a reset, a state load),
    so the upscaler starts its history over.
    """

    MV_OUTPUT_RES = RETRO_HW_UPSCALER_MV_OUTPUT_RES
    """The motion vectors are at the output size rather than the render size."""


@dataclass(init=False, slots=True)
class retro_hw_upscaler_image(Structure):
    """
    An image of the hardware context's graphics API.

    Corresponds to :c:type:`retro_hw_upscaler_image` in ``libretro.h``.

    It is named the way the color image is in the context's own render interface.
    A Vulkan image must be created with ``VK_IMAGE_USAGE_SAMPLED_BIT``.
    """

    image: int
    """The ``VkImage`` or ``ID3D12Resource *``; 0 is no image."""

    view: int
    """A ``VkImageView`` over the image (one mip, one layer), or 0 for Direct3D 12."""

    format: int
    """The ``VkFormat`` or ``DXGI_FORMAT``."""

    state: int
    """
    The state the image is in when the frontend reads it:
    a ``VkImageLayout``
    (``VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL`` or ``VK_IMAGE_LAYOUT_GENERAL``)
    or ``D3D12_RESOURCE_STATES``.
    """

    width: int
    """Width of the image, in pixels."""

    height: int
    """Height of the image, in pixels."""

    _fields_ = (
        ("image", c_uint64),
        ("view", c_uint64),
        ("format", c_uint),
        ("state", c_uint),
        ("width", c_uint),
        ("height", c_uint),
    )

    def __deepcopy__(self, _):
        """
        Return a copy of this struct with the same handles.

        Intended for use with :func:`copy.deepcopy`.
        """
        return retro_hw_upscaler_image(
            self.image, self.view, self.format, self.state, self.width, self.height
        )


@dataclass(init=False, slots=True)
class retro_hw_upscaler_inputs(Structure):
    """
    The depth, motion vectors, and jitter that go with one color image.

    Corresponds to :c:type:`retro_hw_upscaler_inputs` in ``libretro.h``.

    Pixel coordinates have ``(0, 0)`` at the top left and ``+y`` down,
    in texels of the render size (the color image's),
    for motion vectors and jitter alike.
    """

    flags: HardwareUpscalerFlags
    """Properties of the images."""

    motion_vectors: retro_hw_upscaler_image
    """
    Required.
    Two-channel float (RG16F or RG32F):
    for every pixel, how far the surface seen there moved since the previous frame,
    in pixels after :attr:`mv_scale_x` and :attr:`mv_scale_y`.
    """

    depth: retro_hw_upscaler_image
    """Required. Any one-channel or depth(-stencil) format."""

    exposure: retro_hw_upscaler_image
    """
    Optional 1x1 single float of the frame's exposure.

    Without one, the upscaler measures it.
    """

    transparency_mask: retro_hw_upscaler_image
    """
    Optional one-channel mask,
    1 where the color is translucent or has no depth or motion of its own
    (particles, overlays).
    """

    jitter_x: float
    """
    Horizontal sub-pixel offset the projection was shifted by this frame,
    in render pixels, from -0.5 to 0.5.

    A Halton (2, 3) sequence works well.
    """

    jitter_y: float
    """Vertical jitter, like :attr:`jitter_x`. Both are 0 for a frame without jitter."""

    mv_scale_x: float
    """
    Multiplied into the stored horizontal motion.

    1 when it is in pixels already, 0 reads as 1, and a negative value flips the axis.
    """

    mv_scale_y: float
    """Like :attr:`mv_scale_x`, for the vertical axis."""

    pre_exposure: float
    """Exposure applied to the color before it was stored; 0 reads as 1."""

    exposure_scale: float
    """Scale on the exposure used; 0 reads as 1."""

    frame_time_ms: float
    """This frame's duration in milliseconds, or 0 if unknown."""

    _fields_ = (
        ("flags", c_uint),
        ("motion_vectors", retro_hw_upscaler_image),
        ("depth", retro_hw_upscaler_image),
        ("exposure", retro_hw_upscaler_image),
        ("transparency_mask", retro_hw_upscaler_image),
        ("jitter_x", c_float),
        ("jitter_y", c_float),
        ("mv_scale_x", c_float),
        ("mv_scale_y", c_float),
        ("pre_exposure", c_float),
        ("exposure_scale", c_float),
        ("frame_time_ms", c_float),
    )

    def __deepcopy__(self, _):
        """
        Return a copy of this struct, including its image descriptions.

        Intended for use with :func:`copy.deepcopy`.
        """
        return retro_hw_upscaler_inputs(
            self.flags,
            self.motion_vectors,
            self.depth,
            self.exposure,
            self.transparency_mask,
            self.jitter_x,
            self.jitter_y,
            self.mv_scale_x,
            self.mv_scale_y,
            self.pre_exposure,
            self.exposure_scale,
            self.frame_time_ms,
        )


@dataclass(init=False, slots=True)
class retro_hw_upscaler_request(Structure):
    """
    What the upscaler wants, read before rendering a frame.

    Corresponds to :c:type:`retro_hw_upscaler_request` in ``libretro.h``.
    """

    output_width: int
    """Width the upscaler produces: the content's width on screen."""

    output_height: int
    """Height the upscaler produces: the content's height on screen."""

    render_width: int
    """
    Width the upscaler wants to be fed, the best for its mode.

    Render and hand over frames of this size.
    A frame of another size within the minimum and maximum is scaled from what it is;
    outside them it is shown without upscaling.
    """

    render_height: int
    """Height the upscaler wants to be fed, like :attr:`render_width`."""

    min_render_width: int
    """Smallest width the upscaler accepts."""

    min_render_height: int
    """Smallest height the upscaler accepts."""

    max_render_width: int
    """Largest width the upscaler accepts."""

    max_render_height: int
    """Largest height the upscaler accepts."""

    flags: int
    """Reserved; 0."""

    mip_bias: float
    """
    Texture LOD bias to render with so that textures keep their detail at the output size:
    ``log2(render / output) - 1``.
    """

    _fields_ = (
        ("output_width", c_uint),
        ("output_height", c_uint),
        ("render_width", c_uint),
        ("render_height", c_uint),
        ("min_render_width", c_uint),
        ("min_render_height", c_uint),
        ("max_render_width", c_uint),
        ("max_render_height", c_uint),
        ("flags", c_uint),
        ("mip_bias", c_float),
    )

    def __deepcopy__(self, _):
        """
        Return a copy of this struct.

        Intended for use with :func:`copy.deepcopy`.
        """
        return retro_hw_upscaler_request(
            self.output_width,
            self.output_height,
            self.render_width,
            self.render_height,
            self.min_render_width,
            self.min_render_height,
            self.max_render_width,
            self.max_render_height,
            self.flags,
            self.mip_bias,
        )


retro_hw_upscaler_get_request_t = TypedFunctionPointer[
    c_bool, [c_void_ptr, TypedPointer[retro_hw_upscaler_request]]
]
"""
Ask whether the upscaler will take the next frame, and what it wants.

Registered by the :term:`frontend` and called by the :term:`core`.
``libretro.h`` declares this function pointer inline;
the name is libretro.py's.

Call it every frame before rendering:
the answer changes when the user turns the upscaler on or off,
resizes the window, or picks another mode.
While it answers :obj:`True`,
the core renders at the requested size with sub-pixel jitter
and without temporal or post-process anti-aliasing of its own.

:param handle: The interface's :attr:`~.retro_hw_render_upscaler_interface.handle`.
:param request: Filled in when an upscaler is active, and untouched otherwise.
:return: :obj:`True` if an upscaler is active.
"""

retro_hw_upscaler_set_inputs_t = TypedFunctionPointer[
    None, [c_void_ptr, TypedPointer[retro_hw_upscaler_inputs]]
]
"""
Hand over this frame's depth, motion vectors, and jitter.

Registered by the :term:`frontend` and called by the :term:`core`,
before it hands over the color image and calls :c:type:`retro_video_refresh_t`.
``libretro.h`` declares this function pointer inline;
the name is libretro.py's.

``inputs`` must stay valid until the refresh call returns,
and its images as long as the color image of the same frame, under the same sync index rules.
They are complete when the color image is.
A frame without a call, or with :obj:`None`, is shown without upscaling.

:param handle: The interface's :attr:`~.retro_hw_render_upscaler_interface.handle`.
:param inputs: This frame's inputs, or :obj:`None` for none.
"""


@dataclass(init=False, slots=True)
class retro_hw_render_upscaler_interface(Structure, NullPointerToNoneMixin):
    """
    The frontend's temporal upscaler, for a hardware-rendered core.

    Corresponds to :c:type:`retro_hw_render_upscaler_interface` in ``libretro.h``.

    The core presents its color image as usual
    and hands over depth, motion vectors, and jitter with :attr:`set_inputs`.
    The contract serves NVIDIA DLSS Super Resolution, FSR, and XeSS.

    Ask for the interface first in :c:func:`retro_load_game`,
    beside :attr:`.EnvironmentCall.SET_HW_RENDER`:
    that call returns :obj:`False` and tells the frontend to make the context for the upscaler.
    Then ask once after ``context_reset``;
    the interface is valid until ``context_destroy``.

    Views (:attr:`.EnvironmentCall.SET_VIDEO_VIEWS`)
    stay in the coordinates of the frame the core hands over, at its render size.
    The frontend scales them to the upscaler's output.
    Image screens (:class:`.retro_video_screen_image`) skip the upscaler.

    .. seealso:: :attr:`.EnvironmentCall.GET_HW_RENDER_UPSCALER_INTERFACE`
    """

    interface_version: int
    """:data:`RETRO_HW_RENDER_UPSCALER_INTERFACE_VERSION`."""

    handle: c_void_ptr | None
    """Opaque value passed to every function here."""

    get_request: retro_hw_upscaler_get_request_t | None
    """Asks what the upscaler wants for the next frame."""

    set_inputs: retro_hw_upscaler_set_inputs_t | None
    """Hands over this frame's depth, motion vectors, and jitter."""

    _fields_ = (
        ("interface_version", c_uint),
        ("handle", c_void_ptr),
        ("get_request", retro_hw_upscaler_get_request_t),
        ("set_inputs", retro_hw_upscaler_set_inputs_t),
    )

    def __deepcopy__(self, _):
        """
        Return a shallow copy.

        >>> import copy
        >>> from libretro.api import retro_hw_render_upscaler_interface
        >>> copy.deepcopy(retro_hw_render_upscaler_interface(1)).set_inputs is None
        True
        """
        return retro_hw_render_upscaler_interface(
            self.interface_version,
            self.handle,
            self.get_request,
            self.set_inputs,
        )


__all__ = [
    "RETRO_HW_RENDER_UPSCALER_INTERFACE_VERSION",
    "HardwareUpscalerFlags",
    "retro_hw_upscaler_image",
    "retro_hw_upscaler_inputs",
    "retro_hw_upscaler_request",
    "retro_hw_upscaler_get_request_t",
    "retro_hw_upscaler_set_inputs_t",
    "retro_hw_render_upscaler_interface",
]
