"""
Unit tests for :class:`.DisplayMetadataMixin`
and the display metadata of the built-in video drivers.
"""

from __future__ import annotations

from collections.abc import Callable, Set
from ctypes import sizeof
from typing import Any, cast, override

import pytest

from libretro.api import (
    HdrOutputMode,
    HdrSourceFormat,
    PixelFormat,
    retro_display_color_caps,
    retro_display_geometry,
    retro_display_metadata,
    retro_hdr_metadata,
)
from libretro.drivers import (
    DisplayMetadataMixin,
    DisplayMetadataVideoDriver,
    default_display_metadata,
)

from .video_stand_ins import Make, PlainVideoDriver, each_driver

ALL_FORMATS = frozenset(PixelFormat)
HDR10 = HdrSourceFormat.HDR10_2101010
SCRGB = HdrSourceFormat.SCRGB_RGBA16F


class _Driver(DisplayMetadataMixin, PlainVideoDriver):
    """A driver with the mixin, that takes the given formats and presents as told."""

    def __init__(
        self, formats: Set[PixelFormat] = ALL_FORMATS, mode: HdrOutputMode = HdrOutputMode.OFF
    ) -> None:
        super().__init__()
        self._formats = formats
        self._mode = mode

    @property
    @override
    def supported_pixel_formats(self) -> Set[PixelFormat]:
        return self._formats

    @property
    @override
    def _hdr_output_mode(self) -> HdrOutputMode:
        return self._mode


def _display() -> retro_display_metadata:
    """Return a display with something in every group, and wrong values in the driver's fields."""
    return retro_display_metadata(
        version=9,
        size=9,
        geo=retro_display_geometry(1920, 1080, 527, 296, 48000, 144000),
        hdr=retro_hdr_metadata(
            version=9,
            size=9,
            output_mode=HdrOutputMode.SCRGB,
            source_formats=HDR10 | SCRGB,
            paper_white_nits=300,
            max_nits=600,
            color_primaries=1,
            transfer_function=8,
            passthrough=True,
        ),
        caps=retro_display_color_caps(peak_nits=600),
    )


def _get(video: DisplayMetadataVideoDriver) -> retro_display_metadata:
    metadata = video.display_metadata
    assert metadata is not None
    return metadata


def test_the_default_is_default_display_metadata() -> None:
    expected = default_display_metadata()
    expected.version, expected.size = 1, sizeof(retro_display_metadata)
    expected.hdr.version, expected.hdr.size = 1, sizeof(retro_hdr_metadata)

    assert bytes(_get(_Driver(formats=frozenset()))) == bytes(expected)
    assert (expected.hdr.paper_white_nits, expected.hdr.max_nits) == (200, 1000)


def test_default_display_metadata_is_new_each_time() -> None:
    default_display_metadata().hdr.max_nits = 1
    assert default_display_metadata().hdr.max_nits == 1000


@pytest.mark.parametrize(
    ("formats", "sources"),
    [
        pytest.param(ALL_FORMATS, HDR10 | SCRGB, id="all"),
        pytest.param({PixelFormat.XRGB8888, PixelFormat.XRGB2101010}, 0, id="sdr"),
        pytest.param({PixelFormat.HDR10_2101010}, HDR10, id="hdr10"),
        pytest.param({PixelFormat.SCRGB_RGBA16F}, SCRGB, id="scrgb"),
    ],
)
def test_source_formats_are_the_supported_hdr_formats(
    formats: Set[PixelFormat], sources: int
) -> None:
    assert _get(_Driver(formats)).hdr.source_formats == sources


