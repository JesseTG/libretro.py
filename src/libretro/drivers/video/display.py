"""
Mixin for video drivers that describe the display and how they present HDR.

.. seealso::

    :mod:`libretro.api.video.frame`
        The matching :mod:`ctypes` types.

    :class:`.DisplayMetadataVideoDriver`
        The protocol that the mixin implements.
"""

from copy import deepcopy
from ctypes import sizeof
from typing import override

from libretro.api.video import (
    HdrOutputMode,
    HdrSourceFormat,
    PixelFormat,
    retro_display_metadata,
    retro_hdr_metadata,
)

from .driver import DisplayMetadataVideoDriver

_HDR_SOURCE_FORMATS = {
    PixelFormat.HDR10_2101010: HdrSourceFormat.HDR10_2101010,
    PixelFormat.SCRGB_RGBA16F: HdrSourceFormat.SCRGB_RGBA16F,
}

_H273_CODES = {
    HdrOutputMode.OFF: (0, 0),
    HdrOutputMode.HDR10: (9, 16),  # Rec.2020 and PQ
    HdrOutputMode.SCRGB: (1, 8),  # Rec.709 and linear
}
"""The color primaries and transfer characteristics of each output mode, as ITU-T H.273 codes."""


def default_display_metadata() -> retro_display_metadata:
    """
    Return what the built-in video drivers report about the display unless told otherwise.

    The display is unknown, so everything about it is 0.
    :attr:`~.retro_hdr_metadata.paper_white_nits` is 200
    and :attr:`~.retro_hdr_metadata.max_nits` is 1000,
    which are RetroArch's default settings.

    :return: A new struct on each call, so it's safe to change.
    """
    return retro_display_metadata(hdr=retro_hdr_metadata(paper_white_nits=200.0, max_nits=1000.0))


class DisplayMetadataMixin(DisplayMetadataVideoDriver):
    """
    Implements :class:`.DisplayMetadataVideoDriver` with whatever display a test describes.

    Set :attr:`display_metadata` to describe the display,
    or to :obj:`None` to refuse both environment calls.

    Some fields depend on the driver, so the mixin fills them in
    and ignores what was set:

    - :attr:`~.retro_display_metadata.version` and :attr:`~.retro_display_metadata.size`,
      here and in :attr:`~.retro_display_metadata.hdr`
    - :attr:`~.retro_hdr_metadata.output_mode`, from the ``_hdr_output_mode`` property,
      which a driver that presents HDR overrides
    - :attr:`~.retro_hdr_metadata.source_formats`,
      from the HDR formats in :attr:`~.VideoDriver.supported_pixel_formats`
    - :attr:`~.retro_hdr_metadata.color_primaries`,
      :attr:`~.retro_hdr_metadata.transfer_function`,
      and :attr:`~.retro_hdr_metadata.passthrough`,
      from those two, as RetroArch does

    List it before the driver's other base classes,
    and call ``super().__init__()`` from the driver's ``__init__``.
    """

    def __init__(self) -> None:
        """Initialize the mixin with :func:`default_display_metadata`."""
        super().__init__()
        self._display_metadata: retro_display_metadata | None = default_display_metadata()

    @property
    def _hdr_output_mode(self) -> HdrOutputMode:
        """
        How the driver presents HDR.

        Override this in a driver that does.
        """
        return HdrOutputMode.OFF

    @property
    @override
    def display_metadata(self) -> retro_display_metadata | None:
        """
        A copy of what was set, with the driver's own fields filled in.

        :raises TypeError: If set to anything other than
            a :class:`.retro_display_metadata` or :obj:`None`.
        """
        if self._display_metadata is None:
            return None

        metadata = deepcopy(self._display_metadata)
        metadata.version = 1
        metadata.size = sizeof(retro_display_metadata)

        hdr = metadata.hdr  # A view into metadata, not a copy
        hdr.version = 1
        hdr.size = sizeof(retro_hdr_metadata)

        sources = HdrSourceFormat(0)
        for pixel_format, source in _HDR_SOURCE_FORMATS.items():
            if pixel_format in self.supported_pixel_formats:
                sources |= source

        mode = self._hdr_output_mode
        hdr.output_mode = mode
        hdr.source_formats = sources
        hdr.color_primaries, hdr.transfer_function = _H273_CODES[mode]
        hdr.passthrough = mode != HdrOutputMode.OFF and HdrSourceFormat.HDR10_2101010 in sources

        return metadata

    @display_metadata.setter
    def display_metadata(self, metadata: retro_display_metadata | None) -> None:
        if metadata is not None and not isinstance(metadata, retro_display_metadata):
            raise TypeError(
                f"Expected a retro_display_metadata or None, got {type(metadata).__name__}"
            )

        self._display_metadata = deepcopy(metadata)

    @property
    @override
    def hdr_metadata(self) -> retro_hdr_metadata | None:
        """:attr:`~.retro_display_metadata.hdr` from :attr:`display_metadata`."""
        metadata = self.display_metadata
        return None if metadata is None else deepcopy(metadata.hdr)


__all__ = ["DisplayMetadataMixin", "default_display_metadata"]
