"""
Pixel format, software framebuffer, and HDR and display metadata types.

Corresponds to the ``retro_pixel_format``, ``retro_framebuffer``,
``retro_hdr_metadata``, and ``retro_display_metadata`` types
in ``libretro.h``.
"""

from ctypes import (
    Structure,
    c_bool,
    c_float,
    c_int,
    c_size_t,
    c_uint,
    c_uint16,
    c_uint32,
    cast,
)
from dataclasses import dataclass
from enum import IntEnum, IntFlag
from typing import Literal

from libretro.api._utils import NullPointerToNoneMixin, deepcopy_buffer
from libretro.ctypes import CIntArg, TypedArray, TypedFunctionPointer, c_void_ptr

retro_pixel_format = c_int
RETRO_PIXEL_FORMAT_0RGB1555 = 0
RETRO_PIXEL_FORMAT_XRGB8888 = 1
RETRO_PIXEL_FORMAT_RGB565 = 2
RETRO_PIXEL_FORMAT_XRGB2101010 = 3
RETRO_PIXEL_FORMAT_HDR10_2101010 = 4
RETRO_PIXEL_FORMAT_SCRGB_RGBA16F = 5
RETRO_PIXEL_FORMAT_UNKNOWN = 0x7FFFFFFF
RETRO_MEMORY_ACCESS_WRITE = 1 << 0
RETRO_MEMORY_ACCESS_READ = 1 << 1
RETRO_MEMORY_TYPE_CACHED = 1 << 0

RETRO_HDR_SOURCE_FORMAT_HDR10_2101010 = 1 << 0
RETRO_HDR_SOURCE_FORMAT_SCRGB_RGBA16F = 1 << 1


retro_video_refresh_t = TypedFunctionPointer[
    None, [c_void_ptr, CIntArg[c_uint], CIntArg[c_uint], CIntArg[c_size_t]]
]
"""
Render a single video frame.

Registered by the :term:`frontend` and called by the :term:`core`
once per :c:func:`retro_run` to deliver a frame of pixel data.
Passing :obj:`None` (or the value of :data:`~libretro.api.video.HW_FRAME_BUFFER_VALID` for hardware rendering)
for ``data`` indicates that the frontend should reuse the previous frame.

:param data: A :class:`~libretro.ctypes.c_void_ptr` to the framebuffer.
    The pixel format is the one most recently set with
    :data:`~libretro.api.environment.RETRO_ENVIRONMENT_SET_PIXEL_FORMAT`,
    defaulting to :attr:`.PixelFormat.RGB1555`.
:param width: Width of the frame, in pixels.
:param height: Height of the frame, in pixels.
:param pitch: Length of one row in ``data``, in bytes.

.. note::
    For best performance the framebuffer should be packed
    (i.e. ``pitch == width * bytes_per_pixel``).

Corresponds to :c:type:`retro_video_refresh_t` in ``libretro.h``.
"""


