"""
Types for delegating to different :class:`.VideoDriver` implementations at runtime,
depending on the player's preferences
and available hardware resources.
"""

from collections.abc import Callable, Mapping, Set
from contextlib import suppress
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
    retro_display_metadata,
    retro_framebuffer,
    retro_hdr_metadata,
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
    DisplayMetadataVideoDriver,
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

DriverMap = Mapping[HardwareContext, Callable[[], VideoDriver]]

_NEGOTIATED_CONTEXTS = (HardwareContext.VULKAN, HardwareContext.D3D11, HardwareContext.D3D12)
"""The hardware contexts that have a negotiation interface."""


def _new_moderngl_video_driver() -> VideoDriver:
    # Imported here so that moderngl and PyOpenGL load only when a core asks for OpenGL
    from .opengl.moderngl import ModernGlVideoDriver

    return ModernGlVideoDriver()


def _new_vulkan_video_driver() -> VideoDriver:
    # Imported here so that the Vulkan loader loads only when a core asks for Vulkan
    try:
        from .vulkan.driver import VulkanVideoDriver
    except (ImportError, OSError) as e:  # The vulkan package or its loader doesn't work
        raise UnsupportedContextError(f"Vulkan isn't available: {e}") from e

    return VulkanVideoDriver()


_default_driver_map: dict[HardwareContext, Callable[[], VideoDriver]] = {
    HardwareContext.NONE: ArrayVideoDriver
}

if find_spec("moderngl") and find_spec("OpenGL"):  # Finds them without importing them
    _default_driver_map[HardwareContext.OPENGL_CORE] = _new_moderngl_video_driver
    _default_driver_map[HardwareContext.OPENGL] = _new_moderngl_video_driver

if find_spec("vulkan"):  # Importing it would load the Vulkan loader
    _default_driver_map[HardwareContext.VULKAN] = _new_vulkan_video_driver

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
    Mapped to a function that returns a new :class:`.VulkanVideoDriver`
    if the :py:mod:`vulkan` package is installed, absent if not.
    The function imports the driver on its first call,
    so cores that don't use Vulkan never load the Vulkan loader.
    Without a working loader, it raises :class:`.UnsupportedContextError`.

