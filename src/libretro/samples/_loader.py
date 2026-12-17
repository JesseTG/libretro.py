"""
Shared helpers that resolve sample-core names to on-disk shared libraries.

Each subpackage of :mod:`libretro.samples` re-exports the sample cores
in its category through a module-level ``__getattr__`` that delegates here.
Cores are loaded on first access and cached for the lifetime of the process.
"""

from __future__ import annotations

import sys
from functools import cache
from typing import TYPE_CHECKING

from libretro._library import find_shared_library, shared_library_name

if TYPE_CHECKING:
    from libretro.core import Core


@cache
def load_sample_core(category: str, name: str) -> Core:
    """
    Return the :class:`~libretro.core.Core` for the named sample,
    loading the underlying shared library on first call and caching the result.

    :param category: One of ``audio``, ``input``, ``midi``, ``tests``, ``video``, ``custom``.
    :param name: The bare core name (no ``_libretro`` suffix or extension).
    :return: A loaded :class:`~libretro.core.Core` ready for use.
    :raises ImportError: If the underlying shared library is not bundled with
        the installed wheel — for example,
        when libretro.py was installed from the ``py3-none-any`` fallback wheel,
        or on a platform we haven't built cores for.
    """
    from libretro.core import Core  # local import avoids a cycle with libretro.samples

    path = find_shared_library(f"libretro.samples.{category}", f"{name}_libretro")
    if path is None:
        filename = shared_library_name(f"{name}_libretro")
        raise ImportError(
            f"Sample core 'libretro.samples.{category}.{name}' is not bundled "
            f"with this libretro.py installation "
            f"(looked for {filename} alongside libretro/samples/{category}/). "
            f"Install a platform-specific libretro.py wheel that includes "
            f"the sample cores for {sys.platform}.",
            name=f"libretro.samples.{category}.{name}",
        )

    return Core(path)
