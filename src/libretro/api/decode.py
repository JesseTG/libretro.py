r"""
Types for decoding H.264 video through the frontend.

.. seealso::

    :mod:`libretro.drivers`
        libretro.py's drivers, none of which provide a decoder yet.
"""

from ctypes import POINTER, Structure, c_bool, c_int, c_size_t, c_uint, c_uint8, c_uint64
from dataclasses import dataclass
from enum import IntEnum, IntFlag

from libretro.api._utils import NullPointerToNoneMixin, deepcopy_plane
from libretro.ctypes import (
    CIntArg,
    TypedArray,
    TypedFunctionPointer,
    TypedPointer,
    c_void_ptr,
)

RETRO_VIDEO_DECODE_INTERFACE_VERSION = 4
"""The newest version of :class:`retro_video_decode_interface`; versions 1 to 4 exist."""

RETRO_VIDEO_DECODE_DEFER_PLANES = 1 << 0

retro_video_decode_gpu_api = c_int
"""Corresponds to :c:type:`retro_video_decode_gpu_api` in ``libretro.h``."""

RETRO_VIDEO_DECODE_GPU_VULKAN = 1
RETRO_VIDEO_DECODE_GPU_D3D11 = 2


class VideoDecodeFlags(IntFlag):
    """
    Options for :data:`retro_video_decode_decode_ex_t`
    and :data:`retro_video_decode_drain_ex_t`.

    Corresponds to the ``RETRO_VIDEO_DECODE_*`` flags in ``libretro.h``.
    """

    DEFER_PLANES = RETRO_VIDEO_DECODE_DEFER_PLANES
    """
    Report the frame's size without copying its planes to memory.

    :data:`retro_video_decode_get_frame_t` copies them later,
    or :data:`retro_video_decode_get_gpu_frame_t` lends the frame on the GPU.
    """


class VideoDecodeGpuApi(IntEnum):
    """
    The GPU API that a :class:`retro_video_decode_gpu_frame`'s handles belong to.

    Corresponds to :c:type:`retro_video_decode_gpu_api` in ``libretro.h``.
    """

    VULKAN = RETRO_VIDEO_DECODE_GPU_VULKAN
    r"""``VkImage``\s and timeline semaphores on the core's own Vulkan device."""

    D3D11 = RETRO_VIDEO_DECODE_GPU_D3D11
    """Shared NT handles."""


class VideoDecodeResult(IntEnum):
    """
    Status codes returned by the decoder's functions.

    .. note::
        ``libretro.h`` documents these values in prose without naming them,
        so this enumeration is a libretro.py convenience
        rather than a mirror of a C type.
    """

    ERROR = -1
    """Failure, or there is no current output to hand out."""

    NO_FRAME = 0
    """
    No frame is ready.

    ``decode`` has consumed its input and will output it later;
    ``drain`` has no more frames.
    """

    FRAME_READY = 1
    """The frame was filled in, or the GPU lease was acquired."""

    BUSY = 2
    """
    The hardware is busy.

    Retry ``decode_ex`` with the same input pointer and size, or retry ``drain_ex``,
    and don't pass another access unit.
    Only ``decode_ex``, ``drain_ex``, and ``get_gpu_frame`` return this.
    """


