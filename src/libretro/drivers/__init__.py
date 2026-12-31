"""
Implementations of a subset of the libretro interface.

Most drivers are implemented as :class:`~typing.Protocol` classes to simplify their implementation
or provide helper methods for common functionality.
However, any type can be used in place of a driver
so long as it implements the necessary methods.
"""

import typing as _typing

from .audio import *
from .calendar import *
from .camera import *
from .content import *
from .disk import *
from .environment import *
from .input import *
from .led import *
from .location import *
from .log import *
from .message import *
from .microphone import *
from .midi import *
from .netpacket import *
from .options import *
from .path import *
from .perf import *
from .power import *
from .rumble import *
from .sensor import *
from .timing import *
from .user import *
from .vfs import *
from .video import *

if not _typing.TYPE_CHECKING:
    # Star imports skip video's lazy names, so forward them

    def __getattr__(name: str):
        """Import :class:`.ModernGlVideoDriver` or :class:`.VulkanVideoDriver` on first access."""
        if name == "ModernGlVideoDriver":
            from .video import opengl

            return getattr(opengl, name)

        if name == "VulkanVideoDriver":
            from .video import vulkan

            return getattr(vulkan, name)

        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
