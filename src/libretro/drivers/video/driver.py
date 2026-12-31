"""
:class:`~typing.Protocol` definitions for video drivers, and the types they share.

.. seealso::

    :mod:`libretro.api.video`
        The matching :mod:`ctypes` types and callback definitions.
"""

from __future__ import annotations

from abc import abstractmethod
from collections.abc import Set
from dataclasses import dataclass
from enum import Enum
from typing import Protocol, runtime_checkable

from libretro.api.av import retro_game_geometry
from libretro.api.proc import retro_proc_address_t
from libretro.api.video import (
    ContextNegotiationInterfaceType,
    HardwareContext,
    MemoryAccess,
    PixelFormat,
    Rotation,
    VideoScreenFormat,
    VideoViewsStatus,
    retro_display_metadata,
    retro_framebuffer,
    retro_hdr_metadata,
    retro_hw_render_callback,
    retro_hw_render_context_negotiation_interface,
    retro_hw_render_interface,
    retro_hw_shared_context,
    retro_hw_upscaler_inputs,
    retro_hw_upscaler_request,
    retro_video_screen_buffer,
    retro_video_views,
    retro_vr_frame_state,
)

from ..types import AvDriver


class FrameBufferSpecial(Enum):
    """Sentinel return values from :meth:`VideoDriver.refresh` that aren't ordinary frame buffers."""

    DUPE = None
    HARDWARE = -1


@dataclass(frozen=True)
class Screenshot:
    """A snapshot of the most recently rendered video frame."""

    data: memoryview
    """Buffer containing pixels."""
    width: int
    """Width of the screenshot in pixels."""
    height: int
    """Height of the screenshot in pixels."""
    rotation: Rotation
    """Angle of the screenshot's rotation."""
    pixel_format: PixelFormat
    """Pixel format of the screenshot."""


class UnsupportedContextError(RuntimeError):
    """Raised when a core requests a graphics context that a :class:`.VideoDriver` doesn't support."""

    pass