class PixelFormat(IntEnum):
    """
    Pixel format for video output.

    Corresponds to :c:type:`retro_pixel_format` in ``libretro.h``.

    >>> from libretro.api.video import PixelFormat
    >>> PixelFormat.XRGB8888.bytes_per_pixel
    4
    """

    RGB1555 = RETRO_PIXEL_FORMAT_0RGB1555
    XRGB8888 = RETRO_PIXEL_FORMAT_XRGB8888
    RGB565 = RETRO_PIXEL_FORMAT_RGB565

    XRGB2101010 = RETRO_PIXEL_FORMAT_XRGB2101010
    """
    10 bits per channel, packed into 32 bits in native byte order:
    two ignored high bits, then red in bits 29-20, green in 19-10, and blue in 9-0.

    Standard-dynamic-range content, for cores that decode 10-bit sources
    and would rather not narrow them to 8 bits.
    A frontend is free to accept this format
    and then transparently down-convert it to :attr:`XRGB8888`
    when its video driver can't present a 10-bit surface,
    so a core cannot assume the whole display path is 10-bit.
    """

    HDR10_2101010 = RETRO_PIXEL_FORMAT_HDR10_2101010
    """
    HDR10: the same bit layout as :attr:`XRGB2101010`, but a different encoding.

    Samples are SMPTE ST.2084 (PQ) over Rec.2020 primaries, covering 0 to 10000 nits,
    exactly as HDR10 video does.
    Because the core chooses absolute luminance per pixel,
    highlights can sit well above SDR paper white
    while the rest of the image stays where it was.

    A frontend that accepts this format passes the samples through to an HDR10 swapchain unchanged:
    no inverse tonemap, no Rec.709 to Rec.2020 rotation, and no paper-white scaling.
    For scRGB output it instead decodes the PQ,
    rotates Rec.2020 to linear Rec.709,
    and scales to the platform's reference white, without a second creative curve.
    One that has neither path must reject the format outright,
    since silently narrowing PQ samples to SDR looks badly wrong.
    Cores should therefore keep an SDR path to fall back to.

    .. seealso::

        :attr:`.EnvironmentCall.GET_HDR_METADATA`
            The luminance the frontend treats as SDR white,
            which a core should map its ordinary output to.
    """

    SCRGB_RGBA16F = RETRO_PIXEL_FORMAT_SCRGB_RGBA16F
    """
    Linear scRGB with Rec.709 primaries and a D65 white point, as 16-bit floats.

    Each pixel is four IEEE 754 binary16 samples in memory order R, G, B, A,
    each in native byte order, so a pixel is 8 bytes and the pitch is in bytes.
    Alpha is ignored; cores should set it to 1.0.
    RGB samples must be finite,
    and negative values and values above 1.0 are valid
    and mustn't be clamped.

    RGB 1.0 is 80 cd/m², whatever the frontend's paper white and output units are,
    and there is no gamma or PQ transfer to decode.
    A core can use the paper white from
    :attr:`.EnvironmentCall.GET_HDR_METADATA` divided by 80 as its SDR white.

    A frontend that accepts this format preserves the linear values,
    and applies neither SDR expansion nor a second paper-white scale.
    One that can't must reject the format, so cores keep an SDR fallback.
    A frontend that takes it advertises :attr:`.HdrSourceFormat.SCRGB_RGBA16F`.
    """

    @property
    def bytes_per_pixel(self) -> Literal[2, 4, 8]:
        """Size of a single pixel in this format, in bytes."""
        match self:
            case self.RGB1555:
                return 2
            case self.XRGB8888:
                return 4
            case self.RGB565:
                return 2
            case self.XRGB2101010:
                return 4
            case self.HDR10_2101010:
                return 4
            case self.SCRGB_RGBA16F:
                return 8
            case _:
                raise ValueError(f"Unknown pixel format: {self}")

    @property
    def pixel_typecode(self) -> Literal["H", "L", "Q"]:
        """Typecode for this pixel format, suitable for use with :mod:`array` or :mod:`struct`."""
        match self:
            case self.RGB1555:
                return "H"
            case self.XRGB8888:
                return "L"
            case self.RGB565:
                return "H"
            case self.XRGB2101010:
                return "L"
            case self.HDR10_2101010:
                return "L"
            case self.SCRGB_RGBA16F:
                return "Q"
            case _:
                raise ValueError(f"Unknown pixel format: {self}")