@dataclass(init=False, slots=True)
class retro_video_decode_frame(Structure):
    """
    A decoded frame in CPU memory, as 8-bit YUV 4:2:0 planes.

    Corresponds to :c:type:`retro_video_decode_frame` in ``libretro.h``.

    The planes stay valid until the next ``decode``, ``drain``, or ``close``.
    :func:`copy.deepcopy` copies them,
    so the copy outlives the decoder's buffers.
    """

    planes: TypedArray[TypedPointer[c_uint8]]
    """
    The Y, Cb, and Cr planes.

    Each chroma plane is half the luma plane's size in each direction, rounded up.
    All three are ``NULL`` when :attr:`~.VideoDecodeFlags.DEFER_PLANES` was set.
    """

    strides: TypedArray[c_uint]
    """Distance between the starts of adjacent rows of each plane, in bytes."""

    width: int
    """Width of the luma plane, in pixels."""

    height: int
    """Height of the luma plane, in pixels."""

    hardware: bool
    """Whether a hardware decoder produced this frame."""

    _fields_ = (
        ("planes", POINTER(c_uint8) * 3),
        ("strides", c_uint * 3),
        ("width", c_uint),
        ("height", c_uint),
        ("hardware", c_bool),
    )

    def __deepcopy__(self, _):
        """
        Return a deep copy of this frame, including its planes.

        Intended for use with :func:`copy.deepcopy`.
        """
        y, cb, cr = self.planes
        y_stride, cb_stride, cr_stride = self.strides
        chroma_width = (self.width + 1) // 2
        chroma_height = (self.height + 1) // 2
        return retro_video_decode_frame(
            (
                deepcopy_plane(y, y_stride, self.width, self.height),
                deepcopy_plane(cb, cb_stride, chroma_width, chroma_height),
                deepcopy_plane(cr, cr_stride, chroma_width, chroma_height),
            ),
            self.strides,
            self.width,
            self.height,
            self.hardware,
        )


retro_video_decode_abandon_t = TypedFunctionPointer[
    None, [c_void_ptr, CIntArg[c_uint64], CIntArg[c_uint64]]
]
"""
Give back a GPU frame that will never be read.

Registered by the :term:`frontend` and called by the :term:`core`.
It signals ``done`` in the reader's place.
``libretro.h`` declares this function pointer inline;
the name is libretro.py's.

:param owner: The frame's :attr:`~.retro_video_decode_gpu_frame.owner`.
:param done: The frame's :attr:`~.retro_video_decode_gpu_frame.done`.
:param done_value: The frame's :attr:`~.retro_video_decode_gpu_frame.done_value`.
"""


@dataclass(init=False, slots=True)
class retro_video_decode_gpu_frame(Structure, NullPointerToNoneMixin):
    """
    A decoded frame lent to the core on the GPU.

    Corresponds to :c:type:`retro_video_decode_gpu_frame` in ``libretro.h``.

    Wait for :attr:`wait` to reach :attr:`wait_value` before reading,
    keep the image's layout,
    and signal :attr:`done` with :attr:`done_value` after the last read.
    Give back a frame that won't be read with :attr:`abandon`.
    Don't cache the handles past the lease.
    Finish every lease before closing the decoder or destroying the context.

    The chroma views are ``R8``/``R8G8`` (8-bit 4:2:0).
    Later ``decode`` and ``drain`` calls don't change the frame.
    """

    image: int
    """The ``VkImage`` or shared NT handle of the picture."""

    plane_views: TypedArray[c_uint64]
    r"""``VkImageView``\s of the Y and CbCr planes, or zeros where there are none."""

    wait: int
    """The semaphore or fence to wait on before reading."""

    wait_value: int
    """The value of :attr:`wait` that marks the picture ready."""

    done: int
    """The semaphore or fence to signal after the last read."""

    done_value: int
    """The value to signal :attr:`done` with."""

    abandon: retro_video_decode_abandon_t | None
    """Gives back a lease that was never read; :obj:`None` when there is nothing to do."""

    owner: c_void_ptr | None
    """Passed to :attr:`abandon`."""

    width: int
    """Width of the visible picture, in pixels."""

    height: int
    """Height of the visible picture, in pixels."""

    layout: int
    """
    For Vulkan, the ``VkImageLayout`` the image is in.

    For Direct3D 11, the identity of the decoder's set of handles;
    reopen them when it changes.
    """

    yuv: int
    """
    Bits describing the samples:
    1 for interleaved chroma in Cr, Cb order, 2 for full range, 4 for BT.709 rather than BT.601.

    ``libretro.h`` doesn't define these; they are RetroArch's.
    """

    pixfmt: int
    """
    RetroArch's ``image_pixfmt`` code for the picture; 0 means NV12.

    ``libretro.h`` doesn't define these codes.
    """

    array_slice: int
    """The element of a decoder texture array that holds the picture, or 0."""

    crop_x: int
    """Left edge of the visible picture within the image, in pixels."""

    crop_y: int
    """Top edge of the visible picture within the image, in pixels."""

    api: int
    """A :class:`VideoDecodeGpuApi` value, or 0 from a frontend that doesn't say."""

    _fields_ = (
        ("image", c_uint64),
        ("plane_views", c_uint64 * 2),
        ("wait", c_uint64),
        ("wait_value", c_uint64),
        ("done", c_uint64),
        ("done_value", c_uint64),
        ("abandon", retro_video_decode_abandon_t),
        ("owner", c_void_ptr),
        ("width", c_uint),
        ("height", c_uint),
        ("layout", c_uint),
        ("yuv", c_uint),
        ("pixfmt", c_uint),
        ("array_slice", c_uint),
        ("crop_x", c_uint),
        ("crop_y", c_uint),
        ("api", c_uint),
    )

    def __deepcopy__(self, _):
        """
        Return a copy of this struct with the same handles.

        Intended for use with :func:`copy.deepcopy`.
        """
        return retro_video_decode_gpu_frame(
            self.image,
            self.plane_views,
            self.wait,
            self.wait_value,
            self.done,
            self.done_value,
            self.abandon,
            self.owner,
            self.width,
            self.height,
            self.layout,
            self.yuv,
            self.pixfmt,
            self.array_slice,
            self.crop_x,
            self.crop_y,
            self.api,
        )


