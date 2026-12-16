"""
Interface and types for providing video input to a :class:`.Core`.

.. seealso::

    :class:`.CameraDriver`
        The protocol that uses these types to implement camera support in libretro.py.

    :mod:`libretro.drivers.camera`
        libretro.py's included :class:`.CameraDriver` implementations.
"""

from ctypes import (
    POINTER,
    Structure,
    c_bool,
    c_float,
    c_int,
    c_size_t,
    c_uint,
    c_uint8,
    c_uint32,
    c_uint64,
    cast,
)
from dataclasses import dataclass
from enum import IntEnum, IntFlag

from libretro.api._utils import (
    NullPointerToNoneMixin,
    address,
    deepcopy_buffer,
    deepcopy_plane,
)
from libretro.ctypes import CIntArg, TypedArray, TypedFunctionPointer, TypedPointer

retro_camera_buffer = c_int
RETRO_CAMERA_BUFFER_OPENGL_TEXTURE = 0
RETRO_CAMERA_BUFFER_RAW_FRAMEBUFFER = RETRO_CAMERA_BUFFER_OPENGL_TEXTURE + 1
RETRO_CAMERA_BUFFER_PLANAR = RETRO_CAMERA_BUFFER_RAW_FRAMEBUFFER + 1
RETRO_CAMERA_BUFFER_DUMMY = 0x7FFFFFFF

RETRO_CAMERA_PLANAR_FULL_RANGE = 1 << 0
RETRO_CAMERA_PLANAR_BT709 = 1 << 1


retro_camera_start_t = TypedFunctionPointer[c_bool, []]
"""
Start the camera.

Called by the :term:`core` to begin receiving camera frames from the frontend.
Cameras are disabled by default and must be explicitly started.

:return: :obj:`True` if the camera was successfully started,
    :obj:`False` if no camera is available
    or the frontend lacks permission to access it.

Corresponds to :c:type:`retro_camera_start_t` in ``libretro.h``.
"""

retro_camera_stop_t = TypedFunctionPointer[None, []]
"""
Stop the running camera.

Called by the :term:`core` to halt the delivery of camera frames.

Corresponds to :c:type:`retro_camera_stop_t` in ``libretro.h``.
"""

retro_camera_lifetime_status_t = TypedFunctionPointer[None, []]
"""
Notify the core that the camera driver has been initialized or deinitialized.

Registered by the :term:`core` and called by the :term:`frontend`
right after the camera driver is initialized,
or right before it is deinitialized.

Corresponds to :c:type:`retro_camera_lifetime_status_t` in ``libretro.h``.
"""

retro_camera_frame_raw_framebuffer_t = TypedFunctionPointer[
    None, [TypedPointer[c_uint32], CIntArg[c_uint], CIntArg[c_uint], CIntArg[c_size_t]]
]
"""
Deliver a new camera frame as a raw pixel buffer.

Registered by the :term:`core` and called by the :term:`frontend`
when a new camera frame is available in system memory,
with the top-left corner of the image as the first pixel.

:param buffer: Pointer to the camera's most recent video frame,
    with one ``XRGB8888`` pixel per ``uint32_t``.
:param width: Width of the frame, in pixels.
:param height: Height of the frame, in pixels.
:param pitch: Length of one row in ``buffer``, in bytes.

.. warning::
    ``buffer`` may be invalidated when this function returns,
    so the core should make its own copy if it needs to retain the data.

Corresponds to :c:type:`retro_camera_frame_raw_framebuffer_t` in ``libretro.h``.
"""