class HdrExpandGamut(IntEnum):
    """
    How the frontend widens the colour gamut of SDR content when presenting HDR.

    Only meaningful alongside :attr:`.PixelFormat.HDR10_2101010`.
    A core emitting that format performs its own Rec.709 to Rec.2020 rotation,
    and has to make the same choice the frontend makes for SDR content;
    otherwise a scene changes saturation
    when the user switches the core between an SDR format and HDR10.

    .. note::
        ``libretro.h`` documents these values in prose without naming them,
        so this enumeration is a libretro.py convenience
        rather than a mirror of a C type.

    .. seealso::

        :attr:`.retro_hdr_metadata.expand_gamut`
            The field that reports this setting.

    >>> from libretro.api import HdrExpandGamut
    >>> HdrExpandGamut.ACCURATE
    <HdrExpandGamut.ACCURATE: 0>
    """

    ACCURATE = 0
    """A faithful Rec.709 to Rec.2020 conversion, with no boost."""

    EXPANDED = 1
    """Rec.709 mapped into a slightly wider space than it started in."""

    WIDE = 2
    """Rec.709 mapped into DCI-P3."""

    SUPER = 3
    """
    No rotation at all.

    Values stay in Rec.709, and the boost comes from the display
    interpreting them as Rec.2020.
    """


class HdrOutputMode(IntEnum):
    """
    Which HDR output path the frontend is presenting through.

    Only meaningful alongside :attr:`.PixelFormat.HDR10_2101010`.
    Both output modes accept the same PQ Rec.2020 frame
    but do not treat its primaries identically,
    so a core that encodes its own gamut has to know which one it is feeding.

    .. note::
        ``libretro.h`` documents these values in prose without naming them,
        so this enumeration is a libretro.py convenience
        rather than a mirror of a C type.

    .. seealso::

        :attr:`.retro_hdr_metadata.output_mode`
            The field that reports this setting.

    >>> from libretro.api import HdrOutputMode
    >>> HdrOutputMode.SCRGB
    <HdrOutputMode.SCRGB: 2>
    """

    OFF = 0
    """HDR output is disabled."""

    HDR10 = 1
    """A PQ Rec.2020 swapchain, which presents the core's samples unchanged."""

    SCRGB = 2
    """
    A linear FP16 Rec.709 swapchain.

    The frontend applies a Rec.2020 to Rec.709 rotation to the decoded samples,
    so a core that has already chosen its own gamut must compensate for it here.
    """


class HdrSourceFormat(IntFlag):
    """
    The pixel formats that the frontend takes natively as HDR input.

    Corresponds to the ``RETRO_HDR_SOURCE_FORMAT_*`` constants in ``libretro.h``.
    These are independent of the output mode and of the display's bit depth.
    A core ignores bits it doesn't know.

    .. seealso::

        :attr:`.retro_hdr_metadata.source_formats`
            The field that reports these formats.
    """

    HDR10_2101010 = RETRO_HDR_SOURCE_FORMAT_HDR10_2101010
    """:attr:`.PixelFormat.HDR10_2101010` input."""

    SCRGB_RGBA16F = RETRO_HDR_SOURCE_FORMAT_SCRGB_RGBA16F
    """
    :attr:`.PixelFormat.SCRGB_RGBA16F` input.

    A frontend doesn't advertise this just because it has an FP16 output framebuffer.
    """


class HdrTonemapOperator(IntEnum):
    """
    The tonemapping curve that the frontend applies to HDR output.

    .. note::
        ``libretro.h`` documents these values in prose without naming them,
        so this enumeration is a libretro.py convenience
        rather than a mirror of a C type.

    .. seealso::

        :attr:`.retro_hdr_metadata.tonemap_operator`
            The field that reports this setting.
    """

    RATIONAL = 0
    """The full-spectrum rational operator. No other operator is implemented."""


class DisplayEotf(IntFlag):
    """
    The transfer functions that a display supports.

    .. note::
        ``libretro.h`` documents these bits in prose without naming them,
        so this enumeration is a libretro.py convenience
        rather than a mirror of a C type.

    .. seealso::

        :attr:`.retro_display_color_caps.supported_eotf_mask`
            The field that reports these transfer functions.
    """

    SDR = 1 << 0
    """Standard dynamic range (a gamma curve)."""

    PQ = 1 << 1
    """SMPTE ST.2084 perceptual quantizer."""

    HLG = 1 << 2
    """Hybrid log-gamma."""


