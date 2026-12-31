"""
Software-rendered :class:`.VideoDriver` that stores frames in an :class:`~array.array`.

.. seealso::

    :class:`.VideoDriver`
        The protocol this driver implements.
"""

from array import array
from collections.abc import Callable, Iterable, Set
from copy import deepcopy
from dataclasses import dataclass
from typing import override
from warnings import warn

from libretro.api.av import retro_game_geometry, retro_system_av_info
from libretro.api.video import PixelFormat, Rotation, retro_display_metadata
from libretro.error import UnsupportedEnvCall

from .._utils import check_pixel_formats, resolve_display_metadata, to_xrgb8888
from ..display import DisplayMetadataMixin, default_display_metadata
from ..driver import FrameBufferSpecial, Screenshot
from ..views import VideoViewsMixin


@dataclass(frozen=True)
class FramebufferDimensions:
    width: int
    height: int
    pitch: int


class ArrayVideoDriver(DisplayMetadataMixin, VideoViewsMixin):
    """
    Video driver that stores frames in an :class:`~array.array`.

    Does not actually do any rendering,
    but supports taking screenshots of the framebuffer.
    It accepts views but shows the packed frame.
    """

    # TODO: Implement SoftwareMappedVideoDriver by returning a pointer to the internal frame buffer,
    # and reinitializing it if the size has changed

    def __init__(
        self,
        *,
        pixel_formats: Iterable[PixelFormat] | None = None,
        display_metadata: retro_display_metadata
        | Callable[[], retro_display_metadata]
        | None = default_display_metadata,
    ):
        """
        Initialize the video driver.

        :param pixel_formats: The pixel formats to accept from the core,
            or :obj:`None` for all of the standard-dynamic-range ones.
            Leave some out to test how a core copes without them.
        :param display_metadata: What to report about the display,
            or a function that returns it,
            or :obj:`None` to refuse :attr:`.EnvironmentCall.GET_DISPLAY_METADATA`
            and :attr:`.EnvironmentCall.GET_HDR_METADATA`.
            See :class:`.DisplayMetadataMixin` for the fields that the driver fills in.
        :raises TypeError: If ``pixel_formats`` has anything but :class:`.PixelFormat` s,
            or if ``display_metadata`` isn't one of the above.
        :raises ValueError: If this driver can't draw one of the ``pixel_formats``.
        """
        super().__init__()
        self.display_metadata = resolve_display_metadata(display_metadata)
        self._frame: array[int] | None = None
        self._pixel_format: PixelFormat = PixelFormat.RGB1555
        self._supported_pixel_formats = check_pixel_formats(pixel_formats)
        self._system_av_info: retro_system_av_info | None = None
        self._rotation: Rotation = Rotation.NONE
        self._frame_dims: FramebufferDimensions | None = None

    @override
    def refresh(
        self, data: memoryview | FrameBufferSpecial, width: int, height: int, pitch: int
    ) -> None:
        match data:
            case memoryview():
                if self._frame is None or len(data) > len(self._frame):
                    # Allocate or grow the frame buffer
                    self._frame = array("B", bytes(len(data)))
                frameview = memoryview(self._frame)
                frameview[: len(data)] = data

            case FrameBufferSpecial():
                if data is FrameBufferSpecial.HARDWARE:
                    warn(
                        "RETRO_HW_FRAME_BUFFER_VALID passed to software-only video refresh callback"
                    )

                if self._frame_dims is not None:
                    return  # Keep the last frame

                # The buffer is blank, and the core may leave out the pitch
                pitch = width * self._pixel_format.bytes_per_pixel

            case _:
                raise TypeError(
                    f"Expected a memoryview or a FrameBufferSpecial, got {type(data).__name__}"
                )

        self._frame_dims = FramebufferDimensions(width=width, height=height, pitch=pitch)

    @property
    @override
    def needs_reinit(self) -> bool:
        return self._frame is None

    @override
    def reinit(self) -> None:
        if not self._system_av_info:
            raise RuntimeError("Cannot reinitialize video driver without system AV info from core")

        geometry = self._system_av_info.geometry
        bufsize = geometry.max_width * geometry.max_height * self._pixel_format.bytes_per_pixel
        self._frame = array("B", bytes(bufsize))
        self._frame_dims = None

    @property
    @override
    def rotation(self) -> Rotation:
        return self._rotation

    @rotation.setter
    @override
    def rotation(self, rotation: Rotation) -> None:
        if not isinstance(rotation, Rotation):
            raise TypeError(f"Expected a Rotation, got {type(rotation).__name__}")

        if rotation not in Rotation:
            raise ValueError(f"Invalid rotation: {rotation}")

        self._rotation = rotation

    @property
    @override
    def can_dupe(self) -> bool:
        return True

    @property
    @override
    def pixel_format(self) -> PixelFormat:
        return self._pixel_format

    @pixel_format.setter
    @override
    def pixel_format(self, format: PixelFormat) -> None:
        if not isinstance(format, PixelFormat):
            raise TypeError(f"Expected a PixelFormat, got {type(format).__name__}")

        if format not in self._supported_pixel_formats:
            raise UnsupportedEnvCall(f"Unsupported pixel format: {format!r}")

        if self._pixel_format != format:
            # If the pixel format has changed, recreate the frame buffer
            self._frame = None

        self._pixel_format = format

    @property
    @override
    def supported_pixel_formats(self) -> Set[PixelFormat]:
        return self._supported_pixel_formats

    @override
    def screenshot(self, prerotate: bool = True) -> Screenshot | None:
        if not (self._frame and self._frame_dims):
            return None

        frame = to_xrgb8888(
            memoryview(self._frame),
            self._frame_dims.width,
            self._frame_dims.height,
            self._frame_dims.pitch,
            self._pixel_format,
        )
        screen = array("B", bytes(frame))
        screen_out = bytearray(self._frame_dims.width * self._frame_dims.height * 4)
        pixel_buf = array("B", (0, 0, 0, 255))

        rot = self._rotation if prerotate else Rotation.NONE

        # Select rotation coefficients
        # NOTE: output buffer is assumed to be four bytes per pixel (ABGR)
        match rot:
            case Rotation.NONE:
                start_y = 0
                delta_x = 4
                delta_y = self._frame_dims.width * 4
                is_sideways = False
            case Rotation.NINETY:
                start_y = (self._frame_dims.width - 1) * self._frame_dims.height * 4
                delta_x = self._frame_dims.height * -4
                delta_y = 4
                is_sideways = True
            case Rotation.ONE_EIGHTY:
                start_y = self._frame_dims.width * self._frame_dims.height * 4 - 4
                delta_x = -4
                delta_y = self._frame_dims.width * -4
                is_sideways = False
            case Rotation.TWO_SEVENTY:
                start_y = self._frame_dims.height * 4 - 4
                delta_x = self._frame_dims.height * 4
                delta_y = -4
                is_sideways = True

        # Copy from input buffer to output buffer,
        #   taking into account rotation (if prerotate is True).
        i = 0
        for y in range(self._frame_dims.height):
            o = start_y + y * delta_y
            for _ in range(self._frame_dims.width):
                next_i = i + 3
                pixel_buf[2::-1] = screen[i:next_i]
                screen_out[o : o + 4] = pixel_buf
                i = next_i + 1
                o += delta_x

        # Swap width and height if buffer is rotated 90 or 270 degrees.
        if is_sideways:
            return Screenshot(
                memoryview(screen_out),
                self._frame_dims.height,
                self._frame_dims.width,
                self._rotation,
                self._pixel_format,
            )
        return Screenshot(
            memoryview(screen_out),
            self._frame_dims.width,
            self._frame_dims.height,
            self._rotation,
            self._pixel_format,
        )

    @property
    @override
    def system_av_info(self) -> retro_system_av_info | None:
        return deepcopy(self._system_av_info) if self._system_av_info else None

    @system_av_info.setter
    @override
    def system_av_info(self, av_info: retro_system_av_info) -> None:
        if not isinstance(av_info, retro_system_av_info):
            raise TypeError(f"Expected a retro_system_av_info, got {type(av_info).__name__}")

        self._system_av_info = deepcopy(av_info)
        self.reinit()

    @property
    @override
    def geometry(self) -> retro_game_geometry | None:
        if not self._system_av_info:
            return None

        return deepcopy(self._system_av_info.geometry)

    @geometry.setter
    @override
    def geometry(self, geometry: retro_game_geometry) -> None:
        if not isinstance(geometry, retro_game_geometry):
            raise TypeError(f"Expected a retro_game_geometry, got {type(geometry).__name__}")

        if not self._system_av_info:
            raise RuntimeError("Cannot set geometry without system AV info from core")

        self._system_av_info.geometry.base_width = geometry.base_width
        self._system_av_info.geometry.base_height = geometry.base_height
        self._system_av_info.geometry.aspect_ratio = geometry.aspect_ratio


__all__ = ["ArrayVideoDriver"]
