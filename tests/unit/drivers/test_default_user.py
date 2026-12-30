"""Unit tests for :mod:`libretro.drivers.user.default`."""

from __future__ import annotations

from libretro.drivers import DefaultUserDriver


def test_constructor_accepts_no_language() -> None:
    driver = DefaultUserDriver(language=None)

    assert driver.language is None


def test_language_setter_accepts_none() -> None:
    driver = DefaultUserDriver()

    driver.language = None

    assert driver.language is None