@runtime_checkable
class VideoDriver(AvDriver, Protocol):
    """
    Protocol for drivers that show a core's frames.

    This is what every video driver does.
    The protocols that extend this one cover what only some drivers can do,
    such as :class:`HardwareRenderVideoDriver`.
    A driver implements each protocol whose calls it can answer,
    and :class:`.CompositeEnvironmentDriver` refuses the others for it.

    .. seealso::

        :mod:`libretro.api.video`
            The matching :mod:`ctypes` types and callback definitions.
    """

    @abstractmethod
    def refresh(
        self, data: memoryview[int] | FrameBufferSpecial, width: int, height: int, pitch: int
    ) -> None:
        """
        Update the framebuffer with the given video data.
        This method is exposed to the core through ``retro_set_video_refresh``.

        :param data: One of the following:

            :class:`memoryview`
                Contains pixel data in the format given by :attr:`pixel_format`.
                Should be read-only.

            :attr:`.FrameBufferSpecial.DUPE`
                If the frontend should re-render the previous frame.

            :attr:`.FrameBufferSpecial.HARDWARE`
                If the frontend should render the frame
                using the active graphics API context.

        :param width: The width of the frame in ``data``, in pixels.
        :param height: The height of the frame in ``data``, in pixels.
        :param pitch: The width of the frame in ``data``, in bytes.
        :raises TypeError: If any parameter's type is not consistent with this method's signature.
        :raises ValueError: If ``data`` is a :class:`memoryview`
            and its length is not equal to ``pitch * height``.

        .. note::

            Corresponds to :data:`~libretro.api.video.frame.retro_video_refresh_t`.
        """
        ...

    @property
    @abstractmethod
    def needs_reinit(self) -> bool:
        """
        :obj:`True` if this video driver needs to be reinitialized,
        usually because of core-requested state changes.
        Can also indicate that the driver hasn't yet been initialized at all.

        .. warning::

            :class:`.VideoDriver` implementations aren't necessarily initialized in their constructors.
        """
        ...

    @abstractmethod
    def reinit(self) -> None:
        """
        Reinitializes the video driver,
        applying any changes made to it since the last call to this method.

        The video driver will perform the following steps:

        1. Call the registered :attr:`.retro_hw_render_callback.context_destroy` (if any)
           to tell the core to release any resources associated with the current graphics API.
        2. Release all libretro.py-managed graphics resources.
        3. Release the graphics context if switching to a different graphics API
           or making changes that require a new context.
        4. Initialize a new graphics context if necessary.
        5. Initialize internal resources for libretro.py.
        6. Call the registered :attr:`.retro_hw_render_callback.context_reset` (if any)
           to tell the core it can initialize its graphics API resources.


        .. tip::

            The purpose of :attr:`.retro_hw_render_callback.cache_context`
            is to tell libretro.py to do its best to avoid calling this method.
        """
        ...

    @property
    @abstractmethod
    def rotation(self) -> Rotation:
        """
        The angle by which the output should be rotated,
        in increments of 90 degrees.

        If the video driver doesn't support rotation,
        then this property will always return :attr:`.Rotation.NONE`.

        :raises UnsupportedEnvCall: If set on a driver that doesn't support rotation.

        .. note::

            Corresponds to ``RETRO_ENVIRONMENT_SET_ROTATION``.
        """
        ...

    @rotation.setter
    @abstractmethod
    def rotation(self, rotation: Rotation) -> None: ...

    @property
    @abstractmethod
    def can_dupe(self) -> bool | None:
        """
        Whether the frontend can re-render the previous frame.

        :obj:`True` if frame duping is supported,
        :obj:`False` if not.

        If :obj:`None`, then ``RETRO_ENVIRONMENT_GET_CAN_DUPE`` is unavailable to cores.

        .. note::

            Corresponds to ``RETRO_ENVIRONMENT_GET_CAN_DUPE``.
        """
        ...

    @property
    @abstractmethod
    def pixel_format(self) -> PixelFormat:
        """
        The pixel format of the frames that the core sends.

        It's :attr:`.PixelFormat.RGB1555` until the core asks for another.

        :raises TypeError: If trying to set a value that isn't a :class:`.PixelFormat`.
        :raises UnsupportedEnvCall: If set to a format
            that isn't in :attr:`~.VideoDriver.supported_pixel_formats`.

        .. note::

            Corresponds to ``RETRO_ENVIRONMENT_SET_PIXEL_FORMAT``.
        """
        ...

    @pixel_format.setter
    @abstractmethod
    def pixel_format(self, format: PixelFormat) -> None: ...

    @property
    @abstractmethod
    def supported_pixel_formats(self) -> Set[PixelFormat]:
        """
        The formats that the core may set :attr:`~.VideoDriver.pixel_format` to.

        Doesn't need to include :attr:`.PixelFormat.RGB1555`,
        but every driver must draw frames in that format
        for cores that never ask for one.
        """
        ...

    @property
    @abstractmethod
    def geometry(self) -> retro_game_geometry | None:
        """
        The active screen geometry.
        May be :obj:`None` if :attr:`~.VideoDriver.system_av_info` hasn't been set yet.

        .. note::

            Corresponds to ``RETRO_ENVIRONMENT_SET_GEOMETRY``.

            The getter will return a copy of the driver's :class:`.retro_game_geometry` object
            to avoid accidental modification of the original.

        .. caution::

            When setting this property, this driver's values of
            :attr:`.retro_game_geometry.max_width` and :attr:`.retro_game_geometry.max_height`
            are **not** updated.

            libretro.h guarantees that ``RETRO_ENVIRONMENT_SET_GEOMETRY`` will complete in constant time
            without needing to reinitialize the driver;
            this may not be possible if the driver's framebuffer needs to be reallocated.
        """
        ...

    @geometry.setter
    @abstractmethod
    def geometry(self, geometry: retro_game_geometry) -> None: ...

    @abstractmethod
    def screenshot(self, prerotate: bool = True) -> Screenshot | None:
        """
        Capture the part of the most recently-rendered frame
        that would be visible to the player
        in a typical libretro frontend.

        This should account for rotation, geometry dimensions, and aspect ratio.

        :param prerotate:
            :obj:`True` if this method should rotate the output buffer's contents
            according to :attr:`~.VideoDriver.rotation`,
            :obj:`False` if it should be left to the frontend.
        """
        ...


