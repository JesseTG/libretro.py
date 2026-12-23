"""
Vulkan-backed :class:`.VideoDriver` implementation.

Imports :mod:`vulkan` on first access to the driver,
so programs that never use Vulkan never load it or a Vulkan loader,
and the rest of :mod:`libretro.drivers.video`
remains usable when they're not installed.
(The :mod:`vulkan` package loads the Vulkan loader at import time,
which raises :class:`OSError` when no loader is available.)

.. seealso::

    :mod:`libretro.api.video.vulkan`
        The :mod:`ctypes` types from ``libretro_vulkan.h`` this driver implements.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .driver import VulkanVideoDriver as VulkanVideoDriver

    __all__ = ["VulkanVideoDriver"]
else:
    # Empty so that ``from .vulkan import *`` in the parent package
    # neither imports the driver nor re-exports this package's ``driver`` submodule,
    # which would shadow ``libretro.drivers.video.driver``
    __all__ = []

    def __getattr__(name: str):
        """Import :class:`.VulkanVideoDriver` on first access."""
        if name == "VulkanVideoDriver":
            try:
                from .driver import VulkanVideoDriver
            except (ImportError, OSError) as e:  # vulkan or its loader is missing
                raise AttributeError(f"module {__name__!r} has no attribute {name!r}") from e

            return VulkanVideoDriver

        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