retro_video_decode_open_t = TypedFunctionPointer[c_void_ptr, []]
"""
Open a decoder.

Registered by the :term:`frontend` and called by the :term:`core`.
``libretro.h`` declares this function pointer inline;
the name is libretro.py's.

:return: An opaque decoder, or :obj:`None` if one couldn't be opened.
"""

retro_video_decode_decode_t = TypedFunctionPointer[
    c_int,
    [c_void_ptr, TypedPointer[c_uint8], CIntArg[c_size_t], TypedPointer[retro_video_decode_frame]],
]
"""
Decode one Annex-B access unit.

Registered by the :term:`frontend` and called by the :term:`core`.
``libretro.h`` declares this function pointer inline;
the name is libretro.py's.

:param decoder: A decoder from :data:`retro_video_decode_open_t`.
:param data: The access unit.
:param size: Size of ``data``, in bytes.
:param frame: Filled in when a frame is ready.
:return: A :class:`VideoDecodeResult`:
    :attr:`~.VideoDecodeResult.FRAME_READY`,
    :attr:`~.VideoDecodeResult.NO_FRAME` (input consumed, output delayed),
    or :attr:`~.VideoDecodeResult.ERROR`.
"""

retro_video_decode_drain_t = TypedFunctionPointer[
    c_int, [c_void_ptr, TypedPointer[retro_video_decode_frame]]
]
"""
Get a frame the decoder is still holding at the end of a stream.

Registered by the :term:`frontend` and called by the :term:`core`.
``libretro.h`` declares this function pointer inline;
the name is libretro.py's.

:param decoder: A decoder from :data:`retro_video_decode_open_t`.
:param frame: Filled in when a frame is ready.
:return: A :class:`VideoDecodeResult`:
    :attr:`~.VideoDecodeResult.FRAME_READY`,
    :attr:`~.VideoDecodeResult.NO_FRAME` (no more frames),
    or :attr:`~.VideoDecodeResult.ERROR`.
"""

retro_video_decode_close_t = TypedFunctionPointer[None, [c_void_ptr]]
"""
Close a decoder.

Registered by the :term:`frontend` and called by the :term:`core`.
``libretro.h`` declares this function pointer inline;
the name is libretro.py's.

:param decoder: A decoder from :data:`retro_video_decode_open_t`.
"""