retro_camera_frame_opengl_texture_t = TypedFunctionPointer[
    None, [CIntArg[c_uint], CIntArg[c_uint], TypedPointer[c_float]]
]
"""
Deliver a new camera frame as an OpenGL texture.

Registered by the :term:`core` and called by the :term:`frontend`
when a new camera frame is available as a frontend-owned OpenGL texture.

:param texture_id: ID of the OpenGL texture that holds the frame.
    Owned by the frontend; the core must not modify it.
:param texture_target: OpenGL texture target type
    (e.g. ``GL_TEXTURE_2D`` or ``GL_TEXTURE_RECTANGLE``).
:param affine: Pointer to a 3x3 column-major affine matrix
    that maps pixel coordinates to texture coordinates.

.. warning::
    ``texture_id`` and ``affine`` may be invalidated when this function returns,
    so the core should make its own copy if it needs to retain them.

Corresponds to :c:type:`retro_camera_frame_opengl_texture_t` in ``libretro.h``.
"""


class CameraCapabilities(IntEnum):
    """
    Denotes camera features requested by the :class:`.Core`
    and/or supported by the :class:`.CameraDriver`.

    Corresponds to :c:type:`retro_camera_buffer`.
    """

    OPENGL_TEXTURE = RETRO_CAMERA_BUFFER_OPENGL_TEXTURE
    RAW_FRAMEBUFFER = RETRO_CAMERA_BUFFER_RAW_FRAMEBUFFER
    PLANAR = RETRO_CAMERA_BUFFER_PLANAR
    """
    Frames arrive as the capture device's own planar 4:2:0 YCbCr, without conversion.

    A core that can sample or convert YCbCr should prefer this over :attr:`RAW_FRAMEBUFFER`,
    which costs the frontend a conversion pass per frame.
    """

    def flag(self) -> int:
        """
        Return this capability as a bitmask flag.

        Equivalent to ``1 << self.value``.

        >>> from libretro.api import CameraCapabilities
        >>> CameraCapabilities.OPENGL_TEXTURE.flag()
        1
        """
        return 1 << self.value


class CameraCapabilityFlags(IntFlag):
    """
    Bitmask of supported camera driver features.

    >>> from libretro.api import CameraCapabilityFlags
    >>> CameraCapabilityFlags.OPENGL_TEXTURE | CameraCapabilityFlags.RAW_FRAMEBUFFER
    <CameraCapabilityFlags.OPENGL_TEXTURE|RAW_FRAMEBUFFER: 3>
    """

    OPENGL_TEXTURE = 1 << CameraCapabilities.OPENGL_TEXTURE
    RAW_FRAMEBUFFER = 1 << CameraCapabilities.RAW_FRAMEBUFFER
    PLANAR = 1 << CameraCapabilities.PLANAR
    """Frames delivered as planar YCbCr. See :attr:`.CameraCapabilities.PLANAR`."""


class CameraPlanarFlags(IntFlag):
    """
    How to read the samples of a :class:`retro_camera_planar_frame`.

    Corresponds to the ``RETRO_CAMERA_PLANAR_*`` constants in ``libretro.h``.
    """

    FULL_RANGE = RETRO_CAMERA_PLANAR_FULL_RANGE
    """The luma plane is full range (0 to 255) rather than limited (16 to 235)."""

    BT709 = RETRO_CAMERA_PLANAR_BT709
    """Convert with the BT.709 matrix rather than BT.601."""