class DisplayCapabilitySource(IntEnum):
    """
    Where a :class:`retro_display_color_caps` got its values.

    .. note::
        ``libretro.h`` documents these values in prose without naming them,
        so this enumeration is a libretro.py convenience
        rather than a mirror of a C type.

    .. seealso::

        :attr:`.retro_display_color_caps.capability_source`
            The field that reports this source.
    """

    UNKNOWN = 0
    """Unknown."""

    USER = 1
    """The user entered them."""

    EDID = 2
    """The display's EDID or CTA extension block."""

    PLATFORM = 3
    """A platform API."""


@dataclass(init=False, slots=True)
class retro_hdr_metadata(Structure):
    """
    The frontend's HDR presentation contract.

    Corresponds to :c:type:`retro_hdr_metadata` in ``libretro.h``.

    The caller zeroes the struct and sets :attr:`version` to 1
    and :attr:`size` to its size before asking.
    The frontend refuses unknown versions and undersized buffers without modifying them,
    and leaves the bytes of a larger buffer beyond the version 1 layout untouched.
    A core asks again after presentation or settings change.
    It replaces the experimental environment calls 88 to 92, whose numbers aren't reused.

    .. seealso:: :attr:`.EnvironmentCall.GET_HDR_METADATA`
    """

    version: int
    """The version of this struct; the caller sets it to 1."""

    size: int
    """The size of this struct in bytes; the caller sets it."""

    output_mode: HdrOutputMode
    """
    The HDR output path:
    :attr:`~.HdrOutputMode.OFF` is SDR or no active output,
    :attr:`~.HdrOutputMode.HDR10` is PQ Rec.2020,
    and :attr:`~.HdrOutputMode.SCRGB` is linear Rec.709.
    """

    source_formats: HdrSourceFormat
    """
    The formats the frontend takes natively as HDR input; zero means none are known.

    Before video initialization this reports the configured capability,
    and :attr:`.EnvironmentCall.SET_PIXEL_FORMAT` must still accept the requested format.
    """

    paper_white_nits: float
    """The luminance the frontend treats as SDR white, in nits."""

    max_nits: float
    """The frontend's effective target peak luminance, in nits, including a display-peak override."""

    min_nits: float
    """The frontend's target minimum luminance, in nits."""

    expand_gamut: HdrExpandGamut
    """How the frontend widens the gamut of SDR content."""

    max_cll: float
    """
    Maximum content light level, in nits; zero when unknown.

    The frontend never infers it from the peak.
    """

    max_fall: float
    """
    Maximum frame-average light level, in nits; zero when unknown.

    The frontend never infers it from the peak.
    """

    color_primaries: int
    """An ITU-T H.273 color primaries code; zero when unspecified."""

    transfer_function: int
    """An ITU-T H.273 transfer characteristics code; zero when unspecified. Linear is 8, PQ is 16."""

    passthrough: bool
    """
    Whether accepted :attr:`.PixelFormat.HDR10_2101010` input skips the frontend's processing:
    no creative curve, paper-white scale, or SDR gamut expansion.

    Converting PQ to linear and converting the gamut is still required for scRGB output.
    It doesn't override the existing contract of a shader preset.
    """

    tonemap_operator: HdrTonemapOperator
    """The tonemapping curve."""

    reserved: TypedArray[c_uint32]
    """Reserved for future use."""

    _fields_ = (
        ("version", c_uint),
        ("size", c_uint),
        ("output_mode", c_uint),
        ("source_formats", c_uint32),
        ("paper_white_nits", c_float),
        ("max_nits", c_float),
        ("min_nits", c_float),
        ("expand_gamut", c_uint),
        ("max_cll", c_float),
        ("max_fall", c_float),
        ("color_primaries", c_uint),
        ("transfer_function", c_uint),
        ("passthrough", c_bool),
        ("tonemap_operator", c_uint),
        ("reserved", c_uint32 * 8),
    )

    def __deepcopy__(self, _):
        """
        Return a copy of this struct.

        Intended for use with :func:`copy.deepcopy`.
        """
        return retro_hdr_metadata(
            self.version,
            self.size,
            self.output_mode,
            self.source_formats,
            self.paper_white_nits,
            self.max_nits,
            self.min_nits,
            self.expand_gamut,
            self.max_cll,
            self.max_fall,
            self.color_primaries,
            self.transfer_function,
            self.passthrough,
            self.tonemap_operator,
            self.reserved,
        )