retro_video_decode_decode_ex_t = TypedFunctionPointer[
    c_int,
    [
        c_void_ptr,
        TypedPointer[c_uint8],
        CIntArg[c_size_t],
        TypedPointer[retro_video_decode_frame],
        CIntArg[c_uint],
    ],
]
"""
Decode one Annex-B access unit, optionally without copying its planes to memory.

Added in version 2.
Registered by the :term:`frontend` and called by the :term:`core`.
``libretro.h`` declares this function pointer inline;
the name is libretro.py's.

:param decoder: A decoder from :data:`retro_video_decode_open_t`.
:param data: The access unit.
:param size: Size of ``data``, in bytes.
:param frame: Filled in when a frame is ready.
:param flags: :class:`VideoDecodeFlags`.
    A flag the frontend doesn't support fails the call without consuming input.
:return: A :class:`VideoDecodeResult`.
    Any value but :attr:`~.VideoDecodeResult.BUSY` means what it does for
    :data:`retro_video_decode_decode_t`.
"""

retro_video_decode_drain_ex_t = TypedFunctionPointer[
    c_int, [c_void_ptr, TypedPointer[retro_video_decode_frame], CIntArg[c_uint]]
]
"""
Like :data:`retro_video_decode_drain_t`, optionally without copying the planes to memory.

Added in version 2.
Registered by the :term:`frontend` and called by the :term:`core`.
``libretro.h`` declares this function pointer inline;
the name is libretro.py's.

:param decoder: A decoder from :data:`retro_video_decode_open_t`.
:param frame: Filled in when a frame is ready.
:param flags: :class:`VideoDecodeFlags`.
:return: A :class:`VideoDecodeResult`.
"""

retro_video_decode_get_frame_t = TypedFunctionPointer[
    c_int, [c_void_ptr, TypedPointer[retro_video_decode_frame]]
]
"""
Copy the current deferred output into CPU memory.

Added in version 2.
Registered by the :term:`frontend` and called by the :term:`core`.
Repeated calls reuse the same copy.
``libretro.h`` declares this function pointer inline;
the name is libretro.py's.

:param decoder: A decoder from :data:`retro_video_decode_open_t`.
:param frame: Filled in on success.
:return: :attr:`~.VideoDecodeResult.FRAME_READY`,
    or :attr:`~.VideoDecodeResult.ERROR` if there is no current output or the readback fails.
"""

retro_video_decode_get_gpu_frame_t = TypedFunctionPointer[
    c_int, [c_void_ptr, TypedPointer[retro_video_decode_gpu_frame]]
]
"""
Lend the current deferred output to the core on the GPU, once.

Added in version 3.
Registered by the :term:`frontend` and called by the :term:`core`.
A failed call lends nothing,
and the CPU copy stays valid until the next ``decode`` or ``drain``.
``libretro.h`` declares this function pointer inline;
the name is libretro.py's.

:param decoder: A decoder from :data:`retro_video_decode_open_t`.
:param frame: Filled in on success.
:return: :attr:`~.VideoDecodeResult.FRAME_READY` (leased),
    :attr:`~.VideoDecodeResult.BUSY` (retry later),
    or :attr:`~.VideoDecodeResult.ERROR` (unavailable or failed).
"""

retro_video_decode_set_tag_t = TypedFunctionPointer[None, [c_void_ptr, CIntArg[c_uint64]]]
"""
Give a value to the picture that the next ``decode`` or ``decode_ex`` opens.

Added in version 4.
Registered by the :term:`frontend` and called by the :term:`core`.
``libretro.h`` declares this function pointer inline;
the name is libretro.py's.

:param decoder: A decoder from :data:`retro_video_decode_open_t`.
:param tag: The value that :data:`retro_video_decode_get_tag_t` returns for the picture.
"""

retro_video_decode_get_tag_t = TypedFunctionPointer[c_uint64, [c_void_ptr]]
"""
Get the tag of the picture that ``decode`` or ``drain`` just handed out.

Pictures come out in display order, not input order,
so the tag is how a core matches one to its input.

Added in version 4.
Registered by the :term:`frontend` and called by the :term:`core`.
``libretro.h`` declares this function pointer inline;
the name is libretro.py's.

:param decoder: A decoder from :data:`retro_video_decode_open_t`.
:return: The value given to :data:`retro_video_decode_set_tag_t`.
"""