@dataclass(init=False, slots=True)
class retro_camera_planar_frame(Structure):
    """
    One 8-bit 4:2:0 YCbCr camera frame, as planes.

    Corresponds to :c:type:`retro_camera_planar_frame` in ``libretro.h``.

    It covers NV12, NV21, and I420 without a format tag:
    the chroma planes have their own base pointers and a common sample step.
    NV12 has ``planes[2] == planes[1] + 1`` with a :attr:`chroma_step` of 2,
    NV21 is the other way round,
    and I420 has two separate planes with a :attr:`chroma_step` of 1.
    """

    planes: TypedArray[TypedPointer[c_uint8]]
    """
    The Y, Cb, and Cr planes, owned by the frontend and read-only.

    Valid only during the callback;
    :func:`copy.deepcopy` copies them.
    """

    strides: TypedArray[c_size_t]
    """Row strides of the three planes, in bytes."""

    chroma_step: int
    """Distance between horizontally adjacent chroma samples of one plane, in bytes: 1 or 2."""

    width: int
    """Width of the frame, in luma pixels."""

    height: int
    """Height of the frame, in luma pixels."""

    rotation: int
    """Degrees the frame must be rotated clockwise to be upright: 0, 90, 180, or 270."""

    flags: CameraPlanarFlags
    """How to read the samples."""

    _fields_ = (
        ("planes", POINTER(c_uint8) * 3),
        ("strides", c_size_t * 3),
        ("chroma_step", c_size_t),
        ("width", c_uint),
        ("height", c_uint),
        ("rotation", c_uint),
        ("flags", c_uint),
    )

    def __deepcopy__(self, _):
        """
        Return a deep copy of this frame, including its planes.

        Chroma planes that are interleaved, as in NV12 and NV21, stay interleaved.

        Intended for use with :func:`copy.deepcopy`.
        """
        y, cb, cr = self.planes
        y_stride, cb_stride, cr_stride = self.strides
        chroma_width = (self.width + 1) // 2
        chroma_height = (self.height + 1) // 2
        chroma_row = (chroma_width - 1) * self.chroma_step + 1 if chroma_width else 0

        interleaved = (
            self.chroma_step == 2
            and cb_stride == cr_stride
            and cb
            and cr
            and abs(address(cr) - address(cb)) == 1
        )
        if interleaved and chroma_row and chroma_height:
            # Both chroma planes are in one buffer. Copy it once so that they stay interleaved.
            cb_first = address(cb) < address(cr)
            size = cb_stride * (chroma_height - 1) + chroma_row + 1
            buffer = deepcopy_buffer(address(cb if cb_first else cr), size)
            assert buffer is not None
            low = cast(buffer, POINTER(c_uint8))
            high = cast((c_uint8 * (size - 1)).from_buffer(buffer, 1), POINTER(c_uint8))
            cb_copy, cr_copy = (low, high) if cb_first else (high, low)
        else:
            cb_copy = deepcopy_plane(cb, cb_stride, chroma_row, chroma_height)
            cr_copy = deepcopy_plane(cr, cr_stride, chroma_row, chroma_height)

        return retro_camera_planar_frame(
            (deepcopy_plane(y, y_stride, self.width, self.height), cb_copy, cr_copy),
            self.strides,
            self.chroma_step,
            self.width,
            self.height,
            self.rotation,
            self.flags,
        )


retro_camera_frame_planar_t = TypedFunctionPointer[None, [TypedPointer[retro_camera_planar_frame]]]
"""
Deliver a new camera frame as the capture device's own planar YCbCr buffer.

Registered by the :term:`core` and called by the :term:`frontend`.

:param frame: The frame.
    Its planes may be invalidated when this function returns,
    so the core should make its own copy if it needs to retain them.

Corresponds to :c:type:`retro_camera_frame_planar_t` in ``libretro.h``.
"""


