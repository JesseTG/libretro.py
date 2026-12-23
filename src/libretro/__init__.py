"""A Pythonic libretro frontend intended for testing cores."""

import typing as _typing

from .api import *
from .core import *
from .drivers import *
from .error import *
from .session import *

if not _typing.TYPE_CHECKING:
    # Star imports skip the drivers' lazy names, so forward them

    def __getattr__(name: str):
        """Import :class:`.ModernGlVideoDriver` or :class:`.VulkanVideoDriver` on first access."""
        if name == "ModernGlVideoDriver":
            from .drivers.video import opengl

            return getattr(opengl, name)

        if name == "VulkanVideoDriver":
            from .drivers.video import vulkan

            return getattr(vulkan, name)

        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