@runtime_checkable
class SoftwareMappedVideoDriver(VideoDriver, Protocol):
    """
    Protocol for video drivers that lend the core a buffer to render into.

    .. seealso::

        :mod:`libretro.api.video.frame`
            The matching :mod:`ctypes` types.
    """

    @abstractmethod
    def get_software_framebuffer(
        self, width: int, height: int, flags: MemoryAccess
    ) -> retro_framebuffer | None:
        """
        Return a framebuffer of the given size,
        usually (but not necessarily) mapped directly into GPU memory.
        Can be used to accelerate software rendering,
        as data doesn't need to be copied between the core and the GPU.

        :param width: The width of the framebuffer, in pixels.
        :param height: The height of the framebuffer, in pixels.
        :param flags: Flags that describe how the core will access the framebuffer.

        :return: A :class:`.retro_framebuffer` object with the requested properties,
            or :obj:`None` if the driver can't lend one now.

        :raises ValueError: If the framebuffer's width or height is less than 1.
        :raises TypeError: If any parameter's type is not consistent with this method's signature.

        .. note::

            Corresponds to ``RETRO_ENVIRONMENT_GET_CURRENT_SOFTWARE_FRAMEBUFFER``.
        """
        ...


@runtime_checkable
class RenderInterfaceVideoDriver[T: retro_hw_render_interface](VideoDriver, Protocol):
    """
    Protocol for video drivers whose graphics API has a render interface.

    The type parameter is the :class:`.retro_hw_render_interface` subclass that the driver provides.

    .. seealso::

        :mod:`libretro.api.video.render`
            The matching :mod:`ctypes` types.
    """

    @property
    @abstractmethod
    def hw_render_interface(self) -> T | None:
        """
        What the core needs to render with this driver's graphics API,
        or :obj:`None` if there's no hardware context now.

        .. note::

            Corresponds to ``RETRO_ENVIRONMENT_GET_HW_RENDER_INTERFACE``.
        """
        ...


@runtime_checkable
class DisplayMetadataVideoDriver(VideoDriver, Protocol):
    """
    Protocol for video drivers that describe the display and how they present HDR.

    :class:`.CompositeEnvironmentDriver` answers
    :attr:`.EnvironmentCall.GET_HDR_METADATA`
    and :attr:`.EnvironmentCall.GET_DISPLAY_METADATA` with these properties,
    and sets the ``version`` and ``size`` fields itself.
    :class:`.DisplayMetadataMixin` implements this protocol.

    .. seealso::

        :mod:`libretro.api.video.frame`
            The matching :mod:`ctypes` types.
    """

    @property
    @abstractmethod
    def hdr_metadata(self) -> retro_hdr_metadata | None:
        """
        How this driver presents HDR, or :obj:`None` if it can't tell now.

        .. note::

            Corresponds to ``RETRO_ENVIRONMENT_GET_HDR_METADATA``.
        """
        ...

    @property
    @abstractmethod
    def display_metadata(self) -> retro_display_metadata | None:
        """
        What this driver knows about the display, or :obj:`None` if it can't tell now.

        Includes :attr:`hdr_metadata`.
        Whatever the driver doesn't know is 0.

        .. note::

            Corresponds to ``RETRO_ENVIRONMENT_GET_DISPLAY_METADATA``.
        """
        ...


