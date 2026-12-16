"""
Driver protocols and implementations for emulated camera input.

.. seealso::

    :mod:`libretro.api.camera`
        The matching :mod:`ctypes` types and callback definitions.
"""

from .driver import *

try:
    from .pillow import *
except ImportError:
    pass
