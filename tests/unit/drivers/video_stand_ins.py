"""A :class:`.VideoDriver` that draws nothing, for tests that need one without views."""

from __future__ import annotations

from collections.abc import Set
from typing import ClassVar, override

from libretro.api import (
    HardwareContext,
    MemoryAccess,
    PixelFormat,
    Rotation,
    retro_framebuffer,
    retro_game_geometry,
    retro_hw_render_callback,
    retro_hw_render_context_negotiation_interface,
    retro_hw_render_interface,
    retro_proc_address_t,
    retro_system_av_info,
)
from libretro.drivers import FrameBufferSpecial, Screenshot, VideoDriver


class PlainVideoDriver(VideoDriver):
    """Implements :class:`.VideoDriver` for :attr:`CONTEXT`, drawing nothing."""

    CONTEXT: ClassVar[HardwareContext] = HardwareContext.NONE

    def __init__(self) -> None:
        super().__init__()
        self._rotation = Rotation.NONE
        self._pixel_format = PixelFormat.RGB1555
        self._system_av_info: retro_system_av_info | None = None
        self._shared_context = False

    @override
    def refresh(
        self, data: memoryview[int] | FrameBufferSpecial, width: int, height: int, pitch: int
    ) -> None:
        pass

    @property
    @override
    def needs_reinit(self) -> bool:
        return False

    @override
    def reinit(self) -> None:
        pass

    @property
    @override
    def supported_contexts(self) -> Set[HardwareContext]:
        return {HardwareContext.NONE, self.CONTEXT}

    @property
    @override
    def active_context(self) -> HardwareContext:
        return self.CONTEXT

    @property
    @override
    def preferred_context(self) -> HardwareContext | None:
        return self.CONTEXT

    @override
    def set_context(self, callback: retro_hw_render_callback) -> None:
        pass

    @override
    def destroy_hw_context(self) -> None:
        pass

    @property
    @override
    def current_framebuffer(self) -> int | None:
        return None

    @override
    def get_proc_address(self, sym: bytes) -> retro_proc_address_t | None:
        return None

    @property
    @override
    def rotation(self) -> Rotation:
        return self._rotation

    @rotation.setter
    @override
    def rotation(self, rotation: Rotation) -> None:
        self._rotation = rotation

    @property
    @override
    def can_dupe(self) -> bool | None:
        return True

    @property
    @override
    def pixel_format(self) -> PixelFormat:
        return self._pixel_format

    @pixel_format.setter
    @override
    def pixel_format(self, format: PixelFormat) -> None:
        self._pixel_format = format

    @property
    @override
    def system_av_info(self) -> retro_system_av_info | None:
        return self._system_av_info

    @system_av_info.setter
    @override
    def system_av_info(self, av_info: retro_system_av_info) -> None:
        self._system_av_info = av_info

    @property
    @override
    def geometry(self) -> retro_game_geometry | None:
        return self._system_av_info.geometry if self._system_av_info else None

    @geometry.setter
    @override
    def geometry(self, geometry: retro_game_geometry) -> None:
        pass

    @override
    def get_software_framebuffer(
        self, width: int, height: int, flags: MemoryAccess
    ) -> retro_framebuffer | None:
        return None

    @property
    @override
    def hw_render_interface(self) -> retro_hw_render_interface | None:
        return None

    @property
    @override
    def context_negotiation_interface(
        self,
    ) -> retro_hw_render_context_negotiation_interface | None:
        return None

    @context_negotiation_interface.setter
    @override
    def context_negotiation_interface(
        self, interface: retro_hw_render_context_negotiation_interface | None
    ) -> None:
        raise NotImplementedError

    @property
    @override
    def shared_context(self) -> bool:
        return self._shared_context

    @shared_context.setter
    @override
    def shared_context(self, value: bool) -> None:
        self._shared_context = value

    @override
    def screenshot(self, prerotate: bool = True) -> Screenshot | None:
        return None