@runtime_checkable
class HardwareRenderVideoDriver(VideoDriver, Protocol):
    """
    Protocol for video drivers that let the core render with a graphics API.

    .. seealso::

        :mod:`libretro.api.video.context`
            The matching :mod:`ctypes` types and callback definitions.
    """

    @property
    @abstractmethod
    def supported_contexts(self) -> Set[HardwareContext]:
        """
        The set of all graphics APIs supported by this driver.
        Must include :attr:`.HardwareContext.NONE`,
        which indicates software rendering capabilities.

        .. tip::

            Most drivers won't support more than one kind of graphics context
            (not counting :attr:`~.HardwareContext.NONE`),
            but this isn't a hard requirement.
        """
        ...

    @property
    @abstractmethod
    def active_context(self) -> HardwareContext:
        """
        The hardware context that is currently exposed to the core.
        Must be an element of :attr:`~.HardwareRenderVideoDriver.supported_contexts`.

        Will be :attr:`.HardwareContext.NONE` until the core
        successfully requests a graphics context using :attr:`.EnvironmentCall.SET_HW_RENDER`,
        at which point it will be set to the requested context type.

        .. attention::

            This property *does not* necessarily indicate which graphics API is loaded and active;
            it specifically means the context type that the core **requested**.

            For example, a core that uses software rendering
            wouldn't request a hardware context,
            therefore this property would return :attr:`.HardwareContext.NONE`
            regardless of the actual graphics API in use.

            After all, most of RetroArch's video drivers rely on hardware graphics APIs,
            even if the core doesn't request them.
            If the core is only software-rendered, then what difference does it make?
        """
        ...

    @property
    @abstractmethod
    def preferred_context(self) -> HardwareContext | None:
        """
        The preferred hardware context for this driver.
        Cores that support multiple graphics APIs
        can use this to choose one without the player needing to specify it.

        Can be a member of :attr:`~.HardwareRenderVideoDriver.supported_contexts`
        (including :attr:`~.HardwareContext.NONE`)
        to indicate preference for that context,
        or :obj:`None` to disable :attr:`.EnvironmentCall.GET_PREFERRED_HW_RENDER`.

        .. note::

            Corresponds to ``RETRO_ENVIRONMENT_GET_PREFERRED_HW_RENDER``,
            which returns :obj:`True` only if
            :attr:`~.HardwareRenderVideoDriver.supported_contexts`
            has another graphics API for the core to use instead.
        """
        ...

    @abstractmethod
    def set_context(self, callback: retro_hw_render_callback) -> None:
        """
        Request the use of a particular graphics context,
        including :attr:`.HardwareContext.NONE` to revert to software rendering.
        The driver won't be reinitialized until the next call to :meth:`~.VideoDriver.reinit`.

        :param callback: A :class:`.retro_hw_render_callback` with the context parameters
            requested by the core,
            plus callbacks to run at certain points in the context's lifecycle.

        :raises TypeError: If ``callback`` is not a :class:`.retro_hw_render_callback`.
        :raises UnsupportedContextError: If the driver cannot set the requested context
            with the requested parameters.

        .. note::

            Corresponds to ``RETRO_ENVIRONMENT_SET_HW_RENDER``.

        .. note::

            There's no need to set the callbacks;
            this is done by the :class:`.EnvironmentDriver`.

        """
        ...

    @abstractmethod
    def destroy_hw_context(self) -> None:
        """
        Call the core's registered :attr:`.retro_hw_render_callback.context_destroy`
        (if a hardware context is active)
        without releasing this driver's own graphics resources.

        RetroArch does the same immediately before ``retro_unload_game``:
        the core releases its GPU resources while it is still loaded,
        but the frontend's device outlives it,
        since cores may still have background threads
        finishing GPU work until ``retro_unload_game`` stops them.

        Calling :meth:`~.VideoDriver.reinit` afterwards
        will not invoke ``context_destroy`` a second time.
        No-op without a hardware context.
        """
        ...


