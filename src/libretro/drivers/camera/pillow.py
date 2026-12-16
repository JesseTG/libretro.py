"""
:class:`.CameraDriver` implementation that shows the core pictures from an iterable.

Available only with the ``pillow`` extra.

.. seealso::

    :mod:`libretro.api.camera`
        The matching :mod:`ctypes` types and callback definitions.
"""

import sys
import warnings
from collections.abc import Iterable, Iterator
from ctypes import c_char_p, c_uint8, c_uint32, cast, pointer
from typing import override

from PIL import Image

from libretro.api.camera import (
    CameraCapabilityFlags,
    CameraPlanarFlags,
    retro_camera_frame_planar_t,
    retro_camera_frame_raw_framebuffer_t,
    retro_camera_lifetime_status_t,
    retro_camera_planar_frame,
)
from libretro.ctypes import TypedPointer

from .driver import PlanarCameraDriver, RawFramebufferCameraDriver

type PillowCameraFrame = (
    Image.Image | tuple[bytes, int, int, int] | retro_camera_planar_frame | None
)
"""One item for :class:`PillowCameraDriver` to show the core; see :meth:`PillowCameraDriver.__init__`."""

# Pillow's raw mode for native-endian 0x00RRGGBB pixels
_XRGB8888 = "BGRX" if sys.byteorder == "little" else "XRGB"


