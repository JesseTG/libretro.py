"""Video drivers that draw nothing, for tests that need one without certain protocols."""

from __future__ import annotations

from collections.abc import Set
from typing import ClassVar, override

from libretro.api import (
    HardwareContext,
    PixelFormat,
    Rotation,
    retro_game_geometry,
    retro_hw_render_callback,
    retro_system_av_info,
)
from libretro.drivers import (
    FrameBufferSpecial,
    HardwareRenderVideoDriver,
    Screenshot,
    UnsupportedContextError,
    VideoDriver,
)


class PlainVideoDriver(VideoDriver):
    """Implements :class:`.VideoDriver` and nothing else."""

    def __init__(self) -> None:
        super().__init__()
        self._rotation = Rotation.NONE
        self._pixel_format = PixelFormat.RGB1555
        self._system_av_info: retro_system_av_info | None = None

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
        self.reinit()

    @property
    @override
    def geometry(self) -> retro_game_geometry | None:
        return self._system_av_info.geometry if self._system_av_info else None

    @geometry.setter
    @override
    def geometry(self, geometry: retro_game_geometry) -> None:
        pass

    @override
    def screenshot(self, prerotate: bool = True) -> Screenshot | None:
        return None


class PlainHardwareVideoDriver(PlainVideoDriver, HardwareRenderVideoDriver):
    """Implements :class:`.HardwareRenderVideoDriver` for :attr:`CONTEXT`."""

    CONTEXT: ClassVar[HardwareContext] = HardwareContext.OPENGL_CORE

    def __init__(self) -> None:
        super().__init__()
        self._requested = HardwareContext.NONE
        self._active = HardwareContext.NONE

    @override
    def reinit(self) -> None:
        self._active = self._requested

    @property
    @override
    def supported_contexts(self) -> Set[HardwareContext]:
        return {HardwareContext.NONE, self.CONTEXT}

    @property
    @override
    def active_context(self) -> HardwareContext:
        return self._active

    @property
    @override
    def preferred_context(self) -> HardwareContext | None:
        return self.CONTEXT

    @override
    def set_context(self, callback: retro_hw_render_callback) -> None:
        if callback.context_type not in self.supported_contexts:
            raise UnsupportedContextError(f"Unsupported context: {callback.context_type}")

        self._requested = HardwareContext(callback.context_type)

    @override
    def destroy_hw_context(self) -> None:
        pass