@dataclass(init=False, slots=True)
class retro_video_decode_interface(Structure, NullPointerToNoneMixin):
    """
    The frontend's H.264 decoder.

    Corresponds to :c:type:`retro_video_decode_interface` in ``libretro.h``.

    The core sets :attr:`interface_version` before asking for the interface.
    A version 1 frontend writes only the fields through :attr:`close`.
    The core serializes the calls for each decoder,
    and closes every decoder before the hardware context is torn down.

    .. seealso:: :attr:`.EnvironmentCall.GET_VIDEO_DECODE_INTERFACE`
    """

    interface_version: int
    """Highest version the core supports, then the version the frontend provides."""

    open: retro_video_decode_open_t | None
    """Opens a decoder."""

    decode: retro_video_decode_decode_t | None
    """Decodes one access unit."""

    drain: retro_video_decode_drain_t | None
    """Gets a held-back frame at the end of a stream."""

    close: retro_video_decode_close_t | None
    """Closes a decoder."""

    decode_ex: retro_video_decode_decode_ex_t | None
    """Like :attr:`decode`, with flags. Version 2."""

    drain_ex: retro_video_decode_drain_ex_t | None
    """Like :attr:`drain`, with flags. Version 2."""

    get_frame: retro_video_decode_get_frame_t | None
    """Copies deferred output to CPU memory. Version 2."""

    get_gpu_frame: retro_video_decode_get_gpu_frame_t | None
    """Lends deferred output on the GPU. Version 3."""

    set_tag: retro_video_decode_set_tag_t | None
    """Tags the next picture. Version 4."""

    get_tag: retro_video_decode_get_tag_t | None
    """Gets the tag of the current picture. Version 4."""

    _fields_ = (
        ("interface_version", c_uint),
        ("open", retro_video_decode_open_t),
        ("decode", retro_video_decode_decode_t),
        ("drain", retro_video_decode_drain_t),
        ("close", retro_video_decode_close_t),
        ("decode_ex", retro_video_decode_decode_ex_t),
        ("drain_ex", retro_video_decode_drain_ex_t),
        ("get_frame", retro_video_decode_get_frame_t),
        ("get_gpu_frame", retro_video_decode_get_gpu_frame_t),
        ("set_tag", retro_video_decode_set_tag_t),
        ("get_tag", retro_video_decode_get_tag_t),
    )

    def __deepcopy__(self, _):
        """
        Return a shallow copy.

        >>> import copy
        >>> from libretro.api import retro_video_decode_interface
        >>> copy.deepcopy(retro_video_decode_interface(4)).get_tag is None
        True
        """
        return retro_video_decode_interface(
            self.interface_version,
            self.open,
            self.decode,
            self.drain,
            self.close,
            self.decode_ex,
            self.drain_ex,
            self.get_frame,
            self.get_gpu_frame,
            self.set_tag,
            self.get_tag,
        )


__all__ = [
    "RETRO_VIDEO_DECODE_INTERFACE_VERSION",
    "retro_video_decode_gpu_api",
    "VideoDecodeFlags",
    "VideoDecodeGpuApi",
    "VideoDecodeResult",
    "retro_video_decode_frame",
    "retro_video_decode_gpu_frame",
    "retro_video_decode_interface",
    "retro_video_decode_abandon_t",
    "retro_video_decode_open_t",
    "retro_video_decode_decode_t",
    "retro_video_decode_drain_t",
    "retro_video_decode_close_t",
    "retro_video_decode_decode_ex_t",
    "retro_video_decode_drain_ex_t",
    "retro_video_decode_get_frame_t",
    "retro_video_decode_get_gpu_frame_t",
    "retro_video_decode_set_tag_t",
    "retro_video_decode_get_tag_t",
]
