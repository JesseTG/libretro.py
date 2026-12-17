"""
Pytest fixtures and configuration shared by every integration test.

A core's global C state lasts as long as its process,
because :mod:`ctypes` never unloads a shared library.
``pytest-isolated`` therefore runs this package's tests in subprocesses,
grouped as :func:`pytest_itemcollected` describes.
Starting a subprocess takes far longer than running a test,
so tests share one where they can.

Integration tests follow a single pattern: load a real compiled sample
core, wire it to the libretro.py drivers under test through a
:class:`~libretro.session.Session`, run a few frames, then assert on what
the drivers observed. libretro.py *is* the mock, so nothing here is faked.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from libretro.core import Core


def pytest_itemcollected(item: pytest.Item) -> None:
    """
    Run each module in its own subprocess, and each OpenGL test in one of its own.

    Pytest only calls this for tests in this package.
    To give another test its own subprocess, mark it with ``@pytest.mark.isolated``.
    """
    if item.get_closest_marker("opengl"):
        # When a ModernGlVideoDriver is garbage-collected,
        # any other one in the same process loses its OpenGL context.
        item.add_marker(pytest.mark.isolated)
    else:
        item.add_marker(pytest.mark.isolated(group=item.path.stem))


type SampleCoreLoader = Callable[[str, str], "Core"]


@pytest.fixture
def load_core() -> SampleCoreLoader:
    """
    Return a loader that resolves a bundled sample core by ``(category, name)``.

    The loader skips the test (rather than failing) when the sample core
    isn't bundled on the running platform — for example, the OpenGL cores
    on a headless Windows MSVC build, or every core on the
    ``py3-none-any`` fallback wheel.
    """

    def _load(category: str, name: str) -> Core:
        module = pytest.importorskip(f"libretro.samples.{category}")
        try:
            return getattr(module, name)
        except ImportError as exc:
            pytest.skip(f"Sample core libretro.samples.{category}.{name} unavailable: {exc}")

    return _load