@runtime_checkable
class OpenGlVideoDriver(HardwareRenderVideoDriver, Protocol):
    """
    Protocol for video drivers that let the core render with OpenGL or OpenGL ES.

    .. seealso::

        :mod:`libretro.api.video.context`
            The matching :mod:`ctypes` types and callback definitions.
    """

    @property
    @abstractmethod
    def current_framebuffer(self) -> int | None:
        """
        The framebuffer that the core should render to.

        :obj:`None` or 0 if there's no hardware context now.

        .. note::

            Corresponds to :attr:`.retro_hw_render_callback.get_current_framebuffer`.

            :class:`.CompositeEnvironmentDriver` gives the core this callback with any driver,
            as RetroArch does,
            but it returns 0 without this protocol.
        """
        ...

    @abstractmethod
    def get_proc_address(self, sym: bytes) -> retro_proc_address_t | None:
        """
        Return the address of the OpenGL function with the given name.

        :param sym: The name of the function to look up.
        :return: The address of the function if found, :obj:`None` otherwise.
        :raises TypeError: If ``sym`` is not a :class:`bytes`.

        .. note::

            Corresponds to :attr:`.retro_hw_render_callback.get_proc_address`.

            :class:`.CompositeEnvironmentDriver` gives the core this callback with any driver,
            as RetroArch does,
            but it returns ``NULL`` without this protocol.
        """
        ...

    @property
    @abstractmethod
    def shared_context(self) -> bool:
        """
        Whether to create a shared hardware context.
        Takes effect the next time the driver is reinitialized.

        .. note::

            Corresponds to ``RETRO_ENVIRONMENT_SET_HW_SHARED_CONTEXT``.
        """
        ...

    @shared_context.setter
    @abstractmethod
    def shared_context(self, value: bool) -> None: ...

    @abstractmethod
    def create_shared_context(self) -> retro_hw_shared_context | None:
        """
        Create an OpenGL context in the share group of the core's context.

        :return: The new context, which is current on no thread,
            or :obj:`None` if one couldn't be created.
        :raises UnsupportedEnvCall: If this driver doesn't support it.

        .. note::

            Corresponds to :attr:`.retro_hw_shared_context_interface.create`.
            :class:`.CompositeEnvironmentDriver` doesn't offer that interface to cores yet.
        """
        ...

    @abstractmethod
    def make_shared_context_current(self, context: retro_hw_shared_context, current: bool) -> bool:
        """
        Make a context current on the calling thread, or make none of these current.

        :param context: A context from :meth:`create_shared_context`.
        :param current: :obj:`True` to make ``context`` current,
            :obj:`False` to leave none of these contexts current.
        :return: :obj:`True` if it worked.
        :raises UnsupportedEnvCall: If this driver doesn't support it.

        .. note::

            Corresponds to :attr:`.retro_hw_shared_context_interface.make_current`.
        """
        ...

    @abstractmethod
    def destroy_shared_context(self, context: retro_hw_shared_context) -> None:
        """
        Destroy a context.

        :param context: A context from :meth:`create_shared_context`
            that is current on no thread.
        :raises UnsupportedEnvCall: If this driver doesn't support it.

        .. note::

            Corresponds to :attr:`.retro_hw_shared_context_interface.destroy`.
        """
        ...


