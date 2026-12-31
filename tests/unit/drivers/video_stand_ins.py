"""
Video drivers that draw nothing, for tests that need one without certain protocols,
and the built-in ones, for tests that check them all.
"""

from __future__ import annotations

from collections.abc import Callable, Set
from ctypes import Structure, c_bool, c_int, c_void_p, cast, pointer
from typing import TYPE_CHECKING, Any, ClassVar, override

import pytest

from libretro.api import (
    EnvironmentCall,
    HardwareContext,
    PixelFormat,
    Rotation,
    retro_game_geometry,
    retro_hw_render_callback,
    retro_system_av_info,
)
from libretro.ctypes import c_void_ptr
from libretro.drivers import (
    ArrayAudioDriver,
    ArrayVideoDriver,
    CompositeEnvironmentDriver,
    FrameBufferSpecial,
    HardwareRenderVideoDriver,
    IterableInputDriver,
    Screenshot,
    UnsupportedContextError,
    VideoDriver,
)
from libretro.error import UnsupportedEnvCall

if TYPE_CHECKING:
    from libretro.drivers.video.opengl.moderngl import ModernGlVideoDriver
    from libretro.drivers.video.vulkan import VulkanVideoDriver


def _moderngl(**kwargs: Any) -> ModernGlVideoDriver:
    pytest.importorskip("moderngl")
    from libretro.drivers.video.opengl.moderngl import ModernGlVideoDriver

    return ModernGlVideoDriver(**kwargs)


def _vulkan(**kwargs: Any) -> VulkanVideoDriver:
    from libretro.drivers.video.vulkan import VulkanVideoDriver

    return VulkanVideoDriver(**kwargs)


type Make = Callable[..., VideoDriver]
"""Makes a video driver, with any of its constructor's arguments."""

each_driver = pytest.mark.parametrize(
    "make",
    [
        pytest.param(ArrayVideoDriver, id="array"),
        pytest.param(
            _moderngl,
            id="moderngl",
            marks=[pytest.mark.opengl, pytest.mark.isolated(group="each-driver-moderngl")],
        ),
        pytest.param(
            _vulkan,
            id="vulkan",
            marks=[pytest.mark.vulkan, pytest.mark.isolated(group="each-driver-vulkan")],
        ),
    ],
)
"""Run a test with each built-in video driver, passing its ``make`` argument a :data:`Make`."""


def composite(video: VideoDriver) -> CompositeEnvironmentDriver:
    """Return an environment driver with the given video driver."""
    return CompositeEnvironmentDriver(
        audio=ArrayAudioDriver(),
        input=IterableInputDriver(),
        video=video,
    )


def env_call(
    env: CompositeEnvironmentDriver,
    call: EnvironmentCall,
    data: Structure | c_bool | c_int | c_void_p,
) -> bool:
    """Make an environment call as a core does, with a pointer to ``data``."""
    return env.environment(call, cast(pointer(data), c_void_ptr))


class PlainVideoDriver(VideoDriver):
    """Implements :class:`.VideoDriver` and nothing else."""

    PIXEL_FORMATS: ClassVar[Set[PixelFormat]] = frozenset(PixelFormat)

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
        if format not in self.PIXEL_FORMATS:
            raise UnsupportedEnvCall(f"Unsupported pixel format: {format!r}")

        self._pixel_format = format

    @property
    @override
    def supported_pixel_formats(self) -> Set[PixelFormat]:
        return self.PIXEL_FORMATS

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


class PlainVulkanVideoDriver(PlainHardwareVideoDriver):
    """A :class:`PlainHardwareVideoDriver` for Vulkan, without its protocols."""

    CONTEXT = HardwareContext.VULKAN
