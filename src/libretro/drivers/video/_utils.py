"""Helpers shared by the video drivers."""

from __future__ import annotations

from collections.abc import Buffer, Callable, Iterable
from functools import cache
from typing import TYPE_CHECKING

from libretro.api.video import PixelFormat, retro_display_metadata, retro_hw_render_interface

from .driver import RenderInterfaceVideoDriver

if TYPE_CHECKING:
    from typing_extensions import TypeIs  # typing has it since Python 3.13

_CHANNELS = {
    PixelFormat.RGB1555: ((0, 5), (5, 5), (10, 5)),
    PixelFormat.XRGB8888: ((0, 8), (8, 8), (16, 8)),
    PixelFormat.RGB565: ((0, 5), (5, 6), (11, 5)),
    PixelFormat.XRGB2101010: ((0, 10), (10, 10), (20, 10)),
}
"""The lowest bit and the width of each format's blue, green, and red channels."""

SDR_PIXEL_FORMATS = frozenset(_CHANNELS)
"""The formats that the built-in video drivers can draw."""


def has_render_interface(
    video: object,
) -> TypeIs[RenderInterfaceVideoDriver[retro_hw_render_interface]]:
    """
    Check whether an object is a :class:`.RenderInterfaceVideoDriver`.

    Unlike :func:`isinstance`, this tells type checkers what the type parameter is.
    """
    return isinstance(video, RenderInterfaceVideoDriver)


def check_pixel_formats(formats: Iterable[PixelFormat] | None) -> frozenset[PixelFormat]:
    """
    Validate the formats that a driver was told to support.

    :param formats: The formats, or :obj:`None` for :data:`SDR_PIXEL_FORMATS`.
    :return: The formats that the driver should support.
    :raises TypeError: If ``formats`` has anything but :class:`.PixelFormat` s.
    :raises ValueError: If ``formats`` has any that aren't in :data:`SDR_PIXEL_FORMATS`.
    """
    if formats is None:
        return SDR_PIXEL_FORMATS

    formats = frozenset(formats)
    for format in formats:
        if not isinstance(format, PixelFormat):
            raise TypeError(f"Expected a PixelFormat, got {type(format).__name__}")

        if format not in SDR_PIXEL_FORMATS:
            raise ValueError(f"Can't draw frames in {format!r}")

    return formats


def resolve_display_metadata(
    metadata: retro_display_metadata | Callable[[], retro_display_metadata] | None,
) -> retro_display_metadata | None:
    """
    Turn a driver's ``display_metadata`` argument into what it describes.

    :param metadata: The struct, a function that returns it, or :obj:`None`.
    :return: The struct, or :obj:`None`.
    :raises TypeError: If ``metadata`` is none of these.
    """
    if metadata is None or isinstance(metadata, retro_display_metadata):
        return metadata

    return metadata()


def to_xrgb8888(
    data: memoryview[int], width: int, height: int, pitch: int, format: PixelFormat
) -> Buffer:
    """
    Convert a frame to :attr:`.PixelFormat.XRGB8888`, and drop the padding between its rows.

    :param data: The frame, in one of :data:`SDR_PIXEL_FORMATS`.
    :param pitch: The distance between the starts of two rows, in bytes.
    :raises ValueError: If ``data`` or ``pitch`` is too small for the frame.
    """
    size = format.bytes_per_pixel
    row = width * size
    if pitch < row or len(data) < pitch * height:
        raise ValueError(
            f"Can't get a {width}x{height} {format.name} frame "
            f"from {len(data)} bytes with a pitch of {pitch}"
        )

    if pitch > row:
        data = memoryview(b"".join(data[y * pitch :][:row] for y in range(height)))

    if format == PixelFormat.XRGB8888:
        return data[: height * row]

    # Look up which bits of each channel are in each byte of a pixel, then combine them.
    # Much faster than a loop over the pixels.
    pixels = bytes(data[: height * row])
    frame = bytearray(width * height * 4)
    for channel, (low, bits) in enumerate(_CHANNELS[format]):
        values = 0
        for i in range(size):
            values |= int.from_bytes(pixels[i::size].translate(_channel_bits(i, low, bits)))

        frame[channel::4] = values.to_bytes(width * height)

    return frame


@cache
def _channel_bits(index: int, low: int, bits: int) -> bytes:
    """
    Map each value of a pixel's byte to the bits that it adds to an 8-bit channel.

    :param index: Which byte of the pixel it is, starting from the lowest.
    :param low: The channel's lowest bit in the pixel.
    :param bits: The channel's width in the pixel.
    """

    def convert(byte: int) -> int:
        value = (byte << 8 * index) >> low & ((1 << bits) - 1)
        if bits >= 8:
            return value >> (bits - 8)  # RetroArch drops the low bits, too

        return value << (8 - bits) | value >> (2 * bits - 8)  # So that the highest one is 255

    return bytes(map(convert, range(256)))