@runtime_checkable
class ContextNegotiationVideoDriver[T: retro_hw_render_context_negotiation_interface](
    HardwareRenderVideoDriver, Protocol
):
    """
    Protocol for video drivers that let the core take part in creating its hardware context.

    The type parameter is
    the :class:`.retro_hw_render_context_negotiation_interface` subclass that the driver accepts.

    .. seealso::

        :mod:`libretro.api.video.negotiate`
            The matching :mod:`ctypes` types.
    """

    @property
    @abstractmethod
    def context_negotiation_interface(self) -> T | None:
        """
        The context negotiation interface most recently registered by the core,
        or :obj:`None` if the core hasn't registered one.

        Drivers copy the interface when it's set,
        and use it the next time they create the context.

        :raises TypeError: If set to anything other than
            this driver's type of interface or :obj:`None`.
        :raises UnsupportedEnvCall: If set to an interface for another graphics API.

        .. note::

            Corresponds to ``RETRO_ENVIRONMENT_SET_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE``.
        """
        ...

    @context_negotiation_interface.setter
    @abstractmethod
    def context_negotiation_interface(self, interface: T | None) -> None: ...

    @abstractmethod
    def context_negotiation_version(
        self, interface_type: ContextNegotiationInterfaceType | int
    ) -> int | None:
        """
        Return the newest version of a negotiation interface that this driver supports.

        :param interface_type: The type that the core asked about.
            Not a :class:`.ContextNegotiationInterfaceType`
            if the core knows of one that libretro.py doesn't.
        :return: The version,
            0 if the driver doesn't support this type of interface,
            or :obj:`None` to refuse the environment call.

        .. note::

            Corresponds to
            ``RETRO_ENVIRONMENT_GET_HW_RENDER_CONTEXT_NEGOTIATION_INTERFACE_SUPPORT``.
        """
        ...


@runtime_checkable
class UpscalerVideoDriver(HardwareRenderVideoDriver, Protocol):
    """
    Protocol for video drivers with a temporal upscaler for the core's hardware-rendered frames.

    :class:`.CompositeEnvironmentDriver` doesn't use this protocol yet.

    .. seealso::

        :mod:`libretro.api.video.upscaler`
            The matching :mod:`ctypes` types and callback definitions.
    """

    @abstractmethod
    def get_upscaler_request(self) -> retro_hw_upscaler_request | None:
        """
        Return what the upscaler wants for the next frame.

        The core asks before it renders each frame,
        as the player may change the settings at any time.

        :return: The upscaler's request,
            or :obj:`None` if no upscaler is active and the core should render as usual.

        .. note::

            Corresponds to :attr:`.retro_hw_render_upscaler_interface.get_request`.
        """
        ...

    @abstractmethod
    def set_upscaler_inputs(self, inputs: retro_hw_upscaler_inputs | None) -> None:
        """
        Set the depth, motion vectors, and jitter of the next frame.

        The core does this before it passes that frame to :meth:`~.VideoDriver.refresh`.
        The driver shows a frame without inputs as it is.

        :param inputs: The frame's inputs, or :obj:`None` if it has none.
            Their images stay valid for as long as the frame's own.
        :raises TypeError: If ``inputs`` is neither
            a :class:`.retro_hw_upscaler_inputs` nor :obj:`None`.

        .. note::

            Corresponds to :attr:`.retro_hw_render_upscaler_interface.set_inputs`.
        """
        ...


@runtime_checkable
class VideoViewsDriver(VideoDriver, Protocol):
    """
    Protocol for video drivers that answer the views environment calls.

    :class:`.CompositeEnvironmentDriver` answers
    :attr:`.EnvironmentCall.GET_VIDEO_VIEWS_STATUS` with :attr:`view_status`,
    and hands each :attr:`.EnvironmentCall.SET_VIDEO_VIEWS` map to :attr:`views`.
    It refuses both calls for other video drivers.

    .. seealso::

        :mod:`libretro.api.video.views`
            The matching :mod:`ctypes` types.

        :class:`.VideoViewsMixin`
            An implementation that checks and stores what the core sends.
    """

    @property
    @abstractmethod
    def view_status(self) -> VideoViewsStatus | None:
        """
        What the driver tells a core that asks for :attr:`.EnvironmentCall.GET_VIDEO_VIEWS_STATUS`,
        or :obj:`None` to refuse both views calls.

        Set it before the core loads,
        as a core may stop asking after the first refusal.

        :raises TypeError: If set to anything other than
            a :class:`.VideoViewsStatus` or :obj:`None`.
        """
        ...

    @view_status.setter
    @abstractmethod
    def view_status(self, status: VideoViewsStatus | None) -> None:
        """See :attr:`view_status`."""
        ...

    @property
    @abstractmethod
    def views(self) -> retro_video_views | None:
        """
        A copy of the last map that the driver accepted,
        or :obj:`None` if there isn't one.

        Setting a map copies it,
        so the caller may change or free it afterwards.
        A map with no views is valid and clears the views.

        :raises TypeError: If set to anything other than
            a :class:`.retro_video_views` or :obj:`None`.
        :raises UnsupportedEnvCall: If set to a map that the driver refuses.
            The previous map stays.

        .. seealso::

            :attr:`.EnvironmentCall.SET_VIDEO_VIEWS`
                The environment call that sets this property.
        """
        ...

    @views.setter
    @abstractmethod
    def views(self, views: retro_video_views | None) -> None:
        """See :attr:`views`."""
        ...