@dataclass(init=False, slots=True)
class retro_camera_callback(Structure, NullPointerToNoneMixin):
    """
    Interface between the :term:`core` and the :class:`.CameraDriver`.

    Corresponds to :c:type:`retro_camera_callback` in ``libretro.h``.
    """

    caps: int
    """
    Bitmask of requested :class:`CameraCapabilities`.

    Assigned values will be bitwise-masked to fit into a ``uint64_t``.

    .. seealso:: :attr:`.CameraDriver.caps`
    """

    width: int
    """
    The :term:`core`'s requested width of the camera frame in pixels.
    ``0`` means that the :class:`.CameraDriver` should choose the width.

    Assigned values will be bitwise-masked to fit into an :c:expr:`unsigned int`.

    .. seealso:: :attr:`.CameraDriver.width`
    """

    height: int
    """
    The :term:`core`'s requested height of the camera frame in pixels.
    ``0`` means that the :class:`.CameraDriver` should choose the height.

    Assigned values will be bitwise-masked to fit into an :c:expr:`unsigned int`.

    .. seealso:: :attr:`.CameraDriver.height`
    """

    start: retro_camera_start_t | None
    """
    Called by the :term:`core` to start the camera.

    .. seealso:: :meth:`.CameraDriver.start`
    """

    stop: retro_camera_stop_t | None
    """
    Called by the :term:`core` to stop the camera.

    .. seealso:: :meth:`.CameraDriver.stop`
    """

    frame_raw_framebuffer: retro_camera_frame_raw_framebuffer_t | None
    """
    Called by the :class:`.CameraDriver` when it produces a frame backed by a raw framebuffer.
    Set by the :class:`.Core`.

    .. seealso:: :attr:`.RawFramebufferCameraDriver.frame_raw_framebuffer`
    """

    frame_opengl_texture: retro_camera_frame_opengl_texture_t | None
    """
    Called by the :class:`.CameraDriver` when it produces a frame backed by an OpenGL texture.
    Set by the :class:`.Core`.

    .. seealso:: :attr:`.OpenGlCameraDriver.frame_opengl_texture`
    """

    initialized: retro_camera_lifetime_status_t | None
    """
    Called by the :term:`frontend` after the camera driver is initialized.
    Set by the :class:`.Core`. Optional.

    .. seealso:: :attr:`.CameraDriver.initialized`
    """

    deinitialized: retro_camera_lifetime_status_t | None
    """
    Called by the :term:`frontend` before the camera driver is deinitialized.
    Set by the :class:`.Core`. Optional.

    .. seealso:: :attr:`.CameraDriver.deinitialized`
    """

    frame_planar: retro_camera_frame_planar_t | None
    """
    Called when a frame is available as planar YCbCr. Set by the :class:`.Core`. Optional.

    The frontend reads it only when :attr:`caps` has the
    :attr:`~.CameraCapabilityFlags.PLANAR` bit,
    so the struct of a core built against an older header may end before it.

    .. seealso:: :attr:`.PlanarCameraDriver.frame_planar`
    """

    _fields_ = (
        ("caps", c_uint64),
        ("width", c_uint),
        ("height", c_uint),
        ("start", retro_camera_start_t),
        ("stop", retro_camera_stop_t),
        ("frame_raw_framebuffer", retro_camera_frame_raw_framebuffer_t),
        ("frame_opengl_texture", retro_camera_frame_opengl_texture_t),
        ("initialized", retro_camera_lifetime_status_t),
        ("deinitialized", retro_camera_lifetime_status_t),
        ("frame_planar", retro_camera_frame_planar_t),
    )

    def __deepcopy__(self, _):
        """
        Return a deep copy of this object.
        Intended for use with :func:`copy.deepcopy`.

        >>> from copy import deepcopy
        >>> from ctypes import addressof
        >>> from libretro.api import retro_camera_callback
        >>> cb = retro_camera_callback(caps=1, width=640, height=480)
        >>> cb2 = deepcopy(cb)
        >>> cb == cb2
        True
        >>> cb is cb2
        False
        >>> addressof(cb) == addressof(cb2)
        False
        """
        return retro_camera_callback(
            caps=self.caps,
            width=self.width,
            height=self.height,
            start=self.start,
            stop=self.stop,
            frame_raw_framebuffer=self.frame_raw_framebuffer,
            frame_opengl_texture=self.frame_opengl_texture,
            initialized=self.initialized,
            deinitialized=self.deinitialized,
            # An older core's struct ends before frame_planar, so don't read it unasked.
            frame_planar=self.frame_planar if self.caps & CameraCapabilityFlags.PLANAR else None,
        )


__all__ = [
    "retro_camera_start_t",
    "retro_camera_stop_t",
    "retro_camera_lifetime_status_t",
    "retro_camera_frame_raw_framebuffer_t",
    "retro_camera_frame_opengl_texture_t",
    "retro_camera_frame_planar_t",
    "retro_camera_planar_frame",
    "retro_camera_callback",
    "CameraCapabilities",
    "CameraCapabilityFlags",
    "CameraPlanarFlags",
    "retro_camera_buffer",
]