class PillowCameraDriver(RawFramebufferCameraDriver, PlanarCameraDriver):
    """
    Camera driver that shows the core pictures from an iterable.

    It takes one item from the iterable per frame while the camera is on.
    Stopping the camera pauses the iterable, and starting it again resumes it.
    Once the iterable runs out, the camera stays on but sends no more frames.

    .. seealso::

        :mod:`libretro.api.camera`
            The matching :mod:`ctypes` types and callback definitions.
    """

    def __init__(self, frames: Iterable[PillowCameraFrame], *, scale: bool = True):
        """
        Initialize this camera driver.

        :param frames: The pictures to show the core, one per frame.
            Each item may be one of the following:

            :class:`~PIL.Image.Image`
                Sent as planar YCbCr if the core asked for planar frames,
                and as XRGB8888 otherwise.
                Any mode is accepted, and alpha is dropped.

            :class:`tuple` [ :class:`bytes`, :class:`int`, :class:`int`, :class:`int` ]
                XRGB8888 pixels in native byte order, their width, their height,
                and the pitch in bytes.
                Sent as they are to the core's raw framebuffer callback.

            :class:`.retro_camera_planar_frame`
                Sent as it is to the core's planar callback.

            :obj:`None`
                No new frame this time.

            An item in a format the core didn't ask for is skipped with a warning.
        :param scale: Whether to stretch each :class:`~PIL.Image.Image`
            to the size the core asked for.
            A requested size of ``0`` leaves that dimension unchanged.
        :raises TypeError: If ``frames`` isn't iterable.
        """
        self._frames: Iterator[PillowCameraFrame] = iter(frames)
        self._scale = scale
        self._started = False
        self._caps = CameraCapabilityFlags(0)
        self._width = 0
        self._height = 0
        self._frame_raw_framebuffer: retro_camera_frame_raw_framebuffer_t | None = None
        self._frame_planar: retro_camera_frame_planar_t | None = None
        self._initialized: retro_camera_lifetime_status_t | None = None
        self._deinitialized: retro_camera_lifetime_status_t | None = None

    @property
    @override
    def caps(self) -> CameraCapabilityFlags:
        return self._caps

    @caps.setter
    @override
    def caps(self, value: CameraCapabilityFlags) -> None:
        self._caps = value

    @property
    @override
    def started(self) -> bool:
        return self._started

    @override
    def start(self) -> bool:
        """
        Turn the camera on.

        :return: :obj:`False` if the core asked for neither raw framebuffer nor planar frames,
            since this driver can't send any other kind.
        """
        self._started = self._frame_raw_framebuffer is not None or self._frame_planar is not None
        return self._started

    @override
    def stop(self) -> None:
        """Turn the camera off, leaving the iterable where it is."""
        self._started = False

    @override
    def poll(self) -> None:
        """
        Send the core the next item from the iterable.

        Does nothing while the camera is off.

        :raises TypeError: If the item isn't one of the types that :meth:`__init__` accepts.
        :raises ValueError: If a tuple's width, height, or pitch doesn't fit its pixels.
        """
        if not self._started:
            return

        match next(self._frames, None):
            case None:
                pass
            case Image.Image() as image:
                self._send_image(image)
            case retro_camera_planar_frame() as frame:
                self._send_planar(frame)
            case (bytes() as data, int() as width, int() as height, int() as pitch):
                self._send_raw(data, width, height, pitch)
            case item:
                raise TypeError(
                    "Expected an Image, a (bytes, int, int, int) tuple, "
                    f"a retro_camera_planar_frame, or None; got {type(item).__name__}"
                )

    @property
    @override
    def width(self) -> int:
        return self._width

    @width.setter
    @override
    def width(self, value: int) -> None:
        self._width = value

    @property
    @override
    def height(self) -> int:
        return self._height

    @height.setter
    @override
    def height(self, value: int) -> None:
        self._height = value

    @property
    @override
    def frame_raw_framebuffer(self) -> retro_camera_frame_raw_framebuffer_t | None:
        return self._frame_raw_framebuffer

    @frame_raw_framebuffer.setter
    @override
    def frame_raw_framebuffer(self, value: retro_camera_frame_raw_framebuffer_t | None) -> None:
        self._frame_raw_framebuffer = value

    @property
    @override
    def frame_planar(self) -> retro_camera_frame_planar_t | None:
        return self._frame_planar

    @frame_planar.setter
    @override
    def frame_planar(self, value: retro_camera_frame_planar_t | None) -> None:
        self._frame_planar = value

    @property
    @override
    def initialized(self) -> retro_camera_lifetime_status_t | None:
        return self._initialized

    @initialized.setter
    @override
    def initialized(self, value: retro_camera_lifetime_status_t | None) -> None:
        self._initialized = value

    @property
    @override
    def deinitialized(self) -> retro_camera_lifetime_status_t | None:
        return self._deinitialized

    @deinitialized.setter
    @override
    def deinitialized(self, value: retro_camera_lifetime_status_t | None) -> None:
        self._deinitialized = value

    def _send_image(self, image: Image.Image) -> None:
        planar = self._frame_planar is not None
        if image.mode == "La":
            # Pillow can't convert premultiplied La straight to RGB
            image = image.convert("LA")

        mode = "YCbCr" if planar and image.mode == "YCbCr" else "RGB"
        if image.mode != mode:
            image = image.convert(mode)

        if self._scale:
            size = (self._width or image.width, self._height or image.height)
            if image.size != size:
                image = image.resize(size)

        if planar:
            self._send_planar(_to_planar(image))
        else:
            data = image.tobytes("raw", _XRGB8888)
            self._send_raw(data, image.width, image.height, image.width * 4)

    def _send_raw(self, data: bytes, width: int, height: int, pitch: int) -> None:
        if width <= 0 or height <= 0:
            raise ValueError(f"Expected a positive width and height, got {width}x{height}")

        if pitch < width * 4:
            raise ValueError(
                f"Expected a pitch of at least {width * 4} bytes for a width of {width}, got {pitch}"
            )

        if len(data) != pitch * height:
            raise ValueError(
                f"Expected {pitch * height} bytes for {height} rows of {pitch}, got {len(data)}"
            )

        if self._frame_raw_framebuffer is None:
            warnings.warn("Skipped a raw framebuffer frame that the core didn't ask for")
            return

        buffer = cast(c_char_p(data), TypedPointer[c_uint32])
        self._frame_raw_framebuffer(buffer, width, height, pitch)

    def _send_planar(self, frame: retro_camera_planar_frame) -> None:
        if self._frame_planar is None:
            warnings.warn("Skipped a planar frame that the core didn't ask for")
            return

        self._frame_planar(cast(pointer(frame), TypedPointer[retro_camera_planar_frame]))


def _to_planar(image: Image.Image) -> retro_camera_planar_frame:
    # I420: full-size Y, then Cb and Cr averaged over 2x2 blocks (rounded up at odd edges).
    # Pillow's YCbCr is full-range BT.601.
    ycbcr = image if image.mode == "YCbCr" else image.convert("YCbCr")
    y, cb, cr = ycbcr.split()
    planes = (y, cb.reduce(2), cr.reduce(2))
    return retro_camera_planar_frame(
        # The frame keeps each plane's bytes alive
        planes=tuple(cast(c_char_p(p.tobytes()), TypedPointer[c_uint8]) for p in planes),
        strides=tuple(p.width for p in planes),
        chroma_step=1,
        width=image.width,
        height=image.height,
        rotation=0,
        flags=CameraPlanarFlags.FULL_RANGE,
    )


__all__ = [
    "PillowCameraDriver",
    "PillowCameraFrame",
]