@pytest.mark.parametrize(
    ("mode", "formats", "expected"),
    [
        pytest.param(HdrOutputMode.OFF, ALL_FORMATS, (0, 0, False), id="off"),
        pytest.param(HdrOutputMode.HDR10, ALL_FORMATS, (9, 16, True), id="hdr10"),
        pytest.param(
            HdrOutputMode.HDR10,
            {PixelFormat.SCRGB_RGBA16F},
            (9, 16, False),
            id="hdr10-without-hdr10-input",
        ),
        pytest.param(HdrOutputMode.SCRGB, ALL_FORMATS, (1, 8, True), id="scrgb"),
        pytest.param(
            HdrOutputMode.SCRGB,
            {PixelFormat.XRGB8888},
            (1, 8, False),
            id="scrgb-without-hdr10-input",
        ),
    ],
)
def test_hdr_fields_follow_the_output_mode(
    mode: HdrOutputMode, formats: Set[PixelFormat], expected: tuple[int, int, bool]
) -> None:
    hdr = _get(_Driver(formats, mode)).hdr
    assert hdr.output_mode == mode
    assert (hdr.color_primaries, hdr.transfer_function, hdr.passthrough) == expected


def test_the_drivers_fields_replace_what_was_set() -> None:
    driver = _Driver(formats={PixelFormat.XRGB8888})
    driver.display_metadata = _display()

    got = _get(driver)
    assert (got.version, got.size) == (1, sizeof(retro_display_metadata))
    assert (got.hdr.version, got.hdr.size) == (1, sizeof(retro_hdr_metadata))
    assert (got.hdr.output_mode, got.hdr.source_formats) == (HdrOutputMode.OFF, 0)
    assert (got.hdr.color_primaries, got.hdr.transfer_function, got.hdr.passthrough) == (
        0,
        0,
        False,
    )

    # The rest is the test's
    assert (got.hdr.paper_white_nits, got.hdr.max_nits) == (300, 600)
    assert bytes(got.geo) == bytes(_display().geo)
    assert bytes(got.caps) == bytes(_display().caps)


def test_getting_and_setting_copy() -> None:
    driver = _Driver()
    display = _display()
    driver.display_metadata = display
    display.geo.native_width = 1
    _get(driver).geo.native_width = 2

    assert _get(driver).geo.native_width == 1920


def test_hdr_metadata_is_the_displays_hdr() -> None:
    driver = _Driver(mode=HdrOutputMode.HDR10)
    driver.display_metadata = _display()
    hdr = driver.hdr_metadata

    assert hdr is not None
    assert bytes(hdr) == bytes(_get(driver).hdr)


def test_none_turns_both_off() -> None:
    driver = _Driver()
    driver.display_metadata = None

    assert driver.display_metadata is None
    assert driver.hdr_metadata is None


@pytest.mark.parametrize("bad", [retro_hdr_metadata(), 1])
def test_display_metadata_must_be_display_metadata(bad: object) -> None:
    with pytest.raises(TypeError):
        _Driver().display_metadata = cast(Any, bad)


@each_driver
def test_built_in_drivers_report_sdr(make: Make) -> None:
    driver = make(display_metadata=_display())
    assert isinstance(driver, DisplayMetadataVideoDriver)

    hdr = _get(driver).hdr
    assert (hdr.output_mode, hdr.source_formats, hdr.passthrough) == (HdrOutputMode.OFF, 0, False)
    assert (hdr.paper_white_nits, hdr.max_nits) == (300, 600)


@pytest.mark.parametrize(
    ("kwargs", "width"),
    [
        pytest.param(dict[str, object](), 0, id="default"),
        pytest.param({"display_metadata": _display()}, 1920, id="struct"),
        pytest.param({"display_metadata": _display}, 1920, id="function"),
    ],
)
@each_driver
def test_built_in_drivers_take_display_metadata(
    make: Make, kwargs: dict[str, object], width: int
) -> None:
    driver = make(**kwargs)
    assert isinstance(driver, DisplayMetadataVideoDriver)
    assert _get(driver).geo.native_width == width


@each_driver
def test_built_in_drivers_may_have_no_display(make: Make) -> None:
    driver = make(display_metadata=None)
    assert isinstance(driver, DisplayMetadataVideoDriver)
    assert driver.display_metadata is None
    assert driver.hdr_metadata is None


@pytest.mark.parametrize("bad", [1, lambda: retro_hdr_metadata()], ids=["int", "wrong-function"])
@each_driver
def test_built_in_drivers_reject_other_arguments(
    make: Make, bad: int | Callable[[], retro_hdr_metadata]
) -> None:
    with pytest.raises(TypeError):
        make(display_metadata=bad)
