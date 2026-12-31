"""
Driver protocols and implementations for video output and rendering.

Includes a software fallback and optional hardware-accelerated backends.

.. seealso::

    :mod:`libretro.api.video`
        The matching :mod:`ctypes` types and callback definitions.
"""

import typing as _typing

from .display import *
from .driver import *
from .mixins import *
from .multi import *
from .opengl import *
from .software import *
from .views import *
from .vulkan import *

if not _typing.TYPE_CHECKING:
    # Star imports skip opengl's and vulkan's lazy names, so forward them

    def __getattr__(name: str):
        """Import :class:`.ModernGlVideoDriver` or :class:`.VulkanVideoDriver` on first access."""
        if name == "ModernGlVideoDriver":
            from . import opengl

            return getattr(opengl, name)

        if name == "VulkanVideoDriver":
            from . import vulkan

            return getattr(vulkan, name)

        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
