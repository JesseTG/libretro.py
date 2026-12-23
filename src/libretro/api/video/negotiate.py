"""
Hardware rendering context negotiation types.

Corresponds to :c:type:`retro_hw_render_context_negotiation_interface`
in ``libretro.h``.
"""

from ctypes import Structure, c_int, c_uint
from dataclasses import dataclass
from enum import IntEnum

retro_hw_render_context_negotiation_interface_type = c_int
RETRO_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE_VULKAN = 0
RETRO_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE_D3D12 = 1
RETRO_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE_D3D11 = 2
RETRO_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE_DUMMY = 0x7FFFFFFF


class ContextNegotiationInterfaceType(IntEnum):
    """
    Type of context negotiation interface.

    Corresponds to the ``RETRO_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE_*``
    constants in ``libretro.h``.
    """

    VULKAN = RETRO_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE_VULKAN

    D3D12 = RETRO_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE_D3D12
    """A Direct3D 12 negotiation interface, defined in ``libretro_d3d12.h``."""

    D3D11 = RETRO_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE_D3D11
    """A Direct3D 11 negotiation interface, defined in ``libretro_d3d11.h``."""


@dataclass(init=False, slots=True)
class retro_hw_render_context_negotiation_interface(Structure):
    """
    Corresponds to :c:type:`retro_hw_render_context_negotiation_interface`
    in ``libretro.h``.

    >>> from libretro.api.video import retro_hw_render_context_negotiation_interface
    >>> iface = retro_hw_render_context_negotiation_interface()
    >>> iface.interface_version
    0
    """

    interface_type: ContextNegotiationInterfaceType
    """Rendering API this negotiation interface is for."""
    interface_version: int
    """Version of this negotiation interface."""

    _fields_ = (
        ("interface_type", retro_hw_render_context_negotiation_interface_type),
        ("interface_version", c_uint),
    )

    def __deepcopy__(self, _):
        """
        Return a deep copy of this object.
        Intended for use with :func:`copy.deepcopy`.

        >>> from copy import deepcopy
        >>> from libretro.api.video import retro_hw_render_context_negotiation_interface
        >>> iface = deepcopy(retro_hw_render_context_negotiation_interface(2, 1))
        >>> iface.interface_type, iface.interface_version
        (2, 1)
        """
        return retro_hw_render_context_negotiation_interface(
            self.interface_type,
            self.interface_version,
        )


__all__ = [
    "ContextNegotiationInterfaceType",
    "retro_hw_render_context_negotiation_interface",
    "retro_hw_render_context_negotiation_interface_type",
]