@dataclass(init=False, slots=True)
class retro_display_geometry(Structure):
    """
    The size and refresh rate of the display.

    Corresponds to :c:type:`retro_display_geometry` in ``libretro.h``.
    Every field is zero when unknown.
    """

    native_width: int
    """Width of the display's native mode, in pixels."""

    native_height: int
    """Height of the display's native mode, in pixels."""

    width_mm: int
    """Physical width of the display, in millimeters."""

    height_mm: int
    """Physical height of the display, in millimeters."""

    refresh_min_mHz: int
    """Lowest refresh rate that the display supports, in millihertz."""

    refresh_max_mHz: int
    """Highest refresh rate that the display supports, in millihertz."""

    _fields_ = (
        ("native_width", c_uint),
        ("native_height", c_uint),
        ("width_mm", c_uint),
        ("height_mm", c_uint),
        ("refresh_min_mHz", c_uint),
        ("refresh_max_mHz", c_uint),
    )

    def __deepcopy__(self, _):
        """
        Return a copy of this struct.

        Intended for use with :func:`copy.deepcopy`.
        """
        return retro_display_geometry(
            self.native_width,
            self.native_height,
            self.width_mm,
            self.height_mm,
            self.refresh_min_mHz,
            self.refresh_max_mHz,
        )


@dataclass(init=False, slots=True)
class retro_display_color_caps(Structure):
    """
    What the display can show, when the frontend knows.

    Corresponds to :c:type:`retro_display_color_caps` in ``libretro.h``.
    Every field is zero when unknown.
    """

    peak_nits: float
    """Peak luminance, in nits."""

    min_nits: float
    """Minimum luminance (the black level), in nits."""

    max_frame_avg_nits: float
    """Maximum luminance averaged over a whole frame, in nits."""

    primaries_xy: TypedArray[c_uint16]
    """
    CIE xy chromaticities multiplied by 10000, in the order
    red x, red y, green x, green y, blue x, blue y, white x, white y.

    All zero means unknown.
    """

    supported_eotf_mask: DisplayEotf
    """The transfer functions that the display supports."""

    edid_gamma_x100: int
    """The display's gamma multiplied by 100."""

    capability_source: DisplayCapabilitySource
    """Where these values came from."""

    _fields_ = (
        ("peak_nits", c_float),
        ("min_nits", c_float),
        ("max_frame_avg_nits", c_float),
        ("primaries_xy", c_uint16 * 8),
        ("supported_eotf_mask", c_uint),
        ("edid_gamma_x100", c_uint),
        ("capability_source", c_uint),
    )

    def __deepcopy__(self, _):
        """
        Return a copy of this struct.

        Intended for use with :func:`copy.deepcopy`.
        """
        return retro_display_color_caps(
            self.peak_nits,
            self.min_nits,
            self.max_frame_avg_nits,
            self.primaries_xy,
            self.supported_eotf_mask,
            self.edid_gamma_x100,
            self.capability_source,
        )