@runtime_checkable
class VideoScreenBufferDriver(VideoViewsDriver, Protocol):
    """
    Protocol for video drivers that lend the core buffers for its screens' own images.

    :class:`.CompositeEnvironmentDriver` doesn't use this protocol yet.

    .. seealso::

        :mod:`libretro.api.video.views`
            The matching :mod:`ctypes` types.
    """

    @abstractmethod
    def get_screen_buffer(
        self, screen: int, width: int, height: int, format: PixelFormat | VideoScreenFormat
    ) -> retro_video_screen_buffer | None:
        """
        Lend the core a buffer for a screen's image, so that it doesn't need to be copied.

        The core may write to the buffer until
        this driver accepts it as part of :attr:`~.VideoViewsDriver.views`,
        the core asks for another one for the same screen,
        or the content is unloaded.
        It must stay valid until then, even if the driver is reinitialized.

        :param screen: The number of the screen.
            It doesn't have to be in :attr:`~.VideoViewsDriver.views` yet.
        :param width: The width of the image, in pixels.
        :param height: The height of the image, in pixels.
        :param format: The format of the image's pixels.
        :return: The buffer, whose contents are undefined,
            or :obj:`None` if the driver can't lend one now.
        :raises TypeError: If any parameter's type is not consistent with this method's signature.
        :raises ValueError: If ``screen`` is negative
            or not less than :data:`.RETRO_VIDEO_SCREENS_MAX`,
            or if the image's width or height is less than 1.

        .. note::

            Corresponds to ``RETRO_ENVIRONMENT_GET_VIDEO_SCREEN_BUFFER``.
        """
        ...


@runtime_checkable
class VrVideoDriver(VideoViewsDriver, Protocol):
    """
    Protocol for video drivers that show the core's views in a VR headset.

    :class:`.CompositeEnvironmentDriver` doesn't use this protocol yet.

    .. seealso::

        :mod:`libretro.api.video.vr`
            The matching :mod:`ctypes` types.
    """

    @property
    @abstractmethod
    def vr_frame_state(self) -> retro_vr_frame_state | None:
        """
        Where the player's eyes are in this frame and what they can see,
        or :obj:`None` if there's no VR session or no valid sample.

        The driver samples it once, right before :meth:`.Core.run`.
        It stays the same until that returns.

        .. note::

            Corresponds to ``RETRO_ENVIRONMENT_GET_VR_FRAME_STATE``.
        """
        ...


__all__ = [
    "VideoDriver",
    "SoftwareMappedVideoDriver",
    "RenderInterfaceVideoDriver",
    "DisplayMetadataVideoDriver",
    "HardwareRenderVideoDriver",
    "OpenGlVideoDriver",
    "ContextNegotiationVideoDriver",
    "UpscalerVideoDriver",
    "VideoViewsDriver",
    "VideoScreenBufferDriver",
    "VrVideoDriver",
    "FrameBufferSpecial",
    "Screenshot",
    "UnsupportedContextError",
]
