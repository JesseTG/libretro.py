"""
Types for delegating to different :class:`.VideoDriver` implementations at runtime,
depending on the player's preferences
and available hardware resources.
"""

from collections.abc import Callable, Mapping, Set
from copy import deepcopy
from importlib.util import find_spec
from types import MappingProxyType
from typing import final, override
from warnings import warn

from libretro.api.av import retro_game_geometry, retro_system_av_info
from libretro.api.proc import retro_proc_address_t
from libretro.api.video import (
    ContextNegotiationInterfaceType,
    HardwareContext,
    MemoryAccess,
    PixelFormat,
    Rotation,
    VideoViewsStatus,
    retro_framebuffer,
    retro_hw_render_callback,
    retro_hw_render_context_negotiation_interface,
    retro_hw_render_interface,
    retro_hw_shared_context,
    retro_video_views,
)
from libretro.error import UnsupportedEnvCall

from ._utils import has_render_interface
from .driver import (
    ContextNegotiationVideoDriver,
    FrameBufferSpecial,
    HardwareRenderVideoDriver,
    OpenGlVideoDriver,
    RenderInterfaceVideoDriver,
    Screenshot,
    SoftwareMappedVideoDriver,
    UnsupportedContextError,
    VideoDriver,
    VideoViewsDriver,
)
from .software import ArrayVideoDriver
from .views import VideoViewsMixin

DriverMap = Mapping[HardwareContext, Callable[[], VideoDriver]]

# The hardware context that serves each negotiation interface type
_NEGOTIATION_CONTEXTS: dict[int, HardwareContext] = {
    ContextNegotiationInterfaceType.VULKAN: HardwareContext.VULKAN,
}


def _new_moderngl_video_driver() -> VideoDriver:
    # Imported here so that moderngl and PyOpenGL load only when a core asks for OpenGL
    from .opengl.moderngl import ModernGlVideoDriver

    return ModernGlVideoDriver()


_default_driver_map: dict[HardwareContext, Callable[[], VideoDriver]] = {
    HardwareContext.NONE: ArrayVideoDriver
}

if find_spec("moderngl") and find_spec("OpenGL"):  # Finds them without importing them
    _default_driver_map[HardwareContext.OPENGL_CORE] = _new_moderngl_video_driver
    _default_driver_map[HardwareContext.OPENGL] = _new_moderngl_video_driver

try:
    from libretro.drivers.video.vulkan import VulkanVideoDriver

    _default_driver_map[HardwareContext.VULKAN] = VulkanVideoDriver
except (ImportError, OSError):
    VulkanVideoDriver = None

DEFAULT_DRIVER_MAP: DriverMap = MappingProxyType(_default_driver_map)
"""
The default mapping from context types to :class:`.VideoDriver` constructors.
Defaults may vary based on the platform and installed packages.
They are as follows:

:attr:`.HardwareContext.NONE`
    Always available and mapped to :class:`.ArrayVideoDriver`.

:attr:`~.HardwareContext.OPENGL_CORE`, :attr:`~.HardwareContext.OPENGL`
    Mapped to a function that returns a new :class:`.ModernGlVideoDriver`
    if :py:mod:`moderngl` and PyOpenGL are installed, absent if not.
    The function imports them on its first call,
    so cores that don't use OpenGL never load them.

:attr:`~.HardwareContext.VULKAN`
    Mapped to :class:`~libretro.drivers.video.vulkan.driver.VulkanVideoDriver`
    if the :py:mod:`vulkan` package
    and a Vulkan loader library are installed, absent if not.

:class:`.VideoDriver` s for other graphics APIs have not yet been implemented.
"""