@dataclass(init=False, slots=True)
class retro_display_metadata(Structure):
    """
    The presentation state and optional capabilities of the display.

    Corresponds to :c:type:`retro_display_metadata` in ``libretro.h``.

    The caller sets :attr:`version` to 1 and :attr:`size` to the struct's size, as for :class:`retro_hdr_metadata`.
    The frontend fills :attr:`hdr` itself.
    It exposes no raw EDID and no display identity.

    .. seealso:: :attr:`.EnvironmentCall.GET_DISPLAY_METADATA`
    """

    version: int
    """The version of this struct; the caller sets it to 1."""

    size: int
    """The size of this struct in bytes; the caller sets it."""

    geo: retro_display_geometry
    """The display's size and refresh rate."""

    hdr: retro_hdr_metadata
    """
    The frontend's HDR presentation, as :attr:`.EnvironmentCall.GET_HDR_METADATA` reports it.

    It describes what the frontend presents, not what the panel can do.
    """

    caps: retro_display_color_caps
    """What the display can show."""

    _fields_ = (
        ("version", c_uint),
        ("size", c_uint),
        ("geo", retro_display_geometry),
        ("hdr", retro_hdr_metadata),
        ("caps", retro_display_color_caps),
    )

    def __deepcopy__(self, _):
        """
        Return a copy of this struct, including its nested structs.

        Intended for use with :func:`copy.deepcopy`.
        """
        return retro_display_metadata(self.version, self.size, self.geo, self.hdr, self.caps)


class MemoryAccess(IntFlag):
    """
    Flags describing allowed memory access for a framebuffer.

    Corresponds to the ``RETRO_MEMORY_ACCESS_*`` constants in ``libretro.h``.
    """

    NONE = 0
    WRITE = RETRO_MEMORY_ACCESS_WRITE
    READ = RETRO_MEMORY_ACCESS_READ


class MemoryType(IntFlag):
    """
    Flags describing the type of memory behind a framebuffer.

    Corresponds to the ``RETRO_MEMORY_TYPE_*`` constants in ``libretro.h``.
    """

    NONE = 0
    CACHED = RETRO_MEMORY_TYPE_CACHED


@dataclass(init=False, slots=True)
class retro_framebuffer(Structure, NullPointerToNoneMixin):
    """
    Corresponds to :c:type:`retro_framebuffer` in ``libretro.h``.

    Describes a framebuffer obtained from the frontend.

    >>> from libretro.api.video import retro_framebuffer
    >>> fb = retro_framebuffer()
    >>> fb.data is None
    True
    """

    data: c_void_ptr | None
    """Pointer to the framebuffer's pixel data."""
    width: int
    """Width of the framebuffer in pixels."""
    height: int
    """Height of the framebuffer in pixels."""
    pitch: int
    """Number of bytes per row."""
    format: PixelFormat
    """Pixel format of the framebuffer."""
    access_flags: MemoryAccess
    """Allowed memory access flags."""
    memory_flags: MemoryType
    """Memory type flags."""

    _fields_ = (
        ("data", c_void_ptr),
        ("width", c_uint),
        ("height", c_uint),
        ("pitch", c_size_t),
        ("format", retro_pixel_format),
        ("access_flags", c_uint),
        ("memory_flags", c_uint),
    )

    def __deepcopy__(self, _):
        """
        Create a deep copy of this framebuffer, including the pixel data.
        Intended for use by :func:`copy.deepcopy`.
        """
        data = deepcopy_buffer(self.data, self.height * self.pitch)
        return retro_framebuffer(
            cast(data, c_void_ptr) if data else None,
            self.width,
            self.height,
            self.pitch,
            self.format,
            self.access_flags,
            self.memory_flags,
        )


__all__ = [
    "retro_video_refresh_t",
    "PixelFormat",
    "MemoryAccess",
    "MemoryType",
    "retro_framebuffer",
    "retro_pixel_format",
    "HdrExpandGamut",
    "HdrOutputMode",
    "HdrSourceFormat",
    "HdrTonemapOperator",
    "DisplayEotf",
    "DisplayCapabilitySource",
    "retro_hdr_metadata",
    "retro_display_geometry",
    "retro_display_color_caps",
    "retro_display_metadata",
]