:class:`.VideoDriver` s for other graphics APIs have not yet been implemented.
"""


@final
class MultiVideoDriver(
    SoftwareMappedVideoDriver,
    RenderInterfaceVideoDriver[retro_hw_render_interface],
    OpenGlVideoDriver,
    ContextNegotiationVideoDriver[retro_hw_render_context_negotiation_interface],
    VideoViewsDriver,
    DisplayMetadataVideoDriver,
):
    """
    A video driver that delegates to one of several possible :class:`.VideoDriver` s,
    depending on what the core or frontend requests.

    This class is useful for a :class:`.Core` that supports multiple graphics APIs,
    especially if it can switch between them at runtime.

    It has two drivers at a time:

    - The *requested* driver is the one for the context that the core last requested,
      or for :attr:`.HardwareContext.NONE` if it never requested one.
      Settings go to it, and this driver refuses whatever it can't do.
    - The *current* driver draws, and answers whatever needs a live context.

    They're the same driver except
    between :meth:`set_context` and the next time this driver is reinitialized.

    A core may set :attr:`shared_context` and :attr:`context_negotiation_interface`
    before it requests a context.
    So while :attr:`.HardwareContext.NONE` is requested,
    this driver holds both for the next one that can use them.
    """

    def __init__(
        self,
        drivers: DriverMap = DEFAULT_DRIVER_MAP,
        preferred: HardwareContext | None = None,
    ):
        """
        Initialize a new multi-video driver with the preferred :class:`.HardwareContext`.

        :param drivers: A map of hardware context types to callables;
          each callable should accept no arguments
          and return a new video driver instance.
          Defaults to :data:`DEFAULT_DRIVER_MAP`.

          The one for :attr:`.HardwareContext.NONE` is called right away,
          and the others when the core requests their contexts.
          Each may return any kind of video driver;
          a hardware-rendering one also works for :attr:`.HardwareContext.NONE`.
          Or it may raise :class:`.UnsupportedContextError`
          to refuse the core's request.

        :param preferred: The initial :attr:`preferred_context`.

        :raises TypeError: If any parameter is not consistent with its documented types.
        :raises ValueError: If ``drivers`` doesn't contain an entry
            for :attr:`.HardwareContext.NONE`, or for ``preferred`` if it's given.
        """
        if not isinstance(drivers, Mapping):
            raise TypeError(
                f"Expected drivers to be a Mapping[HardwareContext, () -> VideoDriver], got {type(drivers).__name__}"
            )

        if HardwareContext.NONE not in drivers:
            raise ValueError("No video driver for HardwareContext.NONE")

        if not all(isinstance(k, HardwareContext) for k in drivers.keys()):
            raise TypeError("All keys in 'drivers' must be HardwareContext instances")

        if not all(callable(v) for v in drivers.values()):
            raise TypeError("All values in 'drivers' must be callable")

        self._drivers = dict(drivers)
        self._supported_contexts = frozenset(self._drivers.keys())
        self._system_av_info: retro_system_av_info | None = None

        self._preferred: HardwareContext | None = None
        if preferred is not None:
            self.preferred_context = preferred

        # Held for the next driver that can use them
        self._shared_context = False
        self._context_negotiation: retro_hw_render_context_negotiation_interface | None = None
        self._view_status: VideoViewsStatus | None = None
        self._views: retro_video_views | None = None

        self._requested: VideoDriver = self.__new_driver(HardwareContext.NONE)
        self._requested_context: HardwareContext = HardwareContext.NONE
        self._current: VideoDriver | None = None
        self._current_context: HardwareContext = HardwareContext.NONE
        self._request_pending = False

    def __new_driver(self, context: HardwareContext) -> VideoDriver:
        driver = self._drivers[context]()
        if not isinstance(driver, VideoDriver):
            raise TypeError(f"Expected a VideoDriver for {context!r}, got {type(driver).__name__}")

        return driver

    @override
    def refresh(
        self, data: memoryview | FrameBufferSpecial, width: int, height: int, pitch: int
    ) -> None:
        """Delegate to the current driver's :meth:`.VideoDriver.refresh` method."""
        if self._current is None:
            raise RuntimeError("No active video driver")

        self._current.refresh(data, width, height, pitch)

    @property
    @override
    def needs_reinit(self) -> bool:
        """
        :obj:`True` if this driver has never been initialized,
        the core has called :meth:`set_context` since the last time it was,
        or the current driver's :attr:`~.VideoDriver.needs_reinit` is :obj:`True`.
        """
        return self._current is None or self._request_pending or self._current.needs_reinit

    @override
    def reinit(self) -> None:
        """
        Reinitialize the current driver,
        or switch to the requested one if they're not the same.

        A switch shuts down the outgoing driver first,
        so that the core can release its resources while their context still exists.

        :raises RuntimeError: If :attr:`system_av_info` hasn't been set.

        .. note::

            Does not use :attr:`~.HardwareRenderVideoDriver.preferred_context`.
        """
        if self._system_av_info is None:
            raise RuntimeError("System AV info not set")

        switching = self._current is not self._requested
        current = self.__switch()
        if switching:
            # TODO: If initializing the new driver fails, keep the old one
            current.system_av_info = self._system_av_info  # Initializes it, too
        else:
            current.reinit()

    def __switch(self) -> VideoDriver:
        """
        Make the requested driver the current one, without initializing it.

        :return: The current driver.
        """
        outgoing = self._current
        if (
            outgoing is not self._requested
            and isinstance(outgoing, HardwareRenderVideoDriver)
            and outgoing.active_context != HardwareContext.NONE
        ):
            # Let the outgoing driver notify the core (context_destroy)
            # and release its resources while the core is still loaded,
            # before the new driver's context_reset fires
            try:
                outgoing.set_context(retro_hw_render_callback(context_type=HardwareContext.NONE))
                outgoing.reinit()
            except Exception as e:
                warn(f"Couldn't shut down the outgoing video driver: {e}")

        self._current = self._requested
        self._current_context = self._requested_context
        self._request_pending = False
        return self._current

    @property
    def __outgoing(self) -> VideoDriver | None:
        """The current driver if the next :meth:`reinit` replaces it, or :obj:`None` if not."""
        return self._current if self._current is not self._requested else None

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
        """
        The context that this driver tells the core to request,
        or :obj:`None` to refuse :attr:`.EnvironmentCall.GET_PREFERRED_HW_RENDER`.

        The core may still request any of :attr:`supported_contexts`.

        :raises TypeError: If set to anything other than a :class:`.HardwareContext`.
        :raises ValueError: If set to a context without a driver.
        """
        return self._preferred

    @preferred_context.setter
    @override
    def preferred_context(self, context: HardwareContext) -> None:
        if not isinstance(context, HardwareContext):
            raise TypeError(f"Expected a HardwareContext, got {type(context).__name__}")

        if context not in self._supported_contexts:
            raise ValueError(f"No video driver for {context!r}")

        self._preferred = context

    @preferred_context.deleter
    @override
    def preferred_context(self) -> None:
        self._preferred = None

    @override
    def set_context(self, callback: retro_hw_render_callback) -> None:
        """
        Request the driver for a hardware context, and pass the core's request on to it.

        The requested driver gets the previous one's settings right away,
        but it isn't initialized until this driver is.
        If it refuses the request, the previous one stays requested.

        :param callback: See :meth:`.HardwareRenderVideoDriver.set_context`.
        :raises TypeError: If ``callback`` is not a :class:`.retro_hw_render_callback`,
            or if the context's entry in the driver map didn't return a video driver.
        :raises UnsupportedContextError: If the driver map has no entry for the context,
            if the entry raises it,
            or if its driver refuses the request or the current :attr:`pixel_format`.
        """
        if not isinstance(callback, retro_hw_render_callback):
            raise TypeError(f"Expected a retro_hw_render_callback, got {type(callback).__name__}")

        if callback.context_type not in self._supported_contexts:
            raise UnsupportedContextError(f"Unsupported hardware context: {callback.context_type}")

        # TODO: If requesting NONE explicitly, check callback.cache_context;
        # if true, keep using this hardware context for software rendering.
        # If not, switch to whatever driver is registered for NONE.

        context = HardwareContext(callback.context_type)
        if context == self._requested_context:
            driver = self._requested
        elif self._current is not None and context == self._current_context:
            driver = self._current  # The core changed its mind before the switch
        else:
            driver = self.__new_driver(context)

        if (
            driver.pixel_format != self.pixel_format
            and self.pixel_format not in driver.supported_pixel_formats
        ):
            raise UnsupportedContextError(
                f"{type(driver).__name__} doesn't support {self.pixel_format!r}"
            )

        if isinstance(driver, HardwareRenderVideoDriver):
            driver.set_context(callback)
        elif context != HardwareContext.NONE:
            raise UnsupportedContextError(f"{type(driver).__name__} doesn't support {context!r}")

        if context != self._requested_context:
            self.__hand_over(driver)

        self._requested = driver
        self._requested_context = context
        self._request_pending = True

    def __hand_over(self, driver: VideoDriver) -> None:
        """
        Give the settings of the requested driver to the one that's about to replace it,
        plus those that were waiting for a driver that can use them.
        """
        previous = self._requested
        if driver.pixel_format != previous.pixel_format:
            driver.pixel_format = previous.pixel_format

        if driver.rotation != previous.rotation:
            with suppress(UnsupportedEnvCall):
                driver.rotation = previous.rotation

        if isinstance(driver, OpenGlVideoDriver):
            driver.shared_context = self._shared_context

        if isinstance(driver, ContextNegotiationVideoDriver):
            try:
                driver.context_negotiation_interface = self._context_negotiation
            except UnsupportedEnvCall:  # It's for another graphics API; that's okay
                driver.context_negotiation_interface = None

        if isinstance(previous, VideoViewsDriver):
            self._view_status = previous.view_status
            self._views = previous.views

        if isinstance(driver, VideoViewsDriver):
            driver.view_status = self._view_status
            try:
                driver.views = self._views
            except UnsupportedEnvCall:  # The core's next map replaces it
                driver.views = None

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
        return self._requested.rotation

    @rotation.setter
    @override
    def rotation(self, rotation: Rotation) -> None:
        self._requested.rotation = rotation

        if self.__outgoing is not None:
            with suppress(UnsupportedEnvCall):
                self.__outgoing.rotation = rotation

    @property
    @override
    def can_dupe(self) -> bool | None:
        return self._requested.can_dupe

    @property
    @override
    def pixel_format(self) -> PixelFormat:
        return self._requested.pixel_format

    @pixel_format.setter
    @override
    def pixel_format(self, format: PixelFormat) -> None:
        if not isinstance(format, PixelFormat):
            raise TypeError(f"Expected a PixelFormat, got {type(format).__name__}")

        self._requested.pixel_format = format

        if self.__outgoing is not None:
            with suppress(UnsupportedEnvCall):
                self.__outgoing.pixel_format = format

    @property
    @override
    def supported_pixel_formats(self) -> Set[PixelFormat]:
        return self._requested.supported_pixel_formats

    @property
    @override
    def system_av_info(self) -> retro_system_av_info | None:
        return deepcopy(self._system_av_info)

    @system_av_info.setter
    @override
    def system_av_info(self, av_info: retro_system_av_info) -> None:
        if not isinstance(av_info, retro_system_av_info):
            raise TypeError(f"Expected retro_system_av_info, got {type(av_info).__name__}")

        self._system_av_info = deepcopy(av_info)
        self.__switch().system_av_info = av_info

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
        """
        The interface that the core registered.

        Held for the next driver while :attr:`.HardwareContext.NONE` is requested.
        A driver for another graphics API than the interface's ignores it.

        :raises TypeError: If set to anything other than
            a :class:`.retro_hw_render_context_negotiation_interface` or :obj:`None`.
        :raises UnsupportedEnvCall: If the requested driver doesn't negotiate,
            or if it refuses the interface.
        """
        if self._requested_context == HardwareContext.NONE or isinstance(
            self._requested, ContextNegotiationVideoDriver
        ):
            return self._context_negotiation

        return None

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

        if self._requested_context != HardwareContext.NONE:
            requested = self._requested
            if not isinstance(requested, ContextNegotiationVideoDriver):
                raise UnsupportedEnvCall("The requested driver doesn't negotiate its context")

            requested.context_negotiation_interface = interface

        # Copied so that the core doesn't have to keep its struct alive
        self._context_negotiation = deepcopy(interface)

    @override
    def context_negotiation_version(
        self, interface_type: ContextNegotiationInterfaceType | int
    ) -> int | None:
        """
        Return the newest version of a negotiation interface that this driver supports.

        While :attr:`.HardwareContext.NONE` is requested,
        that's the newest one that any driver in the map supports.

        :param interface_type: The type that the core asked about.
        :return: The version,
            0 if this type of interface isn't supported,
            or :obj:`None` if the drivers asked don't negotiate at all.
        """
        if self._requested_context != HardwareContext.NONE:
            requested = self._requested
            if not isinstance(requested, ContextNegotiationVideoDriver):
                return None

            return requested.context_negotiation_version(interface_type)

        # Cores ask before they request a context, so ask throwaway drivers
        drivers: list[VideoDriver] = []
        for context in _NEGOTIATED_CONTEXTS:
            if context in self._drivers:
                with suppress(UnsupportedContextError):  # Its factory can't make one here
                    drivers.append(self._drivers[context]())

        versions = [
            driver.context_negotiation_version(interface_type)
            for driver in drivers
            if isinstance(driver, ContextNegotiationVideoDriver)
        ]
        return max((v for v in versions if v is not None), default=None)

    @property
    @override
    def shared_context(self) -> bool:
        """
        Whether to create a shared hardware context.

        Held for the next :class:`.OpenGlVideoDriver`
        while :attr:`.HardwareContext.NONE` is requested.

        :raises TypeError: If set to anything other than a :class:`bool`.
        :raises UnsupportedEnvCall: If set when the requested driver
            isn't an :class:`.OpenGlVideoDriver`.
        """
        if self._requested_context == HardwareContext.NONE or isinstance(
            self._requested, OpenGlVideoDriver
        ):
            return self._shared_context

        return False

    @shared_context.setter
    @override
    def shared_context(self, value: bool) -> None:
        if not isinstance(value, bool):
            raise TypeError(f"Expected bool, got {type(value).__name__}")

        if self._requested_context != HardwareContext.NONE:
            if not isinstance(self._requested, OpenGlVideoDriver):
                raise UnsupportedEnvCall("The requested driver doesn't use OpenGL")

            self._requested.shared_context = value

        self._shared_context = value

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
        Return the current driver.

        :raises UnsupportedEnvCall: If it isn't an :class:`.OpenGlVideoDriver`.
        """
        if not isinstance(self._current, OpenGlVideoDriver):
            raise UnsupportedEnvCall("The current driver doesn't use OpenGL")

        return self._current

    @override
    def screenshot(self, prerotate: bool = True) -> Screenshot | None:
        return self._current.screenshot(prerotate) if self._current else None

    @property
    @override
    def view_status(self) -> VideoViewsStatus | None:
        """
        The requested driver's :attr:`~.VideoViewsDriver.view_status`,
        or :obj:`None` if it isn't a :class:`.VideoViewsDriver`.

        If it isn't, a new status waits for the next driver that is.

        :raises TypeError: If set to anything other than
            a :class:`.VideoViewsStatus` or :obj:`None`.
        """
        if isinstance(self._requested, VideoViewsDriver):
            return self._requested.view_status

        return None

    @view_status.setter
    @override
    def view_status(self, status: VideoViewsStatus | None) -> None:
        if status is not None and not isinstance(status, VideoViewsStatus):
            raise TypeError(f"Expected a VideoViewsStatus or None, got {type(status).__name__}")

        self._view_status = status
        for driver in (self._requested, self.__outgoing):
            if isinstance(driver, VideoViewsDriver):
                driver.view_status = status

    @property
    @override
    def views(self) -> retro_video_views | None:
        """
        The requested driver's :attr:`~.VideoViewsDriver.views`,
        or :obj:`None` if it isn't a :class:`.VideoViewsDriver`.

        A new driver gets the previous one's map, and forgets it if it refuses it.

        :raises TypeError: If set to anything other than
            a :class:`.retro_video_views` or :obj:`None`.
        :raises UnsupportedEnvCall: If the requested driver
            isn't a :class:`.VideoViewsDriver`, or if it refuses the map.
        """
        return self._requested.views if isinstance(self._requested, VideoViewsDriver) else None

    @views.setter
    @override
    def views(self, views: retro_video_views | None) -> None:
        if views is not None and not isinstance(views, retro_video_views):
            raise TypeError(f"Expected a retro_video_views or None, got {type(views).__name__}")

        if not isinstance(self._requested, VideoViewsDriver):
            raise UnsupportedEnvCall("The requested driver doesn't take views")

        self._requested.views = views

        if isinstance(self.__outgoing, VideoViewsDriver):
            with suppress(UnsupportedEnvCall):
                self.__outgoing.views = views

    @property
    @override
    def hdr_metadata(self) -> retro_hdr_metadata | None:
        """
        The requested driver's :attr:`~.DisplayMetadataVideoDriver.hdr_metadata`,
        or :obj:`None` if it isn't a :class:`.DisplayMetadataVideoDriver`.
        """
        if isinstance(self._requested, DisplayMetadataVideoDriver):
            return self._requested.hdr_metadata

        return None

    @property
    @override
    def display_metadata(self) -> retro_display_metadata | None:
        """
        The requested driver's :attr:`~.DisplayMetadataVideoDriver.display_metadata`,
        or :obj:`None` if it isn't a :class:`.DisplayMetadataVideoDriver`.

        To describe a display, pass it to the drivers in the driver map.
        """
        if isinstance(self._requested, DisplayMetadataVideoDriver):
            return self._requested.display_metadata

        return None


__all__ = [
    "MultiVideoDriver",
    "DriverMap",
    "DEFAULT_DRIVER_MAP",
]
