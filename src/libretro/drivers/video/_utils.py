"""Helpers shared by the video drivers."""

from __future__ import annotations

from typing import TYPE_CHECKING

from libretro.api.video import retro_hw_render_interface

from .driver import RenderInterfaceVideoDriver

if TYPE_CHECKING:
    from typing_extensions import TypeIs  # typing has it since Python 3.13


def has_render_interface(
    video: object,
) -> TypeIs[RenderInterfaceVideoDriver[retro_hw_render_interface]]:
    """
    Check whether an object is a :class:`.RenderInterfaceVideoDriver`.

    Unlike :func:`isinstance`, this tells type checkers what the type parameter is.
    """
    return isinstance(video, RenderInterfaceVideoDriver)
