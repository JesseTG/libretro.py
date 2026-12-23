"""
Unit tests for when :mod:`libretro` loads :class:`.VulkanVideoDriver`,
and what it does where it can't.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest


def _run(*lines: str) -> None:
    subprocess.run([sys.executable, "-c", "\n".join(lines)], check=True)


@pytest.mark.vulkan
def test_every_package_exports_the_same_driver() -> None:
    import libretro
    import libretro.drivers
    import libretro.drivers.video
    from libretro.drivers.video.vulkan import VulkanVideoDriver

    assert libretro.VulkanVideoDriver is VulkanVideoDriver
    assert libretro.drivers.VulkanVideoDriver is VulkanVideoDriver
    assert libretro.drivers.video.VulkanVideoDriver is VulkanVideoDriver


@pytest.mark.vulkan
def test_vulkan_loads_when_a_core_needs_it() -> None:
    _run(
        "import sys",
        "from libretro import DEFAULT_DRIVER_MAP, HardwareContext",
        "assert 'vulkan' not in sys.modules",
        "DEFAULT_DRIVER_MAP[HardwareContext.VULKAN]()",
        "assert 'vulkan' in sys.modules",
    )


def test_libretro_imports_without_vulkan() -> None:
    _run(
        "import sys",
        "sys.modules['vulkan'] = None",  # Makes any import of vulkan raise ImportError
        "import libretro",
        "assert not hasattr(libretro, 'VulkanVideoDriver')",
        "assert libretro.HardwareContext.VULKAN not in libretro.DEFAULT_DRIVER_MAP",
    )


def test_vulkan_is_refused_without_a_loader(tmp_path: Path) -> None:
    # Stands in for the vulkan package, which loads the loader as it's imported
    (tmp_path / "vulkan.py").write_text("raise OSError('no Vulkan loader')\n")
    _run(
        "import sys",
        f"sys.path.insert(0, {str(tmp_path)!r})",
        "import libretro",
        "assert not hasattr(libretro, 'VulkanVideoDriver')",
        "driver = libretro.MultiVideoDriver()",
        "interface = libretro.ContextNegotiationInterfaceType.VULKAN",
        "assert driver.context_negotiation_version(interface) is None",
        "context = libretro.HardwareContext.VULKAN",
        "try:",
        "    driver.set_context(libretro.retro_hw_render_callback(context_type=context))",
        "except libretro.UnsupportedContextError as e:",
        "    assert 'no Vulkan loader' in str(e)",
        "else:",
        "    raise AssertionError('Vulkan was accepted')",
    )
