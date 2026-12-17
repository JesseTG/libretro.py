"""
Drivers that receive log output from the core.

.. seealso::

    :mod:`libretro.api.log`
        Defines the log callback structure that log drivers implement.
"""

from .driver import *
from .formatted import *
from .unformatted import *