@final
class MultiVideoDriver(
    VideoViewsMixin,
    SoftwareMappedVideoDriver,
    RenderInterfaceVideoDriver[retro_hw_render_interface],
    OpenGlVideoDriver,
    ContextNegotiationVideoDriver[retro_hw_render_context_negotiation_interface],
):
    """
    A video driver that delegates to one of several possible :class:`.VideoDriver` s,
    depending on what the core or frontend requests.

    This class is useful for a :class:`.Core` that supports multiple graphics APIs,
    especially if it can switch between them at runtime.

    It keeps the views status and map itself,
    so that a core can use them before any driver exists.
    It hands both to the active driver if that driver is a :class:`.VideoViewsDriver`.
    """

    def __init__(
        self,
        drivers: DriverMap = DEFAULT_DRIVER_MAP,
        preferred: HardwareContext = HardwareContext.NONE,
    ):
        """
        Initialize a new multi-video driver with the preferred :class:`.HardwareContext`.

        :param drivers: A map of hardware context types to callables;
          each callable should accept no arguments
          and return a new video driver instance.
          Defaults to :data:`DEFAULT_DRIVER_MAP`.

        :param preferred: The initial hardware context type to use.

        :raises TypeError: If any parameter is not consistent with its documented types.
        :raises ValueError: If ``drivers`` doesn't contain an entry for both ``preferred`` and :attr:`.HardwareContext.NONE`.
        """
        super().__init__()
        if not isinstance(drivers, Mapping):
            raise TypeError(
                f"Expected drivers to be a Mapping[HardwareContext, () -> VideoDriver], got {type(drivers).__name__}"
            )

        if preferred not in HardwareContext:
            raise ValueError(f"Invalid hardware context: {preferred}")

        if preferred not in drivers:
            raise ValueError(f"No video driver for preferred hardware context: {preferred}")

        if not all(isinstance(k, HardwareContext) for k in drivers.keys()):
            raise TypeError("All keys in 'drivers' must be HardwareContext instances")

        if not all(callable(v) for v in drivers.values()):
            raise TypeError("All values in 'drivers' must be callable")

        self._preferred = preferred
        self._drivers = dict(drivers)
        self._supported_contexts = frozenset(self._drivers.keys())
        self._pixel_format = PixelFormat.RGB1555
        self._current: VideoDriver | None = None
        self._rotation: Rotation = Rotation.NONE
        self._system_av_info: retro_system_av_info | None = None
        self._callback = retro_hw_render_callback(context_type=HardwareContext.NONE)
        self._shared_context = False
        self._next_hw_context: HardwareContext | None = HardwareContext.NONE
        self._context_negotiation: retro_hw_render_context_negotiation_interface | None = None

    @override
    def refresh(
        self, data: memoryview | FrameBufferSpecial, width: int, height: int, pitch: int
    ) -> None:
        """Delegate to the active video driver's :meth:`.VideoDriver.refresh` method."""
        if self._current is None:
            raise RuntimeError("No active video driver")

        self._current.refresh(data, width, height, pitch)

    @property
    @override
    def needs_reinit(self) -> bool:
        """
        :obj:`True` if no underlying :class:`.VideoDriver` has been initialized,
        a new graphics API has been requested with :meth:`~.MultiVideoDriver.set_context`,
        or the active driver's :attr:`~.VideoDriver.needs_reinit` is :obj:`True`.
        """
        if self._current is None:
            return True

        if self._next_hw_context is not None:
            return True

        return self._current.needs_reinit

    @override
    def reinit(self) -> None:
        """
        Initialize a new :class:`.VideoDriver` instance based on the most recent graphics API request,
        or reinitializes the current one if no new context has been requested.

        If initializing a new :class:`.VideoDriver` then
        its :attr:`~.VideoDriver.pixel_format`, :attr:`~.VideoDriver.system_av_info`,
        :attr:`~.VideoDriver.rotation`, and :attr:`~.OpenGlVideoDriver.shared_context`
        are set to the values used by the existing driver (if any) where supported.
        If it's a :class:`.VideoViewsDriver`,
        its :attr:`~.VideoViewsDriver.view_status` and :attr:`~.VideoViewsDriver.views`
        are set to this driver's;
        if it refuses the map, this driver drops it too.

        .. note::

            Does not use :attr:`~.HardwareRenderVideoDriver.preferred_context`.
        """
        if self._current is not None and self.active_context == self._next_hw_context:
            # If we're not switching to a whole new video driver...
            if isinstance(self._current, HardwareRenderVideoDriver):
                # ...then hand it the core's latest request before it acts on it.
                # A core that asks for the same graphics API twice can still have changed
                # the version it wants or the callbacks it wants called,
                # and the driver would otherwise act on the request before this one.
                self._current.set_context(self._callback)

            self._current.reinit()  # ...then just let the driver reinit itself
        elif self._next_hw_context is not None:
            # If we're switching to another hardware rendering API...

            driver = self._drivers[self._next_hw_context]()
            if not driver:
                raise RuntimeError(f"Video driver for {self._next_hw_context} not initialized")

            # Use the settings of the existing video driver if we're switching to a new one
            system_av_info = (
                self._current.system_av_info if self._current else self._system_av_info
            )

            driver.pixel_format = self._pixel_format

            try:
                driver.rotation = self._rotation
            except UnsupportedEnvCall:
                self._rotation = Rotation.NONE

            if isinstance(driver, OpenGlVideoDriver):
                driver.shared_context = self._shared_context

            if isinstance(driver, VideoViewsDriver):
                driver.view_status = self._view_status
                try:
                    driver.views = self._views
                except UnsupportedEnvCall:
                    self._views = None  # The core's next map replaces it

            old_driver = self._current
            self._current = driver

            if (
                isinstance(old_driver, HardwareRenderVideoDriver)
                and old_driver.active_context != HardwareContext.NONE
            ):
                # Let the outgoing driver notify the core (context_destroy)
                # and release its resources while the core is still loaded,
                # before the new driver's context_reset fires
                try:
                    old_driver.set_context(
                        retro_hw_render_callback(context_type=HardwareContext.NONE)
                    )
                    old_driver.reinit()
                except Exception as e:
                    warn(f"Couldn't shut down the outgoing video driver: {e}")

            del old_driver

            if (
                isinstance(driver, ContextNegotiationVideoDriver)
                and self._context_negotiation is not None
            ):
                try:
                    driver.context_negotiation_interface = self._context_negotiation
                except UnsupportedEnvCall:
                    pass  # It's for another graphics API; that's okay

            # Must set the callback before setting the system AV info,
            # as setting the system AV info reinitializes the video driver immediately
            # and that requires calling the core-provided callbacks
            if isinstance(driver, HardwareRenderVideoDriver):
                driver.set_context(self._callback)
            elif self._next_hw_context != HardwareContext.NONE:
                raise UnsupportedContextError(
                    f"{type(driver).__name__} doesn't support {self._next_hw_context}"
                )

            if system_av_info is not None:
                driver.system_av_info = system_av_info
                # No need to call driver.reinit(); setting the system AV info should do that

            # TODO: If initializing the new driver fails, keep the old one

        self._next_hw_context = None

    @property
    @override
    def supported_contexts(self) -> Set[HardwareContext]:
        return self._supported_contexts

    @property
    @override
    def active_context(self) -> HardwareContext:
        if isinstance(self._current, HardwareRenderVideoDriver):
            return self._current.active_context

        return HardwareContext.NONE

    @property
    @override
    def preferred_context(self) -> HardwareContext | None:
        return self._preferred

    @preferred_context.setter
    @override
    def preferred_context(self, context: HardwareContext) -> None:
        if not isinstance(context, HardwareContext):
            raise TypeError(f"Expected a HardwareContext, got {type(context).__name__}")

        if context not in self._supported_contexts:
            raise ValueError(f"Unsupported hardware context: {context}")

        self._preferred = context

    @preferred_context.deleter
    @override
    def preferred_context(self) -> None:
        self._preferred = None

    @override
    def set_context(self, callback: retro_hw_render_callback) -> None:
        if callback is None:
            return None

        if not isinstance(callback, retro_hw_render_callback):
            raise TypeError(f"Expected a retro_hw_render_callback, got {type(callback).__name__}")

        context_type = HardwareContext(callback.context_type)
        if context_type not in self._supported_contexts:
            raise UnsupportedContextError(f"Unsupported hardware context: {context_type}")

        self._next_hw_context = context_type
        self._callback = deepcopy(callback)
        # TODO: If requesting NONE explicitly, check _callback.cache_context;
        # if true, keep using this hardware context for software rendering.
        # If not, switch to whatever driver is registered for NONE.

    @property
    @override
    def current_framebuffer(self) -> int:
        if not isinstance(self._current, OpenGlVideoDriver):
            return 0

        return self._current.current_framebuffer or 0

    @override
    def get_proc_address(self, sym: bytes) -> retro_proc_address_t | None:
        if not isinstance(self._current, OpenGlVideoDriver):
            return None

        return self._current.get_proc_address(sym)

    @property
    @override
    def rotation(self) -> Rotation:
        return self._rotation

    @rotation.setter
    @override
    def rotation(self, rotation: Rotation) -> None:
        self._rotation = rotation

        if self._current:
            self._current.rotation = rotation

    @property
    @override
    def can_dupe(self) -> bool | None:
        if self._current is not None:
            return self._current.can_dupe

    @property
    @override
    def pixel_format(self) -> PixelFormat:
        return self._pixel_format

    @pixel_format.setter
    @override
    def pixel_format(self, format: PixelFormat) -> None:
        if not isinstance(format, PixelFormat):
            raise TypeError(f"Expected a PixelFormat, got {type(format).__name__}")

        self._pixel_format = format

        if self._current is not None:
            self._current.pixel_format = format

    @property
    @override
    def system_av_info(self) -> retro_system_av_info:
        if self._current is not None:
            system_av_info = self._current.system_av_info
            if system_av_info is not None:
                return system_av_info

        if self._system_av_info is None:
            raise RuntimeError("System AV info not set")

        return self._system_av_info

    @system_av_info.setter
    @override
    def system_av_info(self, av_info: retro_system_av_info) -> None:
        if not isinstance(av_info, retro_system_av_info):
            raise TypeError(f"Expected retro_system_av_info, got {type(av_info).__name__}")

        self._system_av_info = deepcopy(av_info)
        self.reinit()

    @property
    @override
    def geometry(self) -> retro_game_geometry | None:
        return deepcopy(self._system_av_info.geometry) if self._system_av_info else None

    @geometry.setter
    @override
    def geometry(self, geometry: retro_game_geometry) -> None:
        if not isinstance(geometry, retro_game_geometry):
            raise TypeError(f"Expected retro_game_geometry, got {type(geometry).__name__}")

        if self._system_av_info:  # In case this gets called before the initial AV info get
            self._system_av_info.geometry.base_width = geometry.base_width
            self._system_av_info.geometry.base_height = geometry.base_height
            self._system_av_info.geometry.aspect_ratio = geometry.aspect_ratio

        if self._current is not None:
            self._current.geometry = geometry

    @override
    def get_software_framebuffer(
        self, width: int, height: int, flags: MemoryAccess
    ) -> retro_framebuffer | None:
        if isinstance(self._current, SoftwareMappedVideoDriver):
            return self._current.get_software_framebuffer(width, height, flags)

        return None

    @property
    @override
    def hw_render_interface(self) -> retro_hw_render_interface | None:
        if has_render_interface(self._current):
            return self._current.hw_render_interface

        return None

    @override
    def destroy_hw_context(self) -> None:
        if isinstance(self._current, HardwareRenderVideoDriver):
            self._current.destroy_hw_context()

    @property
    @override
    def context_negotiation_interface(
        self,
    ) -> retro_hw_render_context_negotiation_interface | None:
        return self._context_negotiation

    @context_negotiation_interface.setter
    @override
    def context_negotiation_interface(
        self, interface: retro_hw_render_context_negotiation_interface | None
    ) -> None:
        if interface is not None and not isinstance(
            interface, retro_hw_render_context_negotiation_interface
        ):
            raise TypeError(
                "Expected a retro_hw_render_context_negotiation_interface or None, "
                f"got {type(interface).__name__}"
            )

        current = self._current
        if isinstance(current, ContextNegotiationVideoDriver):
            current.context_negotiation_interface = interface

        # Copied so that the core doesn't have to keep its struct alive
        self._context_negotiation = deepcopy(interface)

    @override
    def context_negotiation_version(
        self, interface_type: ContextNegotiationInterfaceType | int
    ) -> int | None:
        current = self._current
        if isinstance(current, ContextNegotiationVideoDriver):
            return current.context_negotiation_version(interface_type)

        # Cores query negotiation support before requesting their context,
        # so the driver that would serve this interface type
        # may not have been instantiated yet; ask a throwaway instance
        context = _NEGOTIATION_CONTEXTS.get(interface_type)
        factory = self._drivers.get(context) if context is not None else None
        if factory is None:
            return None

        driver = factory()
        if not isinstance(driver, ContextNegotiationVideoDriver):
            return None

        return driver.context_negotiation_version(interface_type)

    @property
    @override
    def shared_context(self) -> bool:
        return self._shared_context

    @shared_context.setter
    @override
    def shared_context(self, value: bool) -> None:
        if not isinstance(value, bool):
            raise TypeError(f"Expected bool, got {type(value).__name__}")

        self._shared_context = value

        if isinstance(self._current, OpenGlVideoDriver):
            self._current.shared_context = value

    @override
    def create_shared_context(self) -> retro_hw_shared_context | None:
        return self.__opengl_driver().create_shared_context()

    @override
    def make_shared_context_current(self, context: retro_hw_shared_context, current: bool) -> bool:
        return self.__opengl_driver().make_shared_context_current(context, current)

    @override
    def destroy_shared_context(self, context: retro_hw_shared_context) -> None:
        self.__opengl_driver().destroy_shared_context(context)

    def __opengl_driver(self) -> OpenGlVideoDriver:
        """
        Return the active driver.

        :raises UnsupportedEnvCall: If it isn't an :class:`.OpenGlVideoDriver`.
        """
        if not isinstance(self._current, OpenGlVideoDriver):
            raise UnsupportedEnvCall("The active driver doesn't use OpenGL")

        return self._current

    @override
    def screenshot(self, prerotate: bool = True) -> Screenshot | None:
        return self._current.screenshot(prerotate) if self._current else None

    @property
    @override
    def view_status(self) -> VideoViewsStatus | None:
        return self._view_status

    @view_status.setter
    @override
    def view_status(self, status: VideoViewsStatus | None) -> None:
        if status is not None and not isinstance(status, VideoViewsStatus):
            raise TypeError(f"Expected a VideoViewsStatus or None, got {type(status).__name__}")

        self._view_status = status

        if isinstance(self._current, VideoViewsDriver):
            self._current.view_status = status

    @property
    @override
    def views(self) -> retro_video_views | None:
        return deepcopy(self._views)

    @views.setter
    @override
    def views(self, views: retro_video_views | None) -> None:
        if views is not None:
            if not isinstance(views, retro_video_views):
                raise TypeError(
                    f"Expected a retro_video_views or None, got {type(views).__name__}"
                )

            self._check_views(views)

        if isinstance(self._current, VideoViewsDriver):
            self._current.views = views  # Can refuse it too

        self._store_views(views)


__all__ = [
    "MultiVideoDriver",
    "DriverMap",
    "DEFAULT_DRIVER_MAP",
]
