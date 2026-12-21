"""Pytest configuration for the doctests in ``src``."""

from importlib import import_module

collect_ignore_glob: list[str] = []

try:
    import_module("vulkan")
except (ImportError, OSError):  # The vulkan package loads the Vulkan loader on import
    # The Vulkan driver's modules can't be imported either
    collect_ignore_glob.append("libretro/drivers/video/vulkan/*.py")
