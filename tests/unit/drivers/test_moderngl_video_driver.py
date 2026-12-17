"""
Unit tests for :class:`.ModernGlVideoDriver`'s version knobs, deferred import, and cleanup.

None of these create an OpenGL context;
they only exercise the negotiation in :meth:`.ModernGlVideoDriver.set_context`,
when :mod:`libretro` loads the driver,
and collecting a driver whose ``__init__`` failed.
"""

from __future__ import annotations

import gc
import subprocess
import sys
from typing import TYPE_CHECKING

import pytest

from libretro.api.video import HardwareContext, retro_hw_render_callback
from libretro.drivers.video.driver import UnsupportedContextError

if TYPE_CHECKING:
    from libretro.drivers.video.opengl.moderngl import ModernGlVideoDriver
else:
    pytest.importorskip("moderngl")
    ModernGlVideoDriver = pytest.importorskip(
        "libretro.drivers.video.opengl.moderngl"
    ).ModernGlVideoDriver


def _core_request(major: int, minor: int) -> retro_hw_render_callback:
    return retro_hw_render_callback(
        context_type=HardwareContext.OPENGL_CORE,
        version_major=major,
        version_minor=minor,
    )


def test_no_cap_accepts_any_core_version() -> None:
    driver = ModernGlVideoDriver()
    driver.set_context(_core_request(4, 6))
    assert driver.max_gl_version is None


@pytest.mark.parametrize("cap", [(3, 3), (4, 0), (4, 6)])
def test_cap_at_or_above_the_request_accepts_it(cap: tuple[int, int]) -> None:
    driver = ModernGlVideoDriver(max_gl_version=cap)
    driver.set_context(_core_request(3, 3))
    assert driver.max_gl_version == cap


@pytest.mark.parametrize("cap", [(3, 2), (2, 1)])
def test_cap_below_the_request_refuses_it(cap: tuple[int, int]) -> None:
    driver = ModernGlVideoDriver(max_gl_version=cap)
    with pytest.raises(UnsupportedContextError, match="3.3"):
        driver.set_context(_core_request(3, 3))


def test_cap_compares_minor_versions_within_a_major() -> None:
    driver = ModernGlVideoDriver(max_gl_version=(4, 1))
    driver.set_context(_core_request(4, 1))
    with pytest.raises(UnsupportedContextError):
        driver.set_context(_core_request(4, 3))


@pytest.mark.parametrize("context_type", [HardwareContext.NONE, HardwareContext.OPENGL])
def test_cap_ignores_context_types_without_a_version(context_type: HardwareContext) -> None:
    driver = ModernGlVideoDriver(max_gl_version=(3, 2))
    driver.set_context(
        retro_hw_render_callback(context_type=context_type, version_major=4, version_minor=6)
    )


def test_forced_version_does_not_refuse_the_request() -> None:
    driver = ModernGlVideoDriver(gl_version=(4, 1))
    driver.set_context(_core_request(4, 3))
    assert driver.gl_version == (4, 1)


def test_no_context_before_reinit() -> None:
    assert ModernGlVideoDriver().context is None


@pytest.mark.parametrize("bad", [(3,), (3, 3, 3), 33, "3.3", (3.0, 3)])
def test_malformed_versions_are_rejected(bad: object) -> None:
    with pytest.raises(TypeError):
        ModernGlVideoDriver(max_gl_version=bad)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        ModernGlVideoDriver(gl_version=bad)  # type: ignore[arg-type]


@pytest.mark.parametrize("bad", [(-1, 0), (3, -2)])
def test_negative_versions_are_rejected(bad: tuple[int, int]) -> None:
    with pytest.raises(ValueError, match="non-negative"):
        ModernGlVideoDriver(max_gl_version=bad)
    with pytest.raises(ValueError, match="non-negative"):
        ModernGlVideoDriver(gl_version=bad)


def test_a_driver_that_failed_to_initialize_is_collected_quietly(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Regression test: ``__del__`` raised :class:`AttributeError`
    for a driver whose ``__init__`` raised before setting its attributes.
    """
    unraisable: list[sys.UnraisableHookArgs] = []
    monkeypatch.setattr(sys, "unraisablehook", unraisable.append)

    with pytest.raises(ValueError):
        ModernGlVideoDriver(max_gl_version=(-1, 0))

    gc.collect()
    assert not unraisable, f"__del__ raised {unraisable[0].exc_value!r}"


def test_every_package_exports_the_same_driver() -> None:
    import libretro
    import libretro.drivers
    import libretro.drivers.video
    import libretro.drivers.video.opengl

    assert libretro.ModernGlVideoDriver is ModernGlVideoDriver
    assert libretro.drivers.ModernGlVideoDriver is ModernGlVideoDriver
    assert libretro.drivers.video.ModernGlVideoDriver is ModernGlVideoDriver
    assert libretro.drivers.video.opengl.ModernGlVideoDriver is ModernGlVideoDriver


def test_opengl_loads_when_a_core_needs_it() -> None:
    code = "\n".join(
        [
            "import sys",
            "from libretro import DEFAULT_DRIVER_MAP, HardwareContext",
            "assert not {'moderngl', 'OpenGL', 'moderngl_window'} & sys.modules.keys()",
            "DEFAULT_DRIVER_MAP[HardwareContext.OPENGL_CORE]()",
            "assert {'moderngl', 'OpenGL'} <= sys.modules.keys()",
            "assert 'moderngl_window' not in sys.modules",  # Only windows need it
        ]
    )
    subprocess.run([sys.executable, "-c", code], check=True)


def test_libretro_imports_without_moderngl() -> None:
    code = "\n".join(
        [
            "import sys",
            "sys.modules['moderngl'] = None",  # Makes any import of moderngl raise ImportError
            "import libretro",
            "assert not hasattr(libretro, 'ModernGlVideoDriver')",
            "assert libretro.HardwareContext.OPENGL_CORE not in libretro.DEFAULT_DRIVER_MAP",
        ]
    )
    subprocess.run([sys.executable, "-c", code], check=True)
